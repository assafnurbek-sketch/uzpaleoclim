import json
import unittest
from pathlib import Path

from provenance_runtime import PROVENANCE_CLASSES, ProvenanceRun


ROOT = Path(__file__).resolve().parents[1]


class ProvenanceVocabularyTests(unittest.TestCase):
    def test_runtime_accepts_every_registry_evidence_class(self):
        registry = json.loads(
            (ROOT / "data/scientific_evidence_registry.json").read_text(encoding="utf-8")
        )
        self.assertTrue(set(registry["evidence_classes"]).issubset(PROVENANCE_CLASSES))

    def test_external_data_can_be_recorded(self):
        run = ProvenanceRun(site_name="provenance-contract-test")
        event = run.record_source("ERA5-TEST", provenance_class="EXTERNAL_DATA")
        self.assertEqual(event["provenance_class"], "EXTERNAL_DATA")

    def test_derived_and_synthetic_test_classes_can_be_recorded(self):
        run = ProvenanceRun(site_name="provenance-contract-test")
        derived = run.record_source("DERIVED-TEST", provenance_class="DERIVED")
        synthetic = run.record_source("SYNTHETIC-TEST", provenance_class="SYNTHETIC_TEST")
        self.assertEqual(derived["provenance_class"], "DERIVED")
        self.assertEqual(synthetic["provenance_class"], "SYNTHETIC_TEST")


if __name__ == "__main__":
    unittest.main()
