import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "data" / "scientific_evidence_registry.json"
SCHEMA_PATH = ROOT / "schemas" / "scientific_evidence_registry.schema.json"


class ScientificEvidenceRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        cls.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_registry_and_schema_are_valid_json(self):
        self.assertEqual(self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(self.registry["schema_version"], "1.0.0")

    def test_gap_filling_is_not_enabled_in_foundation_phase(self):
        self.assertIs(self.registry["policy"]["gap_filling_enabled"], False)
        self.assertIs(self.registry["policy"]["synthetic_data_allowed_in_scientific_calibration"], False)

    def test_all_fifteen_workstreams_are_registered_once(self):
        modules = self.registry["modules"]
        self.assertEqual(len(modules), 15)
        self.assertEqual({m["id"] for m in modules}, {f"M{i:02d}" for i in range(1, 16)})
        self.assertEqual(len({m["id"] for m in modules}), 15)

    def test_each_module_has_evidence_method_validation_and_status(self):
        required = {"id", "name", "required_evidence", "methods", "validation", "known_blockers", "status"}
        for module in self.registry["modules"]:
            self.assertTrue(required.issubset(module))
            self.assertTrue(module["required_evidence"])
            self.assertTrue(module["methods"])
            self.assertTrue(module["validation"])

    def test_reference_links_point_to_registered_modules(self):
        module_ids = {m["id"] for m in self.registry["modules"]}
        self.assertGreaterEqual(len(self.registry["references"]), 8)
        for reference in self.registry["references"]:
            self.assertTrue(reference["id"])
            self.assertTrue(reference["title"])
            self.assertTrue(reference["url"].startswith("https://"))
            self.assertTrue(set(reference["use_for"]).issubset(module_ids))


if __name__ == "__main__":
    unittest.main()
