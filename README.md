# centproof

Integer money arithmetic written in [Rattle](https://github.com/anthropics/rattle), with AnTT specifications and proofs checked at build time (zero axioms, zero foreign code). Amounts are non-negative `u64` cents.

Need something built in Rattle? [I take on small tools, full programs and ports](https://www.fiverr.com/rafi_automation/build-your-software-in-rattle-the-new-anthropic-programming-language).

```sh
$ centproof split 10000 3
3334 3333 3333
```

Here `10000` means `$100.00` in cents (`750` bps is 7.5%):

```sh
$ centproof pct 1999 750 half-even
150
$ centproof sum 1999 250 100
2349
```

## Try it

For x86-64 Linux (x86-64-v3 CPU with AVX2; statically linked, tested on Ubuntu 20.04, Ubuntu 24.04, Debian 12, and Alpine Linux):

```sh
curl -LO https://github.com/MdRaf1/centproof/releases/download/v0.1.0/centproof-0.1.0-x86_64-linux.tar.gz
curl -LO https://github.com/MdRaf1/centproof/releases/download/v0.1.0/SHA256SUMS
sha256sum --check SHA256SUMS
tar -xzf centproof-0.1.0-x86_64-linux.tar.gz
./centproof-0.1.0-x86_64-linux/centproof split 10000 3
```

Running a prebuilt binary does not check the proofs. To verify the proofs from source, see [How to check it yourself](#how-to-check-it-yourself).

## Proved functions

All three functions in `centproof/` are marked `#[total]` (no panics, terminating) and proved against `centproof/specs/Money.antt`.

| Function | What is proved |
|---|---|
| `checked_sum(lines: &Vec<u64>) -> Option<u64>` | Returns `Some(s)` with `s` equal to the exact sum of `lines` over `ℕ` when that sum is below `2^64`, and `None` when it is at least `2^64`. |
| `allocate(total: u64, n: u64) -> Vec<u64>` (`requires 1 ≤ n`) | Returns `n` parts summing to `total` exactly: `total % n` leading parts of `total / n + 1`, followed by `n - (total % n)` parts of `total / n`. |
| `percent_of(amount: u64, bps: u64, mode: Rounding) -> Option<u64>` | Computes `amount * bps / 10000` over `ℕ` with `u128` intermediates (no intermediate overflow), applies `Down`, `HalfUp`, or `HalfEven` (ties to even), and returns `Some(r)` when `r < 2^64` or `None` otherwise. |

## How to check it yourself

You need x86-64 Linux with AVX2, at least 16 GiB RAM (32 GiB recommended), Python 3, Bazelisk installed as `bazel`, and a [bootstrapped Rattle checkout](https://github.com/anthropics/rattle/blob/main/rattle/README.md#building-from-source) at `~/rattle` (commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`; bootstrapping took us just under 5 hours on 4 cores / 32 GiB).

From a fresh clone of this repository:

```sh
echo "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0  $HOME/rattle/rattle/build/rattle" | sha256sum --check
cat <<EOF > user.bazelrc
common --override_module=rattle=$HOME/rattle/rattle
build --jobs=2
EOF
python3 tests/test_reference.py
./ci/verify.sh
python3 tests/refused.py
"$(bazel info bazel-bin)/cli/centproof_cli" split 10000 3
```

`./ci/verify.sh` runs `ci/check_policy.py`, `bazel build //...` (full proof build), `bazel test //...`, and `tests/differential.py` against the compiled CLI binary. Building from a cold cache checks Rattle's logic and standard library and takes about 12 minutes on 4 cores.

## Planted bugs refused by the proofs

`tests/refused.py` plants each bug from `tests/bugs.py` into `centproof/src/` one at a time and fails unless a proof goal breaks (syntax or type errors do not count).

| File | Planted bug | Refusing proof goal(s) |
|---|---|---|
| `sum.rt` | `wrapping_add` instead of `checked_add` | `loop-i-preserved` (`sum-checked_sum.loop-i`) |
| `sum.rt` | `while i + 1 < slice.len()` (skips final element) | `returns-clause-exact`, `returns-clause-fits` |
| `allocate.rt` | `if i <= r` (gives `q + 1` to an extra recipient) | `overflow_add-q`, `loop-i-preserved` |
| `allocate.rt` | `out.push(q)` instead of `out.push(q + 1)` (drops remainder) | `loop-i-preserved` (`allocate-allocate.loop-i`) |
| `percent.rt` | `q + 1u128` on `HalfEven` tie (rounds up when `q` is even) | `returns-clause-exact`, `returns-clause-fits` |
| `percent.rt` | `q` on `HalfEven` tie (rounds down when `q` is odd) | `returns-clause-exact`, `returns-clause-fits` |
| `percent.rt` | `if rem > 5000u128` on `HalfUp` (tie rounds down) | `returns-clause-exact`, `returns-clause-fits` |
| `percent.rt` | `Rounding::Down` rounds up when `rem > 0` | `returns-clause-exact`, `returns-clause-fits`, `returns-clause-overflows` |
| `percent.rt` | `if rounded < u64::MAX as u128` (rejects `u64::MAX`) | `returns-clause-exact`, `returns-clause-overflows` |

## Limits

Rattle is an unaudited research preview. Its front end is trusted and not verified: proofs check MIR, not `.rt` source directly. The `cli/` binary glue (`sum`, `split`, `pct`, and the testing subcommand `batch`) and the bootstrapped `rattle` compiler binary are not proved. See [`LIMITS.md`](LIMITS.md) for the full list of unproved components, resource limits (heap or stack exhaustion, CLI `split` cap `n <= 1,000,000`), and trusted base assumptions.

## Related work

- [apenugon/rattle-fin](https://github.com/apenugon/rattle-fin): verified 128-bit signed financial crates in Rattle (currencies, 10 rounding modes, weighted allocation, double-entry ledgers, lots, settlement).
- [iluebbe/coilback](https://github.com/iluebbe/coilback): verified RFC 4648 Hex and Base64 codecs in Rattle; `centproof`'s workspace layout, policy gate, differential test harness, and planted-bug refusal harness are adapted from it (see [`NOTICE`](NOTICE)).

## License

Apache License 2.0 ([`LICENSE`](LICENSE)).

Unofficial. Not affiliated with Anthropic.
