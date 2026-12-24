#!/usr/bin/env python3
"""Differential test comparing the built `centproof` CLI binary against tests/reference.py.

Because Rattle's front end is trusted and not verified, differential testing against an
independent Python oracle checks the compiled executable on both fixed edge cases and
random inputs.
"""

import argparse
import pathlib
import random
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from reference import (
    Rounding,
    U64_MAX,
    format_pct,
    format_split,
    format_sum,
)


def fixed_cases():
    """Edge cases: 0, 1, u64::MAX, overflow boundaries, exact rem == 5000 ties."""
    # --- checked_sum ---
    sum_vectors = [
        [],
        [0],
        [1],
        [0, 0, 0],
        [1999, 250],
        [U64_MAX],
        [U64_MAX, 0],
        [0, U64_MAX],
        [U64_MAX - 1, 1],
        [U64_MAX, 1],
        [1, U64_MAX],
        [U64_MAX, U64_MAX],
        [1 << 63, (1 << 63) - 1],
        [1 << 63, 1 << 63],
        [1 << 62, 1 << 62, 1 << 62, (1 << 62) - 1],
        [1 << 62, 1 << 62, 1 << 62, 1 << 62],
    ]
    for vec in sum_vectors:
        cmd = "sum" if not vec else "sum " + " ".join(str(x) for x in vec)
        yield cmd, format_sum(vec)

    # --- allocate ---
    split_vectors = [
        (0, 1),
        (0, 2),
        (0, 7),
        (1, 1),
        (1, 2),
        (1, 5),
        (10000, 3),
        (100, 1),
        (100, 4),
        (100, 7),
        (100, 100),
        (100, 101),
        (U64_MAX, 1),
        (U64_MAX, 2),
        (U64_MAX, 3),
        (U64_MAX, 7),
        (U64_MAX, 16),
        (U64_MAX - 1, 2),
        (U64_MAX - 1, 3),
    ]
    for total, n in split_vectors:
        yield f"split {total} {n}", format_split(total, n)

    # --- percent_of (all 3 rounding modes) ---
    pct_pairs = [
        (0, 0),
        (0, 1),
        (0, 5000),
        (0, 10000),
        (0, U64_MAX),
        (1, 0),
        (1, 1),
        (1, 4999),
        (1, 5000),  # q = 0 (even), rem = 5000
        (1, 5001),
        (1, 9999),
        (1, 10000),
        (1, 15000),  # q = 1 (odd), rem = 5000
        (3, 5000),   # q = 1 (odd), rem = 5000
        (5, 5000),   # q = 2 (even), rem = 5000
        (25, 1000),  # q = 2 (even), rem = 5000
        (35, 1000),  # q = 3 (odd), rem = 5000
        (1999, 750),
        (U64_MAX, 0),
        (U64_MAX, 1),
        (U64_MAX, 5000),
        (U64_MAX, 9999),
        (U64_MAX, 10000),
        (U64_MAX, 10001),
        (U64_MAX, U64_MAX),
        # Exact tie right at u64::MAX boundary:
        # (2^64 - 1) * 10000 + 5000 is divisible by 5000:
        # amount = 2*(2^64 - 1) + 1 overflows u64, so construct large exact rem=5000 cases:
        ((U64_MAX // 2), 20000),
        (1 << 63, 20000),              # exact 2^64 -> overflow
        ((1 << 63) - 1, 20000),        # 2^64 - 2 -> fits
        ((1 << 63) - 1, 20001),        # 2^64 - 2 + (2^63-1)/10000 -> overflow
        (3_689_348_814_741_910_323, 50000),  # near u64::MAX
        # Construct exact rem == 5000 near u64::MAX:
        # 5000 * (2k + 1) has rem == 5000; need amount * 5000 / 10000 = amount / 2
        # For amount = U64_MAX, bps = 5000: x = (2^64 - 1)*5000, q = 2^63 - 1 (odd), rem = 5000
        # For amount = U64_MAX - 2, bps = 5000: q = 2^63 - 2 (even), rem = 5000
        (U64_MAX - 2, 5000),
        # Rounding up across 2^64 - 1 -> 2^64 (overflow triggered purely by rounding!):
        # Pick bps = 10000 * 2 = 20000 won't have rem=5000; try bps = 10001 or bps = 10000 + delta:
        # If amount = U64_MAX, bps = 10000 -> q = U64_MAX, rem = 0.
        # Need q = U64_MAX and rem >= 5000: amount * bps = (2^64 - 1)*10000 + rem.
        # Note (2^64 - 1)*10000 + 5000 = 184467440737095516155000.
        # Factor 5000: 184467440737095516155000 = 5000 * 36893488147419103231.
        # 36893488147419103231 = 2^65 - 1 > u64::MAX, so factor out 10000? Wait:
        # Take bps = 25000: need amount = (2^64 - 1)*10000/25000 = 7378697629483820646.
        # 7378697629483820646 * 25000 = 184467440737095516150000 -> q = U64_MAX, rem = 0.
        # Try bps = 15000: 12297829382473034410 * 15000 = 184467440737095516150000 -> q = U64_MAX, rem = 0.
        # Try bps = 15000, amount = 12297829382473034410 -> exact U64_MAX.
        # For q = U64_MAX (odd!) and rem = 5000:
        # amount * bps = 184467440737095516155000 = 2^3 * 5^3 * 3 * 5 * ... let's check bps = 15000:
        # 184467440737095516155000 / 15000 = 12297829382473034410.333...
        # Try bps = 35000? Check 5000 * (2^65 - 1): 2^65 - 1 is divisible by 31 (since 5 | 65)!
        # So bps = 5000 * 31 = 155000, amount = (2^65 - 1) // 31 = 1190112520884487201!
        # Then amount * bps = (2^64 - 1) * 10000 + 5000 -> q = U64_MAX (odd), rem = 5000!
        # Down -> Some(U64_MAX); HalfUp -> None (overflow!); HalfEven -> None (overflow!)!
        ((2**65 - 1) // 31, 5000 * 31),
        # Also q = U64_MAX - 1 (even!) and rem = 5000:
        # (2^64 - 2) * 10000 + 5000 = 5000 * (2^65 - 3).
        # 2^65 - 3 is divisible by 5? 2^65 mod 5 = 2, 2-3 = -1. Divisible by 11?
        # Even simpler: amount = (2^64 - 1), bps = 10000 -> exact; try rem = 4999/5001 near U64_MAX:
        (U64_MAX // 2, 20001),
    ]
    for amount, bps in pct_pairs:
        for mode in Rounding:
            yield f"pct {amount} {bps} {mode.value}", format_pct(amount, bps, mode)


def random_u64(rng: random.Random) -> int:
    kind = rng.randrange(5)
    if kind == 0:
        return rng.randrange(0, 100)
    if kind == 1:
        return rng.randrange(0, 1 << 32)
    if kind == 2:
        return rng.randrange(0, U64_MAX + 1)
    if kind == 3:
        return U64_MAX - rng.randrange(0, 1000)
    return max(0, (1 << rng.randrange(0, 64)) - rng.randrange(0, 3))


def random_cases(rng: random.Random, count: int):
    modes = list(Rounding)
    for _ in range(count):
        # 1. checked_sum
        length = rng.choice([0, 1, 2, 3, rng.randrange(4, 25)])
        vec = [random_u64(rng) for _ in range(length)]
        cmd = "sum" if not vec else "sum " + " ".join(str(x) for x in vec)
        yield cmd, format_sum(vec)

        # 2. allocate (keep n modest so CLI output stays fast)
        total = random_u64(rng)
        n = rng.choice([1, 2, 3, rng.randrange(1, 65)])
        yield f"split {total} {n}", format_split(total, n)

        # 3. percent_of (general + forced exact rem=5000 ties)
        amount = random_u64(rng)
        bps = rng.choice([rng.randrange(0, 25000), random_u64(rng)])
        mode = rng.choice(modes)
        yield f"pct {amount} {bps} {mode.value}", format_pct(amount, bps, mode)

        # 4. Forced exact halfway tie (rem == 5000)
        odd_val = rng.randrange(0, 1 << 60) * 2 + 1
        tie_mode = rng.choice(modes)
        yield f"pct {odd_val} 5000 {tie_mode.value}", format_pct(odd_val, 5000, tie_mode)


def check_direct_cli(program_cmd: list[str]) -> int:
    """Verify direct CLI subcommands match expected stdout, stderr, and exit codes."""
    direct_checks = [
        (["sum", "1999", "250"], "2249", "", 0),
        (["sum", str(U64_MAX), "1"], "", "error: overflow", 1),
        (["split", "10000", "3"], "3334 3333 3333", "", 0),
        (["split", "100", "0"], "", None, 2),
        (["split", "100", "1000001"], "", None, 2),
        (["pct", "1999", "750", "half-even"], "150", "", 0),
        (["pct", "25", "1000", "half-even"], "2", "", 0),
        (["pct", "25", "1000", "half-up"], "3", "", 0),
        (["pct", str(U64_MAX), "10001", "down"], "", "error: overflow", 1),
    ]
    for args, expected_out, expected_err, expected_rc in direct_checks:
        res = subprocess.run(
            [*program_cmd, *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        got_out = res.stdout.strip()
        got_err = res.stderr.strip()
        err_ok = (got_err == expected_err) if expected_err is not None else bool(got_err)
        if res.returncode != expected_rc or got_out != expected_out or not err_ok:
            raise SystemExit(
                f"direct CLI mismatch for {args!r}:\n"
                f"  got      rc={res.returncode} stdout={got_out!r} stderr={got_err!r}\n"
                f"  expected rc={expected_rc} stdout={expected_out!r} stderr={expected_err!r}"
            )
    return len(direct_checks)


def run_batch(program_cmd: list[str], cases: list[tuple[str, str]]) -> int:
    payload = "\n".join(cmd for cmd, _ in cases) + "\n"
    res = subprocess.run(
        [*program_cmd, "batch"],
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    lines = res.stdout.splitlines()
    if len(lines) != len(cases):
        raise SystemExit(
            f"batch line count mismatch: got {len(lines)}, expected {len(cases)}\nstderr: {res.stderr}"
        )
    for (cmd, expected), got in zip(cases, lines, strict=True):
        if got != expected:
            raise SystemExit(f"mismatch for {cmd!r}\n  got      {got!r}\n  expected {expected!r}")
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", nargs="?", help="path to the compiled centproof CLI binary")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="run differential.py against tests/reference.py as a sanity check",
    )
    parser.add_argument("--cases", type=int, default=5_000, help="random groups (4 cases per group)")
    parser.add_argument("--seed", type=int, default=random.SystemRandom().randrange(2**32))
    options = parser.parse_args()

    if options.self_test:
        program_cmd = [sys.executable, str(HERE / "reference.py")]
    elif options.program:
        program_cmd = [options.program]
    else:
        parser.error("provide a program path or --self-test")

    print(f"seed {options.seed}", flush=True)
    direct_count = check_direct_cli(program_cmd)

    total = run_batch(program_cmd, list(fixed_cases()))
    rng = random.Random(options.seed)
    left = options.cases
    while left > 0:
        batch = min(left, 2_000)
        total += run_batch(program_cmd, list(random_cases(rng, batch)))
        left -= batch
    print(f"{total} differential cases + {direct_count} direct CLI checks agree")


if __name__ == "__main__":
    main()
