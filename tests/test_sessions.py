import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from decision_memory.store import Store, StoreError
from decision_memory.review import ReviewError
from decision_memory.sessions import make_snapshot, save_snapshot, read_snapshot, recheck, digest
from tests.test_cli import dm


def candidate(statement="결정 저장소는 JSONL 파일로 둔다"):
    return dict(schema_version="0.1", statement=statement, rationale="변경 이력을 쉽게 검토하기 위해",
                evidence=[dict(source="manual", locator="synthetic:milestone4")], status="proposed",
                created_at="2026-12-15T10:00:00+09:00")


class SessionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = Store(self.root / "store")
        self.old = self.store.add(candidate(), accept=True, reviewer="owner")
        self.proposal = "결정 저장소를 SQLite로 바꾸자"
        self.snapshot = self.root / "review.json"

    def baseline(self):
        obj = make_snapshot(self.proposal, "dm", self.store.path)
        save_snapshot(obj, self.snapshot)
        return obj

    def replace(self):
        return self.store.supersede(self.old["id"], candidate("결정 저장소는 SQLite 파일로 둔다"), "owner", "조회 방식 변경")

    def test_one_event_replays_both_states_and_keeps_prefix(self):
        before = self.store.path.read_bytes()
        new = self.replace()
        self.assertTrue(self.store.path.read_bytes().startswith(before))
        self.assertEqual(len(self.store.events()), 2)
        event = self.store.events()[-1]
        self.assertEqual((event["ev"], event["target"], event["reviewer"], event["reason"]),
                         ("supersede", "D-001", "owner", "조회 방식 변경"))
        self.assertTrue(event["time"])
        fresh = Store(self.store.dir)
        self.assertEqual(fresh.get("D-001")["status"], "superseded")
        self.assertEqual(fresh.get(new["id"])["status"], "accepted")
        self.assertIn(dict(type="supersedes", target="D-001"), new["relations"])

    def test_invalid_approval_never_writes(self):
        before = self.store.path.read_bytes()
        cases = [dict(reviewer=" "), dict(reason=" "), dict(target="D-999"),
                 dict(candidate=dict(candidate(), status="accepted")),
                 dict(candidate=dict(candidate(), reviewer="forged")),
                 dict(candidate=dict(candidate(), id="D-777")),
                 dict(candidate=dict(candidate(), relations=[dict(type="supersedes", target="D-999")])),
                 dict(candidate={})]
        for kwargs in cases:
            args = dict(target="D-001", candidate=candidate(), reviewer="owner", reason="변경")
            args.update(kwargs)
            with self.subTest(kwargs=kwargs), self.assertRaises(StoreError):
                self.store.supersede(**args)
            self.assertEqual(self.store.path.read_bytes(), before)
        self.replace()
        after = self.store.path.read_bytes()
        with self.assertRaises(StoreError):
            self.replace()
        self.assertEqual(self.store.path.read_bytes(), after)

    def test_candidate_not_mutated_and_wrong_relations_rejected(self):
        c = candidate()
        original = copy.deepcopy(c)
        self.store.supersede("D-001", c, "owner", "변경")
        self.assertEqual(c, original)
        other = self.store.add(candidate(), accept=True, reviewer="owner")
        c["relations"] = [dict(type="supersedes", target="D-002")]
        with self.assertRaises(StoreError):
            self.store.supersede(other["id"], c, "owner", "변경")

    def test_append_failure_rolls_back(self):
        before = self.store.path.read_bytes()
        with patch("decision_memory.store.os.fsync", side_effect=OSError("synthetic fsync failure")):
            with self.assertRaises(OSError):
                self.replace()
        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual(self.store.get("D-001")["status"], "accepted")

    def test_add_cannot_bypass_supersede_approval(self):
        before = self.store.path.read_bytes()
        c = candidate()
        c["relations"] = [dict(type="supersedes", target="D-001")]
        with self.assertRaises(StoreError):
            self.store.add(c, accept=True, reviewer="owner")
        self.assertEqual(self.store.path.read_bytes(), before)

    def test_legacy_no_final_newline_and_invalid_event(self):
        self.store.path.write_bytes(self.store.path.read_bytes().rstrip(b"\n"))
        self.replace()
        self.assertEqual(Store(self.store.dir).get("D-001")["status"], "superseded")
        event = self.store.events()[-1]
        event["reviewer"] = "forged"
        lines = self.store.path.read_bytes().split(b"\n")
        self.store.path.write_bytes(lines[0] + b"\n" + json.dumps(event).encode("utf-8") + b"\n")
        with self.assertRaises(StoreError):
            self.store.records()

    def test_truncated_event_does_not_apply_half_change(self):
        self.replace()
        lines = self.store.path.read_bytes().split(b"\n")
        self.store.path.write_bytes(lines[0] + b"\n" + lines[1][:20])
        with self.assertRaises(StoreError):
            Store(self.store.dir).records()

    def test_new_process_reproduces_and_explains_replacement(self):
        self.baseline()
        p = dm("recheck", str(self.snapshot))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(json.loads(p.stdout)["reproducible"])
        self.replace()
        p = dm("recheck", str(self.snapshot))
        self.assertEqual(p.returncode, 0, p.stderr)
        obj = json.loads(p.stdout)
        self.assertEqual(obj["previous_result"], "conflict_candidate")
        self.assertEqual(obj["current_result"], "needs_review")
        self.assertEqual(obj["changed_decision_ids"], ["D-001", "D-002"])
        self.assertEqual(obj["supersede_events"][0]["target"], "D-001")
        self.assertEqual(obj["removed_findings"][0]["decision_id"], "D-001")
        self.assertEqual(obj["added_findings"][0]["decision_id"], "D-002")
        p = dm("--store", str(self.store.dir), "show", "D-001")
        self.assertEqual(json.loads(p.stdout)["status"], "superseded")

    def test_snapshot_integrity_missing_source_and_no_overwrite(self):
        obj = self.baseline()
        before = self.snapshot.read_bytes()
        with self.assertRaises(FileExistsError):
            save_snapshot(obj, self.snapshot)
        self.assertEqual(self.snapshot.read_bytes(), before)
        obj["proposal"] = "수정"
        self.snapshot.write_text(json.dumps(obj), encoding="utf-8")
        with self.assertRaises(ReviewError):
            read_snapshot(self.snapshot)
        self.snapshot.write_bytes(before)
        self.store.path.unlink()
        with self.assertRaises(ReviewError):
            recheck(self.snapshot)

    def test_rule_change_and_multiple_factors_are_reported(self):
        self.baseline()
        self.replace()
        with patch("decision_memory.sessions.rules_version", return_value="synthetic-next-version"):
            obj = recheck(self.snapshot)
        self.assertFalse(obj["rules_comparable"])
        self.assertIn("rules_changed", obj["changed_factors"])
        self.assertIn("decisions_changed", obj["changed_factors"])

    def test_ledger_recheck_is_read_only_and_never_claims_approval(self):
        path = self.root / "ledger.jsonl"
        event = dict(ev="add", id="D-08", kind="decision", title="결정 저장소는 JSONL", status="유효")
        path.write_text(json.dumps(event), encoding="utf-8")
        save_snapshot(make_snapshot(self.proposal, "ledger", path), self.snapshot)
        with path.open("a", encoding="utf-8") as f:
            f.write("\n" + json.dumps(dict(ev="set", id="D-08", fields=dict(status="바뀜"))))
        before = path.read_bytes()
        obj = recheck(self.snapshot)
        self.assertEqual(obj["current_result"], "no_detection")
        self.assertEqual(obj["supersede_events"], [])
        self.assertEqual(path.read_bytes(), before)

    def test_cli_save_supersede_and_recheck(self):
        proposal = self.root / "proposal.txt"
        proposal.write_text(self.proposal, encoding="utf-8")
        replacement = self.root / "replacement.json"
        replacement.write_text(json.dumps(candidate("결정 저장소는 SQLite로 둔다")), encoding="utf-8")
        p = dm("--store", str(self.store.dir), "review", str(proposal), "--save-review", str(self.snapshot))
        self.assertEqual(p.returncode, 0, p.stderr)
        p = dm("--store", str(self.store.dir), "supersede", "D-001", str(replacement), "--reviewer", "owner", "--reason", "조회 변경")
        self.assertEqual(p.returncode, 0, p.stderr)
        p = dm("recheck", str(self.snapshot))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(json.loads(p.stdout)["reproducible"])
        self.assertEqual(json.loads(p.stdout)["supersede_events"][0]["reviewer"], "owner")
