import tempfile
import unittest
from pathlib import Path

from scripts.audit_talisman_f11_source_access import parse_noaa_structure


class TalismanSourceAccessAuditTests(unittest.TestCase):
    def test_detects_proxy_rows_and_keeps_chronology_horizons_separate(self):
        content = (
            "# Talisman F11\n"
            "# F11-1 4 100 2\n"
            "# F11-2 9 200 3\n"
            "depth_mm\tage_calBP\td18OcarbVPDB\td13CcarbVPDB\n"
            "4\t755\t-10.2\t-5.1\n"
            "5\t800\t-10.3\t-5.2\n"
        )
        result = parse_noaa_structure(content)
        self.assertTrue(result["data_header_found"])
        self.assertEqual(result["data_row_count"], 2)
        self.assertEqual(result["chronology_horizon_rows"], 2)

    def test_metadata_only_file_is_not_misclassified_as_proxy_data(self):
        content = (
            "# Talisman F11\n"
            "# F11-1 4 100 2\n"
            "# F11-2 9 200 3\n"
            "# Data variables follow below\n"
        )
        result = parse_noaa_structure(content)
        self.assertFalse(result["data_header_found"])
        self.assertEqual(result["data_row_count"], 0)
        self.assertEqual(result["chronology_horizon_rows"], 2)


if __name__ == "__main__":
    unittest.main()
