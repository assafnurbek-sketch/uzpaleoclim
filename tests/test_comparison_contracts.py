import unittest
from unittest.mock import patch

import compare_sites


class ComparisonInputContractTests(unittest.TestCase):
    def test_empty_site_selection_is_rejected(self):
        with patch.object(compare_sites, "load_all_presets", return_value={"site-a": {}}):
            with self.assertRaisesRegex(ValueError, "At least one"):
                compare_sites.run_multi_site_comparison([])

    def test_unknown_site_id_is_rejected_not_silently_skipped(self):
        with patch.object(compare_sites, "load_all_presets", return_value={"uzpac_site_001": {}}):
            with self.assertRaisesRegex(ValueError, "Unknown archaeological site IDs"):
                compare_sites.run_multi_site_comparison(["does-not-exist"])

    def test_invalid_period_is_rejected_before_analysis(self):
        with patch.object(compare_sites, "load_all_presets", return_value={"uzpac_site_001": {}}):
            with self.assertRaisesRegex(ValueError, "Invalid comparison period"):
                compare_sites.run_multi_site_comparison(["uzpac_site_001"], 500, 300, 10)


if __name__ == "__main__":
    unittest.main()
