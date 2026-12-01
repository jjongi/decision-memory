import unittest
from pathlib import Path

from decision_memory.extract import extract
from decision_memory.schema import validate

ROOT = Path(__file__).resolve().parent.parent


class ExtractTest(unittest.TestCase):
    def test_storage_example(self):
        text = (ROOT / "examples/inputs/storage_choice.txt").read_text(encoding="utf-8")
        cand, warns = extract(text, "storage_choice.txt", created_at="2026-12-01T21:00:00+09:00")
        self.assertEqual(cand["statement"], "결정 저장소는 덧붙이기만 하는 JSONL 파일로 한다")
        self.assertEqual(cand["evidence"][0]["locator"], "storage_choice.txt:line 3")
        self.assertEqual(cand["alternatives"][0]["option"], "SQLite")
        self.assertEqual(cand["scope"]["files"], ["decision_memory/store.py"])
        self.assertEqual(cand["status"], "proposed")
        self.assertEqual(warns, [])
        self.assertEqual(validate(cand, skip_required=("id",)), [])

    def test_no_decision(self):
        cand, warns = extract("사용자: 오늘 테스트 몇 개 통과했어?\n에이전트: 모두 통과했습니다.")
        self.assertIsNone(cand)
        self.assertTrue(warns)

    def test_missing_rationale_warns(self):
        cand, warns = extract("사용자: 결정: 설정은 config.toml 하나로 둔다.", created_at="2026-12-01T00:00:00+09:00")
        self.assertIn("확인 필요", cand["rationale"])
        self.assertTrue(any("근거" in w for w in warns))
        self.assertEqual(validate(cand, skip_required=("id",)), [])

    def test_deterministic(self):
        t = "사용자: 결정: 테스트는 pytest로 간다.\n사용자: 모두 익숙하기 때문."
        self.assertEqual(extract(t, created_at="x")[0], extract(t, created_at="x")[0])


if __name__ == "__main__":
    unittest.main()
