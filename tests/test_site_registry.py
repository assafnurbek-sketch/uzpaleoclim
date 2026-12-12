import unittest

from audit_site_registry import audit_registry


class ArchaeologicalSiteRegistryTests(unittest.TestCase):
    def test_registry_has_220_sites_and_unique_ids(self):
        report = audit_registry()
        self.assertEqual(report["declared_count"], 220)
        self.assertEqual(report["actual_count"], 220)
        self.assertEqual(report["unique_site_ids"], 220)
        self.assertEqual(report["structural_errors"], [])

    def test_missing_metadata_is_reported_not_filled(self):
        report = audit_registry()
        self.assertIn("missing_geo_unit_site_ids", report)
        self.assertIn("missing_region_site_ids", report)
        self.assertIn("missing_period_site_ids", report)
        self.assertIn("not inferred or auto-filled", report["policy"])

    def test_duplicate_names_are_reported_without_auto_merge(self):
        report = audit_registry()
        self.assertIsInstance(report["duplicate_name_groups"], dict)


if __name__ == "__main__":
    unittest.main()
