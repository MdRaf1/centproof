#!/usr/bin/env python3
"""Local Python test suite for reference.py, policy gate, and bugs.py integrity."""

import pathlib
import random
import subprocess
import sys
import unittest
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from bugs import BUGS
from reference import Rounding, U64_LIMIT, U64_MAX, allocate, checked_sum, percent_of


class TestCheckedSum(unittest.TestCase):
    def test_edges(self):
        self.assertEqual(checked_sum([]), 0)
        self.assertEqual(checked_sum([0]), 0)
        self.assertEqual(checked_sum([1999, 250]), 2249)
        self.assertEqual(checked_sum([U64_MAX]), U64_MAX)
        self.assertEqual(checked_sum([U64_MAX, 0]), U64_MAX)
        self.assertEqual(checked_sum([U64_MAX - 1, 1]), U64_MAX)
        self.assertIsNone(checked_sum([U64_MAX, 1]))
        self.assertIsNone(checked_sum([1 << 63, 1 << 63]))
        self.assertEqual(checked_sum([1 << 63, (1 << 63) - 1]), U64_MAX)

    def test_random_properties(self):
        rng = random.Random(42)
        for _ in range(1000):
            xs = [rng.randrange(0, 1 << rng.choice([8, 32, 63, 64])) for _ in range(rng.randrange(0, 12))]
            exact = sum(xs)
            got = checked_sum(xs)
            if exact < U64_LIMIT:
                self.assertEqual(got, exact)
            else:
                self.assertIsNone(got)


