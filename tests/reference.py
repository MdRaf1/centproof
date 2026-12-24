#!/usr/bin/env python3
"""Plain-Python mathematical reference for centproof operations A, B, and C.

Uses Python's arbitrary-precision integers (ℕ) directly to serve as an independent
oracle for tests/test_reference.py and tests/differential.py.
"""

from enum import Enum
from typing import Optional, Sequence

U64_MAX = (1 << 64) - 1
U64_LIMIT = 1 << 64
MAX_CLI_SPLIT = 1_000_000


class Rounding(Enum):
    DOWN = "down"
    HALF_UP = "half-up"
    HALF_EVEN = "half-even"

    @classmethod
    def parse(cls, text: str) -> "Rounding":
        for mode in cls:
            if mode.value == text:
                return mode
        raise ValueError(f"unknown rounding mode: {text!r}")


def _check_u64(value: int, name: str = "value") -> None:
    if not isinstance(value, int) or isinstance(value, bool) or not (0 <= value <= U64_MAX):
        raise ValueError(f"{name} must be in [0, 2^64 - 1], got {value!r}")


def checked_sum(lines: Sequence[int]) -> Optional[int]:
    """A: Exact sum over ℕ; returns total if it fits in u64, else None."""
    total = 0
    for idx, x in enumerate(lines):
        _check_u64(x, f"lines[{idx}]")
        total += x
    return total if total < U64_LIMIT else None


def allocate(total: int, n: int) -> list[int]:
    """B: Split `total` across `n >= 1` parts; first `total % n` get `q + 1`, rest `q`."""
    _check_u64(total, "total")
    _check_u64(n, "n")
    if n < 1:
        raise ValueError("n must be >= 1")
    q, r = divmod(total, n)
    return [q + 1] * r + [q] * (n - r)


def percent_of(amount: int, bps: int, mode: Rounding) -> Optional[int]:
    """C: Compute round(amount * bps / 10000) over ℕ without intermediate overflow."""
    _check_u64(amount, "amount")
    _check_u64(bps, "bps")
    x = amount * bps
    q, rem = divmod(x, 10000)
    if mode is Rounding.DOWN:
        rounded = q
    elif mode is Rounding.HALF_UP:
        rounded = q + 1 if rem >= 5000 else q
    elif mode is Rounding.HALF_EVEN:
        if rem > 5000:
            rounded = q + 1
        elif rem < 5000:
            rounded = q
        else:
            rounded = q + (q % 2)
    else:
        raise ValueError(f"unsupported rounding mode: {mode!r}")
    return rounded if rounded < U64_LIMIT else None


def format_sum(lines: Sequence[int]) -> str:
    ans = checked_sum(lines)
    return "overflow" if ans is None else str(ans)


def format_split(total: int, n: int) -> str:
    return " ".join(str(p) for p in allocate(total, n))


def format_pct(amount: int, bps: int, mode: Rounding) -> str:
    ans = percent_of(amount, bps, mode)
    return "overflow" if ans is None else str(ans)


def _cli_main(argv: list[str]) -> int:
    """Reference CLI matching cli/src/main.rt (used for differential.py --self-test)."""
    import sys

    def dispatch_one(tokens: list[str], batch_mode: bool) -> int:
        if not tokens:
            return 2
        cmd = tokens[0]
        if cmd == "sum":
            try:
                vals = [int(t) for t in tokens[1:]]
                res = checked_sum(vals)
            except ValueError:
                print("error: invalid u64", file=sys.stderr)
                return 2
            if res is None:
                if batch_mode:
                    print("overflow")
                else:
                    print("error: overflow", file=sys.stderr)
                return 1
            print(res)
            return 0
        if cmd == "split":
            if len(tokens) != 3:
                print("usage: centproof split <total> <n>", file=sys.stderr)
                return 2
            try:
                total, n = int(tokens[1]), int(tokens[2])
                _check_u64(total, "total")
                _check_u64(n, "n")
            except ValueError:
                print("error: invalid split argument", file=sys.stderr)
                return 2
            if n == 0:
                print("error: n must be at least 1", file=sys.stderr)
                return 2
            if n > MAX_CLI_SPLIT:
                print(f"error: n must be at most {MAX_CLI_SPLIT}", file=sys.stderr)
                return 2
            print(format_split(total, n))
            return 0
        if cmd == "pct":
            if len(tokens) != 4:
                print("usage: centproof pct <amount> <bps> <down|half-up|half-even>", file=sys.stderr)
                return 2
            try:
                amount, bps, mode = int(tokens[1]), int(tokens[2]), Rounding.parse(tokens[3])
                res = percent_of(amount, bps, mode)
            except ValueError:
                print("error: invalid pct argument", file=sys.stderr)
                return 2
            if res is None:
                if batch_mode:
                    print("overflow")
                else:
                    print("error: overflow", file=sys.stderr)
                return 1
            print(res)
            return 0
        print(f"error: unknown command: {cmd}", file=sys.stderr)
        return 2

    if not argv:
        return 2
    if argv[0] == "batch":
        if len(argv) != 1:
            return 2
        for raw in sys.stdin:
            line = raw.strip()
            if not line:
                continue
            rc = dispatch_one(line.split(), batch_mode=True)
            if rc == 2:
                return 2
        return 0
    return dispatch_one(argv, batch_mode=False)


if __name__ == "__main__":
    import sys

    raise SystemExit(_cli_main(sys.argv[1:]))
