#!/bin/bash
# Full verification pipeline (requires user.bazelrc pointing at a bootstrapped Rattle checkout).
set -euo pipefail
cd "$(dirname "$0")/.."

python3 ci/check_policy.py
bazel build //...   # checks every proof
bazel test //...
python3 tests/differential.py --cases "${CASES:-5000}" "$(bazel info bazel-bin)/cli/centproof_cli"
