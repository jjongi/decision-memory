import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def dm(*args, env=None):
    return subprocess.run([sys.executable, "-m", "decision_memory", *args], cwd=ROOT, env=env,
                          capture_output=True, text=True, encoding="utf-8")


class CliTest(unittest.TestCase):
    def test_validate_exit_codes(self):
        self.assertEqual(dm("validate", "examples/decisions/D-004.json").returncode, 0)
        self.assertEqual(dm("validate", "examples/invalid/bad_status.json").returncode, 1)

    def test_extract_no_decision_exit_2(self):
        self.assertEqual(dm("extract", "examples/inputs/no_decision.txt").returncode, 2)

    def test_show_missing_exit_1(self):
        with tempfile.TemporaryDirectory() as t:
            env = dict(os.environ, DM_STORE=t, PYTHONIOENCODING="utf-8")
            p = dm("show", "D-001", env=env)
            self.assertEqual(p.returncode, 1)
            self.assertIn("없음", p.stderr)

    def test_demo_script(self):
        p = subprocess.run([sys.executable, "scripts/demo.py"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
