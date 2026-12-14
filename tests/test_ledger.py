import json
import tempfile
import unittest
from pathlib import Path

from decision_memory.ledger import LedgerError, read_decisions
from tests.test_cli import dm


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name, "ledger.jsonl")

    def write(self, rows):
        self.path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows),
                             encoding="utf-8-sig")

    def decision(self, **kwargs):
        return dict(ev="add", id="D-03", kind="decision", title="파일로 저장",
                    fields={"이유": "오프라인 실행", "정한 사람": "owner"},
                    status="유효", time="2026-12-01T12:00:00+09:00", seq=1, **kwargs)

    def test_replay_preserves_identity_evidence_and_source_bytes(self):
        add = self.decision(commit="abc123", links=["C-01"], files=["store.py"])
        change = dict(ev="set", id="D-03", seq=2, fields={
            "status": "바뀜", "fields_set": {"이유": "新 근거\u2028둘째 줄"},
            "links_add": ["C-01", "D-04"], "files_add": ["new.py"]})
        note = dict(ev="note", id="D-03", seq=3, text="재검토 필요")
        self.write([add, [change, note]])
        before = self.path.read_bytes()
        result = read_decisions(self.path)[0]
        self.assertEqual(result["id"], "D-03")
        self.assertEqual(result["status"], "바뀜")
        self.assertEqual(result["fields"], {"이유": "新 근거\u2028둘째 줄", "정한 사람": "owner"})
        self.assertEqual(result["commit"], "abc123")
        self.assertEqual(result["links"], ["C-01", "D-04"])
        self.assertEqual(result["files"], ["store.py", "new.py"])
        self.assertEqual(result["notes"], [note])
        self.assertEqual([x["event"] for x in result["source_events"]], [add, change, note])
        self.assertEqual(read_decisions(self.path, active=True), [])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [self.path])

    def test_cli_json_and_active_filter_without_store_writes(self):
        self.write([[dict(ev="add", id="W-01", kind="work"), self.decision()]])
        store = Path(self.tmp.name, "unused")
        p = dm("--store", str(store), "ledger", str(self.path), "--active")
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertEqual([e["id"] for e in result], ["D-03"])
        self.assertEqual(result[0]["status"], "유효")
        self.assertNotIn("reviewer", result[0])
        self.assertFalse(store.exists())

    def test_invalid_lines_fail_with_location(self):
        for value in ('{', '[1]', '{"ev":"unknown","id":"D-03"}'):
            with self.subTest(value=value):
                self.path.write_text(value, encoding="utf-8")
                with self.assertRaisesRegex(LedgerError, "1번째 줄"):
                    read_decisions(self.path)
                p = dm("ledger", str(self.path))
                self.assertEqual(p.returncode, 1)
                self.assertNotIn("Traceback", p.stderr)

    def test_invalid_update_and_missing_target(self):
        for fields in ([], {"fields_set": []}, {"links_add": 1}, {"status": None}, {"mystery": True}):
            self.write([self.decision(), dict(ev="set", id="D-03", fields=fields)])
            with self.assertRaises(LedgerError):
                read_decisions(self.path)
        self.write([dict(ev="note", id="D-99", text="missing")])
        with self.assertRaises(LedgerError):
            read_decisions(self.path)

    def test_empty_missing_and_encoding(self):
        self.write([])
        self.assertEqual(read_decisions(self.path), [])
        self.path.write_bytes("잘못된 인코딩".encode("utf-16"))
        with self.assertRaisesRegex(LedgerError, "UTF-8"):
            read_decisions(self.path)
        self.path.unlink()
        p = dm("ledger", str(self.path))
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("Traceback", p.stderr)
