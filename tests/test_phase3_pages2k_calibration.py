import unittest

from scripts.run_phase3_pages2k_calibration import (
    candidate_labels_for_seasonality,
    map_pages2k_climate_locations,
)


class Pages2kCalibrationTests(unittest.TestCase):
    def test_annual_records_get_annual_and_seasonal_candidates(self):
        temperature = candidate_labels_for_seasonality("annual", "temperature")
        precipitation = candidate_labels_for_seasonality("annual", "precipitation")
        self.assertIn("temperature_annual_mean_c", temperature)
        self.assertIn("precipitation_annual_mm", precipitation)

    def test_summer_records_use_summer_windows(self):
        temperature = candidate_labels_for_seasonality("summer", "temperature")
        precipitation = candidate_labels_for_seasonality("summer", "precipitation")
        self.assertEqual(temperature, ["temperature_jja_c", "temperature_may_sep_c"])
        self.assertNotIn("precipitation_annual_mm", precipitation)

    def test_pages2k_picea_reuses_matching_grid_targets(self):
        manifest = {
            "records": {
                "KYRG012": {
                    "metadata": {"Northernmost_Latitude": "42.2", "Easternmost_Longitude": "79.05", "Elevation": "2827"},
                    "raw_rwl_comparison": {"metadata": {"elevation_m": 2827}, "conflicts": []},
                },
                "KYRG013": {
                    "metadata": {"Northernmost_Latitude": "42.15", "Easternmost_Longitude": "79.47", "Elevation": "2950"},
                    "raw_rwl_comparison": {"metadata": {"elevation_m": 2950}, "conflicts": []},
                },
            }
        }
        main = {
            "locations": {
                "KYRG012": {"grid_latitude": 42.25, "grid_longitude": 79.0},
                "KYRG013": {"grid_latitude": 42.25, "grid_longitude": 79.5},
            }
        }
        mapping, new_locations, audit = map_pages2k_climate_locations(manifest, main)
        self.assertEqual(mapping["KYRG012"], "KYRG012")
        self.assertEqual(mapping["KYRG013"], "KYRG013")
        self.assertEqual(new_locations, [])


    def test_pages2k_elevation_conflict_forces_native_grid_query(self):
        manifest = {
            "records": {
                "KYRG012": {
                    "metadata": {
                        "Northernmost_Latitude": "42.2",
                        "Easternmost_Longitude": "79.05",
                        "Elevation": "4000",
                    },
                    "raw_rwl_comparison": {
                        "metadata": {"elevation_m": 2827},
                        "conflicts": ["elevation metadata differs by more than 300 m"],
                    },
                }
            }
        }
        main = {
            "locations": {
                "KYRG012": {"grid_latitude": 42.25, "grid_longitude": 79.0}
            }
        }
        mapping, new_locations, audit = map_pages2k_climate_locations(manifest, main)
        self.assertNotEqual(mapping["KYRG012"], "KYRG012")
        self.assertEqual(len(new_locations), 1)
        self.assertIsNone(new_locations[0]["elevation_m"])
        self.assertFalse(audit["KYRG012"]["elevation_metadata_match"])
        self.assertIn("no elevation downscaling", audit["KYRG012"]["mapping"])

    def test_juniperus_shared_coordinates_use_one_native_grid_location(self):
        manifest = {
            "records": {
                "KYRG002": {"metadata": {"Northernmost_Latitude": "40.17", "Easternmost_Longitude": "72.58"}},
                "KYRG003": {"metadata": {"Northernmost_Latitude": "40.17", "Easternmost_Longitude": "72.58"}},
            }
        }
        mapping, new_locations, audit = map_pages2k_climate_locations(manifest, {"locations": {}})
        self.assertEqual(mapping["KYRG002"], mapping["KYRG003"])
        self.assertEqual(len(new_locations), 1)
        self.assertIsNone(new_locations[0]["elevation_m"])


if __name__ == "__main__":
    unittest.main()
