import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from scripts import validate_ghcnd_era5_220_sites as validator


class BatchGHCNERASETests(unittest.TestCase):
    def test_measurement_flags_are_element_specific(self):
        rows = [
            ["UZM00000001", "20000101", "TMAX", "100", "A", "", "0", "0700"],
            ["UZM00000001", "20000101", "TMIN", "20", "", "", "0", "0700"],
            ["UZM00000001", "20000101", "PRCP", "10", "B", "", "0", "0700"],
            ["UZM00000001", "20000102", "PRCP", "10", "A", "", "0", "0700"],
            ["UZM00000001", "20000103", "PRCP", "0", "P", "", "0", "0700"],
            ["UZM00000001", "20000104", "PRCP", "0", "T", "", "0", "0700"],
            ["UZM00000001", "20000105", "TMAX", "120", "L", "", "0", "0700"],
            ["UZM00000001", "20000106", "TMIN", "25", "", "O", "0", "0700"],
        ]
        payload = ("\n".join(",".join(row) for row in rows) + "\n").encode()
        accepted, audit = validator.parse_station_csv(
            payload, "UZM00000001", date(2000, 1, 1), date(2000, 1, 31)
        )
        keys = {(item["date"], item["element"]) for item in accepted}
        self.assertIn(("2000-01-01", "TMAX"), keys)  # A is not a generic temperature rejection
        self.assertIn(("2000-01-01", "TMIN"), keys)
        self.assertIn(("2000-01-01", "PRCP"), keys)  # B is a valid subdaily-derived daily total
        self.assertNotIn(("2000-01-02", "PRCP"), keys)
        self.assertNotIn(("2000-01-03", "PRCP"), keys)
        self.assertNotIn(("2000-01-04", "PRCP"), keys)
        self.assertNotIn(("2000-01-05", "TMAX"), keys)
        self.assertNotIn(("2000-01-06", "TMIN"), keys)
        self.assertEqual(audit["counters"]["PRCP_measurement_A_excluded"], 1)
        self.assertEqual(audit["counters"]["PRCP_measurement_P_excluded"], 1)
        self.assertEqual(audit["counters"]["PRCP_measurement_T_excluded"], 1)
        self.assertEqual(audit["counters"]["TMAX_measurement_L_excluded"], 1)
        self.assertEqual(audit["counters"]["TMIN_quality_flag_rejected"], 1)

    def test_duplicate_date_element_records_are_all_excluded(self):
        payload = (
            "UZM00000001,20000101,TMAX,100,,,,0700\n"
            "UZM00000001,20000101,TMAX,110,,,,0700\n"
        ).encode()
        accepted, audit = validator.parse_station_csv(
            payload, "UZM00000001", date(2000, 1, 1), date(2000, 1, 2)
        )
        self.assertEqual(accepted, [])
        self.assertEqual(audit["counters"]["duplicate_date_element_keys_excluded"], 1)

    def test_assignment_uses_nearest_station_with_period_overlap(self):
        sites = [{
            "site_id": "uzpac_site_001", "name": "Test", "lat": 40.0, "lon": 70.0,
            "classification_status": "needs_review",
        }]
        stations = {
            "UZM00000001": {
                "station_id": "UZM00000001", "latitude": 40.01, "longitude": 70.01,
                "elements": {"TMAX": {"first_year": 1930, "last_year": 1940}},
            },
            "UZM00000002": {
                "station_id": "UZM00000002", "latitude": 40.2, "longitude": 70.2,
                "elements": {"TMAX": {"first_year": 1950, "last_year": 2025}},
            },
        }
        rows = validator.select_assignments(
            sites, stations, date(1950, 1, 1), date(2025, 12, 31)
        )
        tmax = next(row for row in rows if row["element"] == "TMAX")
        self.assertEqual(tmax["station_id"], "UZM00000002")
        self.assertEqual(tmax["inventory_overlap_years"], 76)
        self.assertEqual(tmax["assignment_status"], "INVENTORY_CANDIDATE")

    def test_metrics_and_zero_variance_correlation(self):
        metrics = validator.calculate_metrics([(12.0, 8.0), (8.0, 12.0)])
        self.assertEqual(metrics["bias"], 0.0)
        self.assertEqual(metrics["mae"], 4.0)
        self.assertEqual(metrics["rmse"], 4.0)
        self.assertEqual(metrics["pearson_r"], -1.0)
        constant = validator.calculate_metrics([(1.0, 4.0), (1.0, 5.0)])
        self.assertIsNone(constant["pearson_r"])

    def test_era5_multi_location_payload_is_parsed_in_request_order(self):
        sites = [
            {"site_id": "site_a", "lat": 40.0, "lon": 70.0},
            {"site_id": "site_b", "lat": 41.0, "lon": 71.0},
        ]
        payload = [
            {
                "latitude": 40.0, "longitude": 70.0, "elevation": 400,
                "timezone": "GMT", "utc_offset_seconds": 0,
                "daily": {
                    "time": ["2000-01-01"],
                    "temperature_2m_max": [10],
                    "temperature_2m_min": [0],
                    "precipitation_sum": [1],
                },
            },
            {
                "latitude": 41.0, "longitude": 71.0, "elevation": 500,
                "timezone": "GMT", "utc_offset_seconds": 0,
                "daily": {
                    "time": ["2000-01-01"],
                    "temperature_2m_max": [11],
                    "temperature_2m_min": [1],
                    "precipitation_sum": [2],
                },
            },
        ]
        with tempfile.TemporaryDirectory() as temp:
            def fake_download(url, destination, retries=4):
                destination.parent.mkdir(parents=True, exist_ok=True)
                content = json.dumps(payload).encode()
                destination.write_bytes(content)
                return content

            with patch.object(validator, "download_bytes", side_effect=fake_download):
                with patch.object(validator.time, "sleep"):
                    data, meta, raw = validator.fetch_era5_batch(
                        sites, date(2000, 1, 1), date(2000, 1, 1),
                        Path(temp), 1
                    )
        self.assertEqual(data["site_a"]["2000-01-01"]["TMAX"], 10.0)
        self.assertEqual(data["site_b"]["2000-01-01"]["PRCP"], 2.0)
        self.assertEqual(meta["site_b"]["era5_dem_elevation_m"], 500.0)
        self.assertEqual(len(raw), 1)

    def test_date_chunks_cover_full_range_without_overlap(self):
        chunks = list(validator.date_chunks(date(1950, 1, 1), date(2025, 12, 31)))
        self.assertEqual(chunks[0], (date(1950, 1, 1), date(1974, 12, 31)))
        self.assertEqual(chunks[-1], (date(2025, 1, 1), date(2025, 12, 31)))
        self.assertEqual(sum((right - left).days + 1 for left, right in chunks), 27759)


if __name__ == "__main__":
    unittest.main()
