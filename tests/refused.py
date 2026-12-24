#!/usr/bin/env python3
"""Plants each bug of tests/bugs.py in centproof/src/ and fails unless Rattle proofs refuse it.

Run from a clean workspace with user.bazelrc once the compiler is bootstrapped.
"""

import pathlib
import re
import subprocess
import sys

from bugs import BUGS

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "centproof/src"
REFUSALS = ("has goals that its tactic doesn't prove", "--> centproof/proofs/")
GOAL_RE = re.compile(r"^\s*goal\s+([^\n]+)", re.MULTILINE)
PROOF_ERR_RE = re.compile(r"^error: ([^\n]+)\n\s*--> centproof/proofs/([^\n]+)", re.MULTILINE)


def summarize_refusal(output: str) -> str:
    goals = [m.group(1).strip() for m in GOAL_RE.finditer(output)]
    if goals:
        return "; ".join(goals)
    proof_errs = [f"{m.group(2)}: {m.group(1)}" for m in PROOF_ERR_RE.finditer(output)]
    if proof_errs:
        return "; ".join(proof_errs)
    return "(see raw output)"


def check_proofs():
    run = subprocess.run(
        ["bazel", "run", "--noshow_progress", "//centproof:centproof.dev"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return run.returncode == 0, run.stdout + run.stderr


def main():
    passed, output = check_proofs()
    if not passed:
        sys.exit(f"the proofs fail even without a bug\n{output}")

    missed = []
    for filename, old, new, desc in BUGS:
        path = SOURCE / filename
        source = path.read_bytes()
        if source.count(old.encode()) != 1:
            sys.exit(f"{filename} does not contain snippet exactly once: {old!r}")
        try:
            path.write_bytes(source.replace(old.encode(), new.encode(), 1))
            passed, output = check_proofs()
        finally:
            path.write_bytes(source)
        if passed:
            missed.append(f"{filename}: {desc}")
            print(f"MISSED  {filename}: {desc}", flush=True)
        elif not any(marker in output for marker in REFUSALS):
            sys.exit(f"{filename} ({desc}): failed for an unexpected reason\n{output}")
        else:
            reason = summarize_refusal(output)
            print(f"refused {filename}: {desc}\n        goal: {reason}", flush=True)

    if missed:
        sys.exit(f"the proofs let {len(missed)} of {len(BUGS)} bugs through:\n" + "\n".join(missed))
    print(f"the proofs refused all {len(BUGS)} planted bugs")


if __name__ == "__main__":
    main()
