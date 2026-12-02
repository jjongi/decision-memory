"""check_dod.py가 비어 있거나 틀린 산출물을 FAIL로 잡는지 (Inspection F-06, F-07)."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_dod  # noqa: E402


class CheckDodMutationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for d in ("docs", "golden", "examples", "eval"):
            shutil.copytree(ROOT / d, self.root / d)

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, rel, fn):
        p = self.root / rel
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")

    def golden(self, fn):
        p = self.root / "golden" / "golden_v0.1.jsonl"
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        fn(rows)
        p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")

    def test_untouched_copy_passes(self):
        for f in (check_dod.check_problem, check_dod.check_schema, check_dod.check_golden,
                  check_dod.check_eval, check_dod.check_risks):
            self.assertTrue(f(self.root)[0], f.__name__)

    def test_problem_empty_definition_row_fails(self):
        def blank(t):
            lines = t.splitlines()
            return "\n".join("| 정의 | | |" if l.startswith("| 정의 |") else l for l in lines)
        self.edit("docs/problem.md", blank)
        self.assertFalse(check_dod.check_problem(self.root)[0])

    def test_problem_nonscope_counts_only_its_section(self):
        def move(t):
            head, rest = t.split("## 비범위", 1)
            items = "\n".join(l for l in rest.splitlines() if l[:2].rstrip(".").isdigit())
            return head + "## 비범위\n1. 하나\n\n## 기타\n" + items + "\n"
        self.edit("docs/problem.md", move)
        self.assertFalse(check_dod.check_problem(self.root)[0])

    def test_golden_empty_conflict_label_fails(self):
        def f(rows):
            r = next(r for r in rows if r["type"] == "conflict")
            r["label"]["conflicts_with"] = []
        self.golden(f)
        self.assertFalse(check_dod.check_golden(self.root)[0])

    def test_golden_empty_quote_fails(self):
        def f(rows):
            next(r for r in rows if r["type"] == "conflict")["label"]["evidence_quote"] = ""
        self.golden(f)
        self.assertFalse(check_dod.check_golden(self.root)[0])

    def test_golden_flipped_decision_fails(self):
        def f(rows):
            next(r for r in rows if r["type"] == "decision")["label"]["is_decision"] = False
        self.golden(f)
        self.assertFalse(check_dod.check_golden(self.root)[0])

    def test_golden_superseded_target_fails(self):
        def f(rows):
            next(r for r in rows if r["type"] == "conflict")["label"]["conflicts_with"] = ["B-06"]
        self.golden(f)
        self.assertFalse(check_dod.check_golden(self.root)[0])

    def test_risks_placeholder_fails(self):
        def f(t):
            return t.replace("| owner | 4주차 (E2 결과) |", "| TBD | - |")
        self.edit("docs/risks.md", f)
        self.assertFalse(check_dod.check_risks(self.root)[0])

    def test_risks_topics_in_one_row_fails(self):
        def f(t):
            out = []
            for l in t.splitlines():
                if l.startswith("| R4 "):
                    l = l.replace("데이터 보존", "기타")
                if l.startswith("| R1 "):
                    l = l.replace("개인정보", "개인정보 · 보존")
                out.append(l)
            return "\n".join(out)
        self.edit("docs/risks.md", f)
        self.assertFalse(check_dod.check_risks(self.root)[0])


if __name__ == "__main__":
    unittest.main()
