#!/usr/bin/env python3
"""Policy gate for centproof.

Fails if:
- Any Bazel build file skips proofs, passes `--unproved`, assumes axioms, or pulls in FFI (`cc_deps`/`rust_deps`).
- Any `.bazelrc` file passes `--unproved`.
- Any `.antt` file declares an `axiom` or uses `Prim.Axiom`.
- Any `.rt` file declares `extern "..."` FFI blocks.
- Any `.antt` file under `specs/` or `proofs/` is not listed in its folder's `Lib.antt` (so nothing checks it).
"""

import ast
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# Each of these attributes weakens what a passing build means, whatever its value.
FORBIDDEN_ATTRS = {
    "axioms",
    "cc_deps",
    "foreign_stack",
    "rust_deps",
    "unproved",
    "unproved_tests",
}
# These weaken proofs if set to anything other than literal True.
REQUIRED_TRUE_ATTRS = {"proved", "proves_on_build"}

UNPROVED_FLAG_RE = re.compile(r"(^|[\s\"'=])--unproved(\b|$)")
ANTT_AXIOM_RE = re.compile(r"^\s*(?:pub\s+)?axiom\b|\bPrim\.Axiom\b", re.MULTILINE)
RT_FFI_RE = re.compile(r"^\s*(?:unsafe\s+)?extern\s+\"[^\"]+\"", re.MULTILINE)


def rel(path: pathlib.Path) -> str:
    return path.relative_to(ROOT).as_posix()


def build_file_problems(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.split("#", 1)[0]
        if UNPROVED_FLAG_RE.search(stripped):
            yield f"{rel(path)}:{lineno}: `--unproved` is forbidden"

    # Starlark syntax is a subset of Python's.
    tree = ast.parse(text, str(path))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        for argument in node.keywords:
            place = f"{rel(path)}:{argument.value.lineno}"
            if argument.arg is None:
                yield f"{place}: `**` can hide a forbidden attribute"
            elif argument.arg in FORBIDDEN_ATTRS:
                yield f"{place}: `{argument.arg}` is not allowed"
            elif argument.arg in REQUIRED_TRUE_ATTRS:
                if not (isinstance(argument.value, ast.Constant) and argument.value.value is True):
                    yield f"{place}: `{argument.arg}` must be True"


def bazelrc_problems(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.split("#", 1)[0]
        if UNPROVED_FLAG_RE.search(stripped):
            yield f"{rel(path)}:{lineno}: `--unproved` is forbidden in bazelrc"


def antt_problems(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    for lineno, line in enumerate(text.splitlines(), start=1):
        code = line.split("--", 1)[0]
        if ANTT_AXIOM_RE.search(code):
            yield f"{rel(path)}:{lineno}: axioms are forbidden"


def rt_problems(path: pathlib.Path):
    text = path.read_text(encoding="utf-8")
    for lineno, line in enumerate(text.splitlines(), start=1):
        code = line.split("//", 1)[0]
        if RT_FFI_RE.search(code):
            yield f"{rel(path)}:{lineno}: foreign FFI declarations are forbidden"


def unlisted_antt(library: pathlib.Path):
    # Rattle discovers Invariants.antt automatically; every other .antt must be named by `mod`.
    text = library.read_text(encoding="utf-8")
    listed = set(re.findall(r"^\s*(?:pub\s+)?mod\s+(\w+)\b", text, re.MULTILINE))
    for path in sorted(library.parent.glob("*.antt")):
        if path.stem not in listed | {"Invariants", "Lib"}:
            yield f"{rel(path)}: {library.name} does not list it, so nothing checks it"


def main():
    build_files = sorted(
        path
        for pattern in ("BUILD", "BUILD.bazel", "*.bzl")
        for path in ROOT.rglob(pattern)
        if not any(part.startswith("bazel-") or part == ".git" for part in path.parts)
    )
    if not build_files:
        sys.exit("policy error: found no build files")

    libraries = sorted(
        path
        for folder in ("proofs", "specs")
        for path in ROOT.glob(f"*/{folder}/Lib.antt")
    )
    if not libraries:
        sys.exit("policy error: found no specs/proofs Lib.antt modules")

    bazelrcs = sorted(
        path for path in ROOT.rglob("*bazelrc*")
        if path.is_file() and not any(part.startswith("bazel-") or part == ".git" for part in path.parts)
    )
    antt_files = sorted(
        path for path in ROOT.rglob("*.antt")
        if not any(part.startswith("bazel-") or part == ".git" for part in path.parts)
    )
    rt_files = sorted(
        path for path in ROOT.rglob("*.rt")
        if not any(part.startswith("bazel-") or part == ".git" for part in path.parts)
    )

    found = []
    for path in build_files:
        found.extend(build_file_problems(path))
    for path in bazelrcs:
        found.extend(bazelrc_problems(path))
    for path in antt_files:
        found.extend(antt_problems(path))
    for path in rt_files:
        found.extend(rt_problems(path))
    for path in libraries:
        found.extend(unlisted_antt(path))

    if found:
        sys.exit("\n".join(found))

    print(
        f"policy ok: {len(build_files)} build files, {len(libraries)} AnTT root modules, "
        f"{len(antt_files)} .antt files, {len(rt_files)} .rt files"
    )


if __name__ == "__main__":
    main()
