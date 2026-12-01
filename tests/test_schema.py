import glob
import json
import unittest
from pathlib import Path

from decision_memory.schema import validate

ROOT = Path(__file__).resolve().parent.parent


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


class SchemaTest(unittest.TestCase):
    def test_examples_pass(self):
        files = sorted(glob.glob(str(ROOT / "examples/decisions/*.json")))
        self.assertGreaterEqual(len(files), 5)
        for p in files:
            self.assertEqual(validate(load(p)), [], p)

    def test_counterexamples_fail(self):
        files = sorted(glob.glob(str(ROOT / "examples/invalid/*.json")))
        self.assertGreaterEqual(len(files), 5)
        for p in files:
            self.assertNotEqual(validate(load(p)), [], p)

    def test_unknown_field_rejected(self):
        d = load(ROOT / "examples/decisions/D-002.json")
        d["stauts"] = "accepted"
        self.assertTrue(any("stauts" in e for e in validate(d)))

    def test_candidate_without_id(self):
        d = load(ROOT / "examples/decisions/D-002.json")
        del d["id"]
        self.assertNotEqual(validate(d), [])
        self.assertEqual(validate(d, skip_required=("id",)), [])

    def test_matches_jsonschema_if_installed(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema 없음 (선택 사항)")
        schema = load(ROOT / "schema/decision.schema.json")
        for p in sorted(glob.glob(str(ROOT / "examples/*/*.json"))):
            self.assertEqual(jsonschema.Draft7Validator(schema).is_valid(load(p)), not validate(load(p)), p)


if __name__ == "__main__":
    unittest.main()