class TestAllocate(unittest.TestCase):
    def test_edges(self):
        self.assertEqual(allocate(10000, 3), [3334, 3333, 3333])
        self.assertEqual(allocate(0, 1), [0])
        self.assertEqual(allocate(0, 5), [0, 0, 0, 0, 0])
        self.assertEqual(allocate(1, 1), [1])
        self.assertEqual(allocate(1, 3), [1, 0, 0])
        self.assertEqual(allocate(U64_MAX, 1), [U64_MAX])
        parts_max_3 = allocate(U64_MAX, 3)
        self.assertEqual(len(parts_max_3), 3)
        self.assertEqual(sum(parts_max_3), U64_MAX)
        self.assertEqual(parts_max_3, [U64_MAX // 3] * 3)  # 2^64 - 1 is divisible by 3
        parts_max_2 = allocate(U64_MAX, 2)
        self.assertEqual(parts_max_2, [U64_MAX // 2 + 1, U64_MAX // 2])
        self.assertEqual(sum(parts_max_2), U64_MAX)

    def test_zero_n_rejected(self):
        with self.assertRaises(ValueError):
            allocate(100, 0)

    def test_random_invariants(self):
        rng = random.Random(43)
        for _ in range(1000):
            total = rng.randrange(0, U64_MAX + 1)
            n = rng.randrange(1, 100)
            parts = allocate(total, n)
            q, r = divmod(total, n)
            self.assertEqual(len(parts), n)
            self.assertEqual(sum(parts), total)
            for idx, part in enumerate(parts):
                expected = q + 1 if idx < r else q
                self.assertEqual(part, expected)


class TestPercentOf(unittest.TestCase):
    def test_edges_and_ties(self):
        # 1999 * 750 / 10000 = 149.925
        self.assertEqual(percent_of(1999, 750, Rounding.DOWN), 149)
        self.assertEqual(percent_of(1999, 750, Rounding.HALF_UP), 150)
        self.assertEqual(percent_of(1999, 750, Rounding.HALF_EVEN), 150)

        # Exact rem = 5000, even quotient (q = 2)
        self.assertEqual(percent_of(25, 1000, Rounding.DOWN), 2)
        self.assertEqual(percent_of(25, 1000, Rounding.HALF_UP), 3)
        self.assertEqual(percent_of(25, 1000, Rounding.HALF_EVEN), 2)

        # Exact rem = 5000, odd quotient (q = 3)
        self.assertEqual(percent_of(35, 1000, Rounding.DOWN), 3)
        self.assertEqual(percent_of(35, 1000, Rounding.HALF_UP), 4)
        self.assertEqual(percent_of(35, 1000, Rounding.HALF_EVEN), 4)

        # Exact rem = 5000, q = 0 (even)
        self.assertEqual(percent_of(1, 5000, Rounding.DOWN), 0)
        self.assertEqual(percent_of(1, 5000, Rounding.HALF_UP), 1)
        self.assertEqual(percent_of(1, 5000, Rounding.HALF_EVEN), 0)

        # No intermediate overflow at u64::MAX
        self.assertEqual(percent_of(U64_MAX, 0, Rounding.HALF_EVEN), 0)
        self.assertEqual(percent_of(U64_MAX, 10000, Rounding.DOWN), U64_MAX)
        self.assertEqual(percent_of(U64_MAX, 10000, Rounding.HALF_UP), U64_MAX)
        self.assertEqual(percent_of(U64_MAX, 10000, Rounding.HALF_EVEN), U64_MAX)
        self.assertIsNone(percent_of(U64_MAX, 10001, Rounding.DOWN))

        # Rounding-induced overflow across u64::MAX:
        # amount * bps = (2^64 - 1)*10000 + 5000 -> q = U64_MAX (odd), rem = 5000
        amount = (2**65 - 1) // 31
        bps = 5000 * 31
        self.assertEqual(percent_of(amount, bps, Rounding.DOWN), U64_MAX)
        self.assertIsNone(percent_of(amount, bps, Rounding.HALF_UP))
        self.assertIsNone(percent_of(amount, bps, Rounding.HALF_EVEN))

    def test_agrees_with_exact_fractions(self):
        rng = random.Random(44)
        for _ in range(1000):
            amount = rng.randrange(0, U64_MAX + 1)
            bps = rng.choice([rng.randrange(0, 20000), 5000, rng.randrange(0, U64_MAX + 1)])
            exact = Fraction(amount * bps, 10000)

            # Down == floor
            exp_down = exact.numerator // exact.denominator
            self.assertEqual(
                percent_of(amount, bps, Rounding.DOWN),
                exp_down if exp_down <= U64_MAX else None,
            )

            # HalfUp == floor(exact + 1/2)
            half_up_frac = exact + Fraction(1, 2)
            exp_hu = half_up_frac.numerator // half_up_frac.denominator
            self.assertEqual(
                percent_of(amount, bps, Rounding.HALF_UP),
                exp_hu if exp_hu <= U64_MAX else None,
            )

            # HalfEven == Python's exact round(Fraction)
            exp_he = round(exact)
            self.assertEqual(
                percent_of(amount, bps, Rounding.HALF_EVEN),
                exp_he if exp_he <= U64_MAX else None,
            )


class TestPlantedBugsAndPolicy(unittest.TestCase):
    def test_bugs_match_source_uniquely(self):
        self.assertGreaterEqual(len(BUGS), 6)
        src_dir = ROOT / "centproof/src"
        for filename, old, new, desc in BUGS:
            path = src_dir / filename
            self.assertTrue(path.exists(), f"missing source file for bug: {filename}")
            text = path.read_text(encoding="utf-8")
            self.assertEqual(
                text.count(old),
                1,
                f"bug ({desc}) snippet must match exactly once in {filename}: {old!r}",
            )
            self.assertNotEqual(old, new)

    def test_policy_script_passes(self):
        res = subprocess.run(
            [sys.executable, str(ROOT / "ci/check_policy.py")],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("policy ok:", res.stdout)

    def test_differential_self_test(self):
        res = subprocess.run(
            [sys.executable, str(HERE / "differential.py"), "--self-test", "--seed", "1", "--cases", "500"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("agree", res.stdout)

    def test_policy_rejects_violations(self):
        import importlib.util
        import tempfile

        spec = importlib.util.spec_from_file_location("check_policy", ROOT / "ci/check_policy.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        orig_root = mod.ROOT
        try:
            with tempfile.TemporaryDirectory() as td:
                tmp = pathlib.Path(td)
                mod.ROOT = tmp

                # 1. --unproved in BUILD.bazel
                b = tmp / "BUILD.bazel"
                b.write_text('rattle_library(name = "x", flags = ["--unproved"])\n', encoding="utf-8")
                self.assertTrue(list(mod.build_file_problems(b)))

                # 2. axioms attribute
                b.write_text('rattle_library(name = "x", axioms = ["Prim.Axiom.lem"])\n', encoding="utf-8")
                self.assertTrue(list(mod.build_file_problems(b)))

                # 3. FFI cc_deps attribute
                b.write_text('rattle_library(name = "x", cc_deps = [":c"])\n', encoding="utf-8")
                self.assertTrue(list(mod.build_file_problems(b)))

                # 4. proved = False
                b.write_text('rattle_library(name = "x", proved = False)\n', encoding="utf-8")
                self.assertTrue(list(mod.build_file_problems(b)))

                # 5. --unproved in .bazelrc
                rc = tmp / ".bazelrc"
                rc.write_text("build --unproved\n", encoding="utf-8")
                self.assertTrue(list(mod.bazelrc_problems(rc)))

                # 6. axiom in .antt
                af = tmp / "Bad.antt"
                af.write_text("axiom cheat : ⊥\n", encoding="utf-8")
                self.assertTrue(list(mod.antt_problems(af)))

                # 7. extern "C" in .rt
                rf = tmp / "ffi.rt"
                rf.write_text('extern "C" { fn puts(s: *const u8); }\n', encoding="utf-8")
                self.assertTrue(list(mod.rt_problems(rf)))

                # 8. Unlisted proof .antt file
                pdir = tmp / "pkg/proofs"
                pdir.mkdir(parents=True)
                lib = pdir / "Lib.antt"
                lib.write_text("mod proofs where\n", encoding="utf-8")
                (pdir / "Orphan.antt").write_text("-- never checked\n", encoding="utf-8")
                self.assertTrue(list(mod.unlisted_antt(lib)))
        finally:
            mod.ROOT = orig_root


if __name__ == "__main__":
    unittest.main(verbosity=2)
