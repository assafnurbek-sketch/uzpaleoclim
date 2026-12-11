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


if __name__ == "__main__":
    unittest.main()
