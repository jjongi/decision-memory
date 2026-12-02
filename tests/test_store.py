import json
import tempfile
import unittest
from pathlib import Path

from decision_memory.store import Store, StoreError

CAND = {
    "schema_version": "0.1",
    "statement": "결정 저장소는 JSONL 파일로 한다",
    "rationale": "이력을 지우지 않고 남기기 위해",
    "evidence": [{"source": "manual", "locator": "test"}],
    "status": "proposed",
    "created_at": "2026-12-01T21:00:00+09:00",
}


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "s")

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_assigns_sequential_ids(self):
        a = self.store.add(dict(CAND))
        b = self.store.add(dict(CAND))
        self.assertEqual((a["id"], b["id"]), ("D-001", "D-002"))
        self.assertEqual(self.store.get("D-002")["statement"], CAND["statement"])

    def test_accept_requires_reviewer(self):
        with self.assertRaises(StoreError):
            self.store.add(dict(CAND), accept=True)
        rec = self.store.add(dict(CAND), accept=True, reviewer="owner")
        self.assertEqual((rec["status"], rec["reviewer"]), ("accepted", "owner"))

    def test_rejects_invalid_and_preset_id(self):
        bad = dict(CAND)
        del bad["rationale"]
        with self.assertRaises(StoreError):
            self.store.add(bad)
        with self.assertRaises(StoreError):
            self.store.add(dict(CAND, id="D-777"))
        self.assertEqual(self.store.records(), {})

    def test_candidate_cannot_self_approve(self):
        """Inspection F-01 : 후보 JSON의 status · reviewer로 승인을 건너뛸 수 없음."""
        for status in ("accepted", "superseded", "rejected"):
            with self.assertRaises(StoreError):
                self.store.add(dict(CAND, status=status))
        with self.assertRaises(StoreError):
            self.store.add(dict(CAND, reviewer="someone"))
        with self.assertRaises(StoreError):
            self.store.add(["not", "a", "dict"])
        self.assertEqual(self.store.records(), {})

    def test_broken_event_line_is_reported(self):
        self.store.dir.mkdir(parents=True)
        self.store.path.write_text('{"ev": "add", "seq": 1}\n', encoding="utf-8")
        with self.assertRaises(StoreError):
            self.store.records()

    def test_relation_target_must_exist(self):
        with self.assertRaises(StoreError):
            self.store.add(dict(CAND, relations=[{"type": "supersedes", "target": "D-001"}]))
        self.store.add(dict(CAND))
        rec = self.store.add(dict(CAND, relations=[{"type": "supersedes", "target": "D-001"}]))
        self.assertEqual(rec["id"], "D-002")

    def test_append_only_file_survives_reload(self):
        self.store.add(dict(CAND))
        self.store.add(dict(CAND))
        lines = self.store.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(l)["seq"] for l in lines], [1, 2])
        self.assertEqual(sorted(Store(self.store.dir).records()), ["D-001", "D-002"])

    def test_missing_id(self):
        with self.assertRaises(StoreError):
            self.store.get("D-404")


if __name__ == "__main__":
    unittest.main()
