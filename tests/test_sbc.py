import math
import os
from pathlib import Path
from unittest.mock import patch
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "tools/build_sbc.py"
FIXTURE = ROOT / "tests/sbc_fixture.cpp"


def run(*args, check=True):
    return subprocess.run(args, check=check, capture_output=True, text=True, timeout=60)


class TestSBC(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / "sbc"

    def test_draws(self):
        original = FIXTURE.read_bytes()
        empirical = self.root / "baseline"
        run(os.environ.get("CXX", "g++"), "-std=c++23", "-O3", FIXTURE, "-o", empirical)
        baseline = run(empirical).stdout
        compiler = self.root / "cxx"
        compiler.symlink_to(Path(shutil.which(os.environ.get("CXX", "g++"))).absolute())
        with patch.dict(os.environ, CXX=os.path.relpath(compiler)):
            run(sys.executable, BUILD, FIXTURE, self.output)
        self.assertEqual(original, FIXTURE.read_bytes())
        self.assertEqual(baseline, run(empirical).stdout)
        sampled = run(self.output / "left").stdout
        self.assertEqual(len(sampled.splitlines()), 12)
        for old, new in zip(baseline.splitlines(), sampled.splitlines(), strict=True):
            mean, kind, avg, neg, _ = new.split()
            if kind != "1":
                self.assertEqual(old, new)
                continue
            self.assertEqual(int(old.split()[3]), 0)
            # X | X < DL has mean mu - sigma * phi(a)/Phi(a).
            mu, sd = float(mean), 0.75
            a = (1.5 - mu) / sd
            def cdf(x):
                return math.erfc(-x / math.sqrt(2)) / 2

            density = math.exp(-a*a / 2) / math.sqrt(2 * math.pi)
            ratio = density / cdf(a)
            prob = cdf(-mu / sd) / cdf(a)
            mean_se = sd * math.sqrt((1 - a * ratio - ratio**2) / 50000)
            prob_se = math.sqrt(prob * (1 - prob) / 50000)
            # Even the least frequent negative tail must reject the old kernel.
            self.assertGreater(prob, 6 * prob_se)
            self.assertAlmostEqual(float(avg), mu - sd * ratio, delta=6 * mean_se)
            self.assertAlmostEqual(int(neg) / 50000, prob, delta=6 * prob_se)

    def test_reject_missing_or_duplicate_update(self):
        for count in (0, 2):
            source = self.root / "input.cpp"
            source.write_bytes(FIXTURE.read_bytes() * count)
            result = run(sys.executable, BUILD, source, self.output, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"found {count}", result.stderr)
            self.assertFalse(self.output.exists())

    def test_reject_inactive_update(self):
        fixture = FIXTURE.read_text()
        update = next(line for line in fixture.splitlines() if "|| code[c]" in line)
        live = update.replace(" xt[c]", "\n        xt[c]")
        for i, inactive in enumerate((f"/*\n{update}\n*/", f"#if 0\n{update}\n#endif")):
            source = self.root / "input.cpp"
            source.write_text(fixture.replace(update, inactive + "\n" + live))
            output = self.root / str(i)
            result = run(sys.executable, BUILD, source, output, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("active SBC update", result.stderr)
            self.assertFalse((output / "left").exists())

    def test_reject_checkout(self):
        (self.root / ".git").touch()
        result = run(sys.executable, BUILD, FIXTURE, self.output, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside a Git checkout", result.stderr)
        self.assertFalse(self.output.exists())

    def test_no_overwrite(self):
        self.output.mkdir()
        path = self.output / "left.cpp"
        path.write_text("preserve")
        result = run(sys.executable, BUILD, FIXTURE, self.output, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(path.read_text(), "preserve")


if __name__ == "__main__":
    unittest.main()
