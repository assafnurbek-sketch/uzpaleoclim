import unittest
import json
import tempfile
import zipfile
from pathlib import Path

from scripts.fetch_pages2k_reference_series import (
    BASE_URL,
    RECORDS,
    parse_noaa_paleo_text,
    parse_lipd_bundle,
)


SAMPLE = """# Site_Name: Test Mountain
# Northernmost_Latitude: 42.2
# Easternmost_Longitude: 79.05
# Elevation: 320
# Investigators: Cook et al.
# DOI: 10.1000/example
##year\tYear AD, ,,AD, , tree, ,,N,
##trsgi\t,,,NA,summer,tree,,,
# Data:
year           trsgi
1959.0         0.91
1960.0         nan
1961.0         1.04
"""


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

    def test_noaa_paleo_parser_extracts_seasonality_and_skips_nan(self):
        metadata, variables, data = parse_noaa_paleo_text(SAMPLE)
        self.assertEqual(metadata["Site_Name"], "Test Mountain")
        self.assertEqual(metadata["proxy_variable"], "trsgi")
        self.assertEqual(variables["trsgi"]["seasonality"], "summer")
        self.assertEqual(data, [(1959, 0.91), (1961, 1.04)])

    def test_lipd_bundle_parser_reads_metadata_and_proxy_values(self):
        payload = {
            "geo": {"geometry": {"coordinates": [79.05, 42.2, 4000]}},
            "paleoData": [{
                "paleoMeasurementTable": [{
                    "columns": [
                        {
                            "variableName": "trsgi",
                            "climateInterpretation": {
                                "variable": "T",
                                "seasonality": "summer",
                                "interpDirection": "positive",
                            },
                            "proxyObservation": "TRW",
                            "QCnotes": "Elevation estimated from GoogleEarth.",
                        },
                        {"variableName": "year"},
                    ]
                }]
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.lpd"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("data/sample.jsonld", json.dumps(payload))
                archive.writestr("data/sample.csv", "0.91,1959.0\\n1.04,1961.0\\n")
            metadata, data = parse_lipd_bundle(path)
        self.assertEqual(data, [(1959, 0.91), (1961, 1.04)])
        self.assertEqual(metadata["climate_interpretation"]["seasonality"], "summer")
        self.assertEqual(metadata["climate_interpretation"]["interpDirection"], "positive")
        self.assertEqual(metadata["coordinates_lon_lat_elevation"], [79.05, 42.2, 4000])
        self.assertFalse(metadata["data_processing_metadata_present"])

    def test_noaa_paleo_parser_rejects_duplicate_years(self):
        duplicate = SAMPLE.replace("1961.0         1.04", "1959.0         1.04")
        with self.assertRaisesRegex(ValueError, "duplicate years"):
            parse_noaa_paleo_text(duplicate)


if __name__ == "__main__":
    unittest.main()
