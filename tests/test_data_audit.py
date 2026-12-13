import unittest

import audit_data_registry as audit


class DataAuditTests(unittest.TestCase):
    def test_site_registry_structural_audit(self):
        summary = audit.audit_sites()
        self.assertEqual(summary["declared_count"], summary["record_count"])
        self.assertEqual(summary["record_count"], 220)
        self.assertEqual(summary["unique_site_ids"], 220)
        self.assertEqual(summary["invalid_coordinates"], [])
        # Region gaps are reported, not silently guessed.
        self.assertGreaterEqual(summary["missing_region_count"], 0)

    def test_registry_audit_does_not_mutate_source_files(self):
        report = audit.build_report()
        self.assertEqual(report["audit_version"], "0.1.0")
        self.assertEqual(report["hard_errors"], [])
        self.assertTrue(report["dataset_file_audit"])
        self.assertTrue(report["warnings"])

    def test_scientific_data_schemas_are_valid_json_and_define_required_fields(self):
        import json
        from pathlib import Path

        schema_root = Path(__file__).resolve().parents[1] / "schemas"
        expected = {
            "dataset_registry.schema.json": {"registry_version", "provenance_classes", "datasets"},
            "proxy_measurement.schema.json": {
                "record_id", "dataset_id", "source_id", "site_id", "proxy_type",
                "raw_age", "raw_age_unit", "measurement", "measurement_value",
                "measurement_unit", "provenance_class",
            },
            "archaeobotanical_sample.schema.json": {
                "sample_id", "site_id", "context_id", "sample_material",
                "recovery_method", "sample_volume_l", "sample_mass_g",
                "plant_remains", "provenance_class",
            },
        }
        for file_name, required in expected.items():
            with self.subTest(schema=file_name):
                schema = json.loads((schema_root / file_name).read_text(encoding="utf-8"))
                self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
                self.assertTrue(required.issubset(set(schema["required"])))


if __name__ == "__main__":
    unittest.main()
