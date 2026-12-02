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

    def test_non_utf8_input_is_explained(self):
        """Inspection F-04 : cp949 · UTF-16 파일은 traceback 없이 안내, BOM은 처리."""
        text = "사용자: 결정: 저장소는 JSONL 파일로 한다.\n"
        with tempfile.TemporaryDirectory() as t:
            for name, data in (("cp.txt", text.encode("cp949")), ("u16.txt", text.encode("utf-16"))):
                Path(t, name).write_bytes(data)
                p = dm("extract", str(Path(t, name)))
                self.assertEqual(p.returncode, 1)
                self.assertIn("UTF-8", p.stderr)
                self.assertNotIn("Traceback", p.stderr)
            Path(t, "bom.txt").write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
            p = dm("extract", str(Path(t, "bom.txt")))
            self.assertEqual(p.returncode, 0)
            self.assertIn('"statement": "저장소는 JSONL 파일로 한다"', p.stdout)

    def test_demo_script(self):
        p = subprocess.run([sys.executable, "scripts/demo.py"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
