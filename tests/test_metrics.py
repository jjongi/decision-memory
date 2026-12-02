import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))
from metrics import evaluate, load_jsonl, similarity  # noqa: E402


class MetricsTest(unittest.TestCase):
    def test_handmade_predictions_match_hand_calculation(self):
        """eval/handmade_predictions.jsonl 손 계산
        추출 : G-01 TP(줄 맞음), G-02 TP(줄 틀림), G-12 FP, 나머지 결정 9건 FN
        충돌 : G-15 TP(인용 맞음), G-16 TP(인용 틀림), G-23 FP(대체된 B-06), 나머지 5쌍 FN
        근거 : (1 + 1) / (2 + 2)
        """
        res = evaluate(load_jsonl(ROOT / "golden/golden_v0.1.jsonl"),
                       load_jsonl(ROOT / "eval/handmade_predictions.jsonl"))
        e, c, g = res["extraction"], res["conflict"], res["grounding"]
        self.assertEqual((e["tp"], e["fp"], e["fn"]), (2, 1, 9))
        self.assertEqual((c["tp"], c["fp"], c["fn"]), (2, 1, 5))
        self.assertAlmostEqual(e["precision"], 2 / 3)
        self.assertAlmostEqual(e["recall"], 2 / 11)
        self.assertAlmostEqual(c["precision"], 2 / 3)
        self.assertAlmostEqual(c["recall"], 2 / 7)
        self.assertEqual((g["matched"], g["of_tp"]), (2, 4))

    def test_no_predictions_gives_none_precision(self):
        res = evaluate(load_jsonl(ROOT / "golden/golden_v0.1.jsonl"), [])
        self.assertIsNone(res["conflict"]["precision"])
        self.assertEqual(res["conflict"]["recall"], 0.0)

    def test_gamed_predictions_do_not_score(self):
        """Inspection F-03 : 한 글자 문장 · 입력 전체 인용으로 만점을 받을 수 없음."""
        gold = load_jsonl(ROOT / "golden/golden_v0.1.jsonl")
        preds = []
        for g in gold:
            if g["type"] == "decision":
                preds.append({"id": g["id"], "is_decision": True, "statement": "다",
                              "evidence_line": g["label"]["evidence_line"]})
            elif g["type"] == "conflict":
                preds.append({"id": g["id"], "conflicts_with": g["label"]["conflicts_with"], "evidence_quote": g["input"]})
        res = evaluate(gold, preds)
        self.assertEqual(res["extraction"]["tp"], 0)
        self.assertLess(res["grounding"]["rate"] or 0, 0.5)

    def test_similarity(self):
        self.assertEqual(similarity("토큰은 HttpOnly 쿠키에 저장", "토큰은 HttpOnly 쿠키에 저장한다"), 1.0)
        self.assertLess(similarity("다크 모드", "로그에 본문 금지"), 0.2)


if __name__ == "__main__":
    unittest.main()
