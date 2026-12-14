import tempfile
import unittest
from pathlib import Path

from scripts.audit_talisman_f11_source_access import parse_noaa_structure


class TalismanSourceAccessAuditTests(unittest.TestCase):
    def test_detects_noaa_multiline_variable_definitions_and_rows(self):
        content = (
            "# Talisman F11\n"
            "# F11-1 4 100 2\n"
            "# F11-2 9 200 3\n"
            "## depth\tdepth,,,millimeter,,speleothems,,,N,\n"
            "## age\tage,,,calendar year before present,,speleothems,,,N,\n"
            "## d18O\tdelta 18O,calcite,,per mil VPDB,,speleothems,,isotope ratio mass spectrometry,N,error 0.1 per mil\n"
            "## d13C\tdelta 13C,calcite,,per mil VPDB,,speleothems,,isotope ratio mass spectrometry,N,error 0.1 per mil\n"
            "4\t755\t-10.2\t-5.1\n"
            "5\t800\t-10.3\t-5.2\n"
        )
        result = parse_noaa_structure(content)
        self.assertTrue(result["data_header_found"])
        self.assertEqual(result["data_columns"], ["depth", "age", "d18O", "d13C"])
        self.assertEqual(result["data_row_count"], 2)
        self.assertEqual(result["chronology_horizon_rows"], 2)
        self.assertEqual(result["age_range"], {"min": 755.0, "max": 800.0})
        self.assertEqual(result["depth_range"], {"min": 4.0, "max": 5.0})


    def test_skips_plain_header_repeated_after_noaa_variable_definitions(self):
        content = (
            "## depth\\tdepth,,,millimeter,,speleothems,,,N,\\n"
            "## age\\tage,,,calendar year before present,,speleothems,,,N,\\n"
            "## d18O\\tdelta 18O,calcite,,per mil VPDB,,speleothems,,,N,\\n"
            "depth\\tage\\td18O\\n"
            "4\\t755\\t-10.2\\n"
        )
        result = parse_noaa_structure(content)
        self.assertEqual(result["data_row_count"], 1)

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
