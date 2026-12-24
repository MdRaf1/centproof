# Limits — What Is NOT Proved

`centproof` proves the pure arithmetic core (`//centproof:centproof`) against its AnTT specifications in `centproof/specs/`. Even with a full passing Bazel proof build, the following remain **outside** the proof guarantee:

## 1. Current verification status (Phase 2)
- `checked_sum`, `allocate`, and `percent_of` (`//centproof:centproof`), along with `//centproof:centproof_test` and memory-safety of `//cli:centproof_cli`, pass a full proved `bazel build //...` with zero axioms, zero unproved modules, and zero FFI.
- Everything listed in sections 2–5 below is **not** covered by those proofs.

## 2. CLI glue (`cli/`)
- `cli/src/main.rt` is `#[unconfined]` glue in Rattle's Rust dialect (`#![dialect(Rust)]`).
- Command-line argument parsing (`std::env::args`), decimal string parsing (`u64::from_str`), rounding-mode flag parsing, error messages, exit codes, and `println!` / `eprintln!` formatting and stdout/stderr I/O have **no functional contracts**.
- On overflow, `sum` and `pct` print `error: overflow` to stderr (nothing on stdout) and exit `1`. Usage and parse errors exit `2`.
- The CLI's `split` subcommand enforces `1 <= n <= 1,000,000` at runtime (exiting `2` otherwise) so huge allocations cannot be triggered from the command line, while also discharging `allocate`'s `n >= 1` precondition. This CLI bound and argv parsing are tested, not proved.
- `centproof batch` is **test-only, unproved** glue (used by `tests/differential.py` to evaluate many cases in one process); its line parsing and `overflow` stdout marker have no proof.

## 3. Rattle and AnTT trusted computing base (TCB)
Per Rattle's `THREAT_MODEL.md`:
- **The compiler binary itself is covered by no theorem**: while the Rattle backend's source has a refinement theorem, the `rattle` executable (`build/rattle`) links AnTT and musl and is built without checking proofs during bootstrap. Its execution, bootstrap process, and driver are trusted.
- **Rattle front end**: Proofs are checked against MIR, not `.rt` source directly. A front-end lowering or contract-reading bug could verify the wrong MIR or the wrong statement. Differential testing (`tests/differential.py`) mitigates this by testing the compiled executable against an independent Python reference (`tests/reference.py`).
- **Rust dialect desugaring** (`#![dialect(Rust)]` in `cli/`): Desugaring is part of the trusted front end.
- **AnTT kernel, elaborator, and cache**: Trusted; new research software without line-by-line independent audit.
- **MIR semantics, program logic, x86-64/Linux machine model, and Bazel build rules**: Trusted.
- **Standard library contracts**: Trusted where called (e.g., `Vec::new`, `Vec::push`, `Vec::as_slice`, `u64::checked_add`).

## 4. Runtime and resource limits
- **Heap and stack exhaustion**: Rattle contracts never rule out running out of stack or heap memory. Calling the library function `centproof::allocate(total, n)` directly with a huge `n` (e.g. `10^12`) satisfies the mathematical contract, because aborting on OOM/stack overflow is allowed by Rattle's threat model. The CLI mitigates this by rejecting `split` with `n > 1,000,000` (exit `2`), which is an unproved runtime guard in `cli/src/main.rt`.
- **Time and side channels**: No constant-time or complexity guarantees are stated or proved.

## 5. Specification review
- The AnTT specifications in `centproof/specs/Money.antt` define what the proofs will establish. They have not yet undergone independent review, and a bug in a specification would still "prove" cleanly. `tests/reference.py`, `tests/differential.py`, and `tests/bugs.py` / `tests/refused.py` cross-check the specs and contracts against independent Python definitions and planted mutations.
