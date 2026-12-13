import unittest
from datetime import date
from unittest.mock import patch

from scripts import fetch_era5_daily_sites


class ERA5AcquisitionTests(unittest.TestCase):
    def test_25_year_chunks_cover_requested_interval_without_overlap(self):
        chunks = list(fetch_era5_daily_sites._chunks(date(1950, 3, 1), date(2000, 2, 1)))
        self.assertEqual(chunks[0], (date(1950, 3, 1), date(1974, 12, 31)))
        self.assertEqual(chunks[1], (date(1975, 1, 1), date(1999, 12, 31)))
        self.assertEqual(chunks[2], (date(2000, 1, 1), date(2000, 2, 1)))

    def test_fetch_site_calculates_local_eto_from_daily_fao56_inputs(self):
        payload = {
            "elevation": 510,
            "latitude": 40.125,
            "longitude": 70.125,
            "daily": {
                "time": ["2020-07-15"],
                "temperature_2m_max": [35.0],
                "temperature_2m_min": [20.0],
                "precipitation_sum": [0.0],
                "shortwave_radiation_sum": [24.0],
                "relative_humidity_2m_mean": [45.0],
                "wind_speed_10m_mean": [2.5],
            },
        }
        site = {
            "site_id": "TEST",
            "name": "Test site",
            "latitude": 40.0,
            "longitude": 70.0,
            "published_elevation_m": None,
        }
        with patch.object(fetch_era5_daily_sites, "_fetch_json", return_value=payload), patch.object(
            fetch_era5_daily_sites.time, "sleep"
        ):
            rows, elevation, grid_latitude, grid_longitude = fetch_era5_daily_sites.fetch_site(
                site, date(2020, 7, 15), date(2020, 7, 15)
            )
        self.assertEqual(elevation, 510.0)
        self.assertEqual(grid_latitude, 40.125)
        self.assertEqual(grid_longitude, 70.125)
        self.assertEqual(len(rows), 1)
        self.assertIsNotNone(rows[0]["local_fao56_eto_mm_day"])
        self.assertEqual(rows[0]["relative_humidity_2m_mean_pct"], 45.0)
        self.assertEqual(rows[0]["wind_speed_10m_mean_ms"], 2.5)

    def test_fetch_site_rejects_missing_dem_elevation(self):
        payload = {
            "latitude": 40.125,
            "longitude": 70.125,
            "daily": {
                "time": ["2020-07-15"],
                "temperature_2m_max": [35.0],
                "temperature_2m_min": [20.0],
                "precipitation_sum": [0.0],
                "shortwave_radiation_sum": [24.0],
                "relative_humidity_2m_mean": [45.0],
                "wind_speed_10m_mean": [2.5],
            },
        }
        site = {
            "site_id": "TEST",
            "name": "Test site",
            "latitude": 40.0,
            "longitude": 70.0,
            "published_elevation_m": None,
        }
        with patch.object(fetch_era5_daily_sites, "_fetch_json", return_value=payload):
            with self.assertRaisesRegex(RuntimeError, "omitted DEM elevation"):
                fetch_era5_daily_sites.fetch_site(
                    site, date(2020, 7, 15), date(2020, 7, 15)
                )


if __name__ == "__main__":
    unittest.main()
