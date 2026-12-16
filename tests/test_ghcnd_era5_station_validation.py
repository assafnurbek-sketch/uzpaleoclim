import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from scripts import validate_ghcnd_era5_stations as validator


class GHCNERASEValidationTests(unittest.TestCase):
    def test_obs_time_is_local_hhmm_and_validated(self):
        self.assertEqual(validator.parse_obs_time("0730"), ("0730", True))
        self.assertEqual(validator.parse_obs_time(""), (None, True))
        self.assertEqual(validator.parse_obs_time("2460"), ("2460", False))
        self.assertEqual(validator.parse_obs_time("7:30"), ("7:30", False))

    def test_station_parser_applies_quality_and_measurement_flags(self):
        rows = [
            ["UZM00038611", "20000101", "TMAX", "100", "", "", "0", "0700"],
            ["UZM00038611", "20000101", "TMIN", "20", "", "", "0", "0700"],
            ["UZM00038611", "20000101", "PRCP", "10", "", "", "0", "0700"],
            ["UZM00038611", "20000102", "PRCP", "0", "T", "", "0", "0700"],
            ["UZM00038611", "20000103", "PRCP", "40", "A", "", "0", "0700"],
            ["UZM00038611", "20000104", "PRCP", "0", "P", "", "0", "0700"],
            ["UZM00038611", "20000105", "TMAX", "120", "L", "", "0", "0700"],
            ["UZM00038611", "20000106", "TMIN", "25", "", "O", "0", "0700"],
            ["UZM00038611", "20000107", "TMAX", "-9999", "", "", "0", "0700"],
        ]
        payload = ("\n".join(",".join(row) for row in rows) + "\n").encode()
        values, audit = validator.parse_station_csv(
            payload, "UZM00038611", date(2000, 1, 1), date(2000, 1, 31)
        )
        self.assertEqual(values[("2000-01-01", "TMAX")]["value"], 10.0)
        self.assertEqual(values[("2000-01-01", "TMIN")]["value"], 2.0)
        self.assertEqual(values[("2000-01-01", "PRCP")]["value"], 1.0)
        self.assertNotIn(("2000-01-02", "PRCP"), values)
        self.assertNotIn(("2000-01-03", "PRCP"), values)
        self.assertNotIn(("2000-01-04", "PRCP"), values)
        self.assertNotIn(("2000-01-05", "TMAX"), values)
        self.assertNotIn(("2000-01-06", "TMIN"), values)
        self.assertNotIn(("2000-01-07", "TMAX"), values)
        self.assertEqual(audit["counters"]["PRCP_trace_days"], 1)
        self.assertEqual(audit["counters"]["PRCP_measurement_A_excluded"], 1)
        self.assertEqual(audit["counters"]["PRCP_measurement_P_excluded"], 1)
        self.assertEqual(audit["counters"]["TMAX_measurement_L_lagged_excluded"], 1)
        self.assertEqual(audit["counters"]["TMIN_quality_flag_rejected"], 1)

    def test_duplicate_date_element_keys_are_all_excluded(self):
        payload = (
            "UZM00038611,20000101,TMAX,100,,,,0700\n"
            "UZM00038611,20000101,TMAX,110,,,,0700\n"
        ).encode()
        values, audit = validator.parse_station_csv(
            payload, "UZM00038611", date(2000, 1, 1), date(2000, 1, 2)
        )
        self.assertEqual(values, {})
        self.assertEqual(audit["counters"]["duplicate_date_element_keys_excluded"], 1)

    def test_metrics_use_era5_minus_station_sign(self):
        metrics = validator.calculate_metrics([(12.0, 10.0), (8.0, 10.0)])
        self.assertEqual(metrics["n"], 2)
        self.assertEqual(metrics["bias"], 0.0)
        self.assertEqual(metrics["mae"], 2.0)
        self.assertEqual(metrics["rmse"], 2.0)
        self.assertEqual(metrics["pearson_r"], -1.0)

    def test_metrics_return_null_correlation_for_constant_series(self):
        metrics = validator.calculate_metrics([(1.0, 4.0), (1.0, 5.0)])
        self.assertIsNone(metrics["pearson_r"])

    def test_era5_reader_requires_both_target_sites_and_no_duplicates(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "era5.csv"
            path.write_text(
                "date,site_id,requested_latitude,requested_longitude,site_elevation_m_api_dem,"
                "tmax_c,tmin_c,precipitation_mm_day\n"
                "2000-01-01,AXSIKENT,40.88,71.45,379,10,2,0\n"
                "2000-01-01,QANQA,40.87,69.0,291,11,3,1\n",
                encoding="utf-8",
            )
            data, audit = validator.read_era5(path, date(2000, 1, 1), date(2000, 1, 1))
            self.assertEqual(data["AXSIKENT"]["2000-01-01"]["TMAX"], 10.0)
            self.assertEqual(data["QANQA"]["2000-01-01"]["PRCP"], 1.0)
            self.assertEqual(audit["site_row_counts"]["AXSIKENT"], 1)

    def test_et0_is_not_a_station_validation_metric(self):
        self.assertNotIn("ET0", validator.ELEMENTS)
        self.assertEqual(validator.ELEMENTS, ("TMAX", "TMIN", "PRCP"))


if __name__ == "__main__":
    unittest.main()
