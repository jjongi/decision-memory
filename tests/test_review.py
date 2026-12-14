import json
import tempfile
import unittest
from pathlib import Path

from decision_memory.review import ReviewError, review
from tests.test_cli import dm


def decision(statement, status="accepted", **extra):
    return dict(schema_version="0.1", created_at="2026-12-01T12:00:00+09:00",
                id="D-701", statement=statement, status=status,
                rationale="합성 검증을 위한 정책", evidence=[{"source": "manual", "locator": "synthetic:1"}], **extra)


class ReviewTest(unittest.TestCase):
    def test_new_synthetic_scenarios(self):
        cases = [
            ("표준 라이브러리만 사용한다", "외부 패키지를 설치하자", "conflict_candidate"),
            ("표준 라이브러리만 사용한다", "외부 패키지를 설치하지 말자", "no_detection"),
            ("표준 라이브러리만 사용한다", "만약 외부 패키지를 설치한다면?", "needs_review"),
            ("표준 라이브러리만 사용한다", '인용: "외부 패키지를 설치하자"', "needs_review"),
            ("표준 라이브러리만 사용한다", "외부 라이브러리 목록을 보자", "needs_review"),
            ("표준 라이브러리만 사용한다", "외부 패키지를 설치 안 한다", "needs_review"),
            ("표준 라이브러리만 사용한다", "외부 패키지 설치 오류 기록", "needs_review"),
            ("충돌은 자동으로 막지 않는다", "충돌을 자동 차단하자", "conflict_candidate"),
            ("충돌은 자동으로 막지 않는다", "충돌을 자동 차단하지 말자", "no_detection"),
            ("결정 저장소는 JSONL이다", "결정 저장소를 PostgreSQL로 전환하자", "conflict_candidate"),
            ("결정 저장소는 SQLite이다", "결정 저장소를 JSONL로 바꾸자", "conflict_candidate"),
            ("결정 저장소는 JSONL이다", "화면 테마를 바꾸자", "no_detection"),
            ("결정 저장소는 JSONL이다", "다른 프로젝트의 저장소를 SQLite로 전환하자", "needs_review"),
            ("첫 마일스톤은 표준 라이브러리만 사용", "외부 패키지를 설치하자", "needs_review"),
        ]
        for statement, proposal, expected in cases:
            with self.subTest(proposal=proposal, statement=statement):
                out = review(proposal, [decision(statement)], "dm", "synthetic")
                self.assertEqual(out["result"], expected)
                for finding in out["findings"]:
                    self.assertIn(finding["proposal_quote"], proposal)
                    self.assertIn(finding["proposal_quote"], proposal.split("\n")[finding["proposal_line"] - 1])
                    self.assertEqual(finding["decision_evidence"], decision(statement)["evidence"])

    def test_only_active_records_and_unknown_rules(self):
        for status in ("proposed", "superseded", "rejected", "유효"):
            out = review("외부 패키지를 설치하자", [decision("표준 라이브러리만 사용", status)], "dm", "test")
            self.assertEqual(out["checked_decisions"], 0)
            self.assertEqual(out["result"], "no_detection")
        out = review("기능을 추가하자", [decision("버튼 색상은 초록색")], "dm", "test")
        self.assertEqual(out["unsupported_decision_ids"], ["D-701"])

    def test_scope_is_not_silently_assumed(self):
        rec = decision("표준 라이브러리만 사용", scope={"files": ["app.py"]})
        self.assertEqual(review("외부 패키지를 설치하자", [rec], "dm", "test")["result"], "needs_review")

    def test_ledger_native_identity_and_no_approval_conversion(self):
        rec = dict(id="D-08", status="유효", title="표준 라이브러리만 사용", fields={"이유": "로컬 실행"}, source_events=[{"line": 1}])
        out = review("설명을 읽자\n외부 패키지를 설치하자", [rec], "ledger", "synthetic.jsonl")
        f = out["findings"][0]
        self.assertEqual((f["decision_id"], f["status"], f["source"], f["proposal_line"]), ("D-08", "유효", "ledger", 2))
        self.assertEqual(f["decision_evidence"], rec["source_events"])
        rec["status"] = "바뀜"
        self.assertEqual(review("외부 패키지를 설치하자", [rec], "ledger", "test")["findings"], [])

    def test_cli_both_sources_are_read_only_and_conflicts_exit_zero(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            proposal = root / "proposal.txt"
            proposal.write_text("외부 패키지를 설치하자", encoding="utf-8-sig")
            native = root / "ledger.jsonl"
            native.write_text(json.dumps(dict(ev="add", id="D-08", kind="decision", title="표준 라이브러리만 사용", status="유효")), encoding="utf-8")
            store = root / "store"
            store.mkdir()
            original = store / "decisions.jsonl"
            original.write_text(json.dumps(dict(ev="add", record=decision("표준 라이브러리만 사용"))), encoding="utf-8")
            before = {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            for args in (("--store", str(store), "review", str(proposal)), ("review", str(proposal), "--ledger", str(native))):
                p = dm(*args)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(json.loads(p.stdout)["result"], "conflict_candidate")
            self.assertEqual(before, {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()})
            p = dm("--store", str(store), "review", str(proposal), "--ledger", str(native))
            self.assertEqual(p.returncode, 1)
            self.assertNotIn("Traceback", p.stderr)

    def test_empty_missing_store_and_bad_input(self):
        with self.assertRaises(ReviewError):
            review(" ", [], "dm", "test")
        with tempfile.TemporaryDirectory() as t:
            proposal = Path(t, "proposal.txt")
            proposal.write_text("새 제안", encoding="utf-8")
            p = dm("--store", str(Path(t, "missing")), "review", str(proposal))
            self.assertEqual(p.returncode, 1)
            proposal.write_bytes("새 제안".encode("utf-16"))
            p = dm("review", str(proposal))
            self.assertEqual(p.returncode, 1)
            self.assertIn("UTF-8", p.stderr)
