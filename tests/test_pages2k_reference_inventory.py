import tempfile
import unittest
from pathlib import Path

from scripts.fetch_pages2k_reference_series import BASE_URL, RECORDS


class Pages2kReferenceInventoryTests(unittest.TestCase):
    def test_fixed_v2_dataset_and_all_repository_kyrgyz_reference_records(self):
        self.assertIn("data-version-2.0.0", BASE_URL)
        self.assertEqual(len(RECORDS), 13)
        self.assertIn("KYRG012", RECORDS)
        self.assertIn("KYRG015", RECORDS)
        self.assertIn("KYRG002", RECORDS)
        self.assertIn("KYRG011", RECORDS)

    def test_record_file_stems_are_unique(self):
        self.assertEqual(len(set(RECORDS.values())), len(RECORDS))
        self.assertTrue(all(stem.startswith("Asi-KYRG") for stem in RECORDS.values()))


if __name__ == "__main__":
    unittest.main()
