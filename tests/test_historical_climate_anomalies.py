import datetime as dt
import unittest

from uzpac.api.historical_climate_anomalies import (
    HistoricalClimateUnavailable,
    _add_anomalies,
    _annual,
    _extremes,
    _monthly,
    _parse_daily,
    _seasonal,
    historical_anomalies_csv,
    _validate_coordinate,
    _validate_year,
)


class HistoricalClimateAnomalyTests(unittest.TestCase):
    def test_http_coordinate_strings_are_validated_as_numbers(self):
        self.assertEqual(_validate_coordinate("41.2", "Latitude", 34.0, 48.0), 41.2)
        with self.assertRaises(ValueError):
            _validate_coordinate("nan", "Latitude", 34.0, 48.0)

    def test_daily_parser_rejects_non_daily_axis(self):
        dates = ["2000-01-01", "2000-01-03"]
        daily = {"time": dates}
        for variable in (
            "temperature_2m_mean", "temperature_2m_max", "temperature_2m_min",
            "precipitation_sum", "et0_fao_evapotranspiration",
        ):
            daily[variable] = [1.0, 2.0]
        with self.assertRaises(HistoricalClimateUnavailable):
            _parse_daily({"daily": daily, "daily_units": {}})

    def test_monthly_aggregation_omits_incomplete_month(self):
        rows = []
        for day in range(1, 32):
            rows.append({
                "date": f"2001-01-{day:02d}", "temperature_2m_mean": 10.0,
                "temperature_2m_max": 15.0, "temperature_2m_min": 5.0,
                "precipitation_sum": 1.0, "et0_fao_evapotranspiration": 2.0,
            })
        rows.pop()
        self.assertEqual(_monthly(rows), [])

    def test_monthly_anomaly_uses_calendar_month_baseline(self):
        months = []
        for year in range(1991, 2021):
            for month in range(1, 13):
                months.append({
                    "year": year, "month": month, "days": 30,
                    "temperature_mean_c": float(month),
                    "precipitation_sum_mm": float(month * 2),
                    "et0_sum_mm": float(month),
                })
        months.append({
            "year": 2021, "month": 1, "days": 31,
            "temperature_mean_c": 3.0, "precipitation_sum_mm": 4.0,
            "et0_sum_mm": 2.0,
        })
        _add_anomalies(months, (1991, 2020))
        self.assertEqual(months[-1]["temperature_anomaly_c"], 2.0)
        self.assertEqual(months[-1]["precipitation_anomaly_mm"], 2.0)

    def test_annual_requires_all_twelve_months(self):
        rows = []
        for month in range(1, 13):
            rows.append({
                "year": 2000, "month": month, "days": 30,
                "temperature_mean_c": 10.0, "temperature_normal_c": 8.0,
                "precipitation_sum_mm": 10.0, "precipitation_normal_mm": 8.0,
                "et0_sum_mm": 5.0, "et0_normal_mm": 4.0,
            })
        self.assertEqual(len(_annual(rows, (1991, 2020))), 1)
        self.assertEqual(len(_annual(rows[:-1], (1991, 2020))), 0)

    def test_seasonal_djf_is_labelled_by_january_february_year(self):
        months = []
        for year in (1991, 1992):
            for month in range(1, 13):
                months.append({
                    "year": year, "month": month, "days": 30,
                    "temperature_mean_c": 10.0, "temperature_normal_c": 8.0,
                    "precipitation_sum_mm": 20.0, "precipitation_normal_mm": 18.0,
                    "et0_sum_mm": 10.0, "et0_normal_mm": 9.0,
                })
        seasons = _seasonal(months)
        djf_1992 = next(x for x in seasons if x["season"] == "DJF" and x["season_year"] == 1992)
        self.assertEqual(djf_1992["temperature_anomaly_c"], 2.0)
        self.assertEqual(djf_1992["precipitation_anomaly_mm"], 6.0)

    def test_csv_export_contains_all_period_resolutions_and_extremes(self):
        csv_text = historical_anomalies_csv({
            "monthly": [{"year": 2000, "month": 1, "temperature_anomaly_c": 1.0}],
            "seasonal": [{"season_year": 2000, "season": "DJF", "precipitation_anomaly_mm": 4.0}],
            "annual": [{"year": 2000, "temperature_anomaly_c": 0.5}],
            "extremes": [{"year": 2000, "TXx_c": 39.0}],
        })
        self.assertIn("monthly,2000,1", csv_text)
        self.assertIn("seasonal,2000,,DJF", csv_text)
        self.assertIn("annual,2000", csv_text)
        self.assertIn("extremes,2000", csv_text)

    def test_csv_export_repeats_site_coordinate_and_source_provenance(self):
        csv_text = historical_anomalies_csv({
            "csv_provenance": {
                "site_id": "uzpac_site_026",
                "site_name": "Burquttepa",
                "latitude": 40.13823,
                "longitude": 65.39405,
                "coordinate_crs": "EPSG:4326",
                "coordinate_units": "decimal_degrees",
                "coordinate_source": "Wikidata",
                "coordinate_status": "registry_recorded_source_not_independently_verified",
                "era5_grid_latitude": 40.125,
                "era5_grid_longitude": 65.375,
                "climate_model": "era5",
                "baseline_start_year": 1991,
                "baseline_end_year": 2020,
            },
            "annual": [{"year": 2000, "temperature_anomaly_c": 0.5}],
        })
        lines = csv_text.splitlines()
        header = lines[0].split(",")
        metadata_row = lines[1].split(",")
        annual_row = lines[2].split(",")
        values = dict(zip(header, metadata_row))
        annual_values = dict(zip(header, annual_row))
        self.assertEqual(values["site_id"], "uzpac_site_026")
        self.assertEqual(values["site_name"], "Burquttepa")
        self.assertEqual(values["latitude"], "40.13823")
        self.assertEqual(values["longitude"], "65.39405")
        self.assertEqual(values["coordinate_crs"], "EPSG:4326")
        self.assertEqual(values["coordinate_units"], "decimal_degrees")
        self.assertEqual(values["coordinate_status"], "registry_recorded_source_not_independently_verified")
        self.assertEqual(annual_values["site_id"], "uzpac_site_026")
        self.assertEqual(annual_values["climate_model"], "era5")

    def test_csv_export_keeps_unknown_coordinate_provenance_blank(self):
        csv_text = historical_anomalies_csv({
            "csv_provenance": {
                "site_id": "",
                "latitude": 40.0,
                "longitude": 65.0,
                "coordinate_source": "user_supplied",
                "coordinate_status": "custom_coordinate_not_registry_verified",
                "coordinate_precision_m": None,
            },
            "annual": [{"year": 2000}],
        })
        lines = csv_text.splitlines()
        header = lines[0].split(",")
        values = dict(zip(header, lines[1].split(",")))
        self.assertEqual(values["site_id"], "")
        self.assertEqual(values["coordinate_precision_m"], "")
        self.assertEqual(values["coordinate_status"], "custom_coordinate_not_registry_verified")

    def test_extreme_indices_require_complete_year_and_report_dry_spell(self):
        rows = []
        start = dt.date(2001, 1, 1)
        for offset in range(365):
            day = start + dt.timedelta(days=offset)
            rows.append({
                "date": day.isoformat(), "temperature_2m_max": 30.0,
                "temperature_2m_min": -2.0,
                "precipitation_sum": 0.0 if 10 <= offset < 25 else 2.0,
            })
        result = _extremes(rows, (2001, 2001))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["CDD_days"], 15)
        self.assertEqual(result[0]["TXx_c"], 30.0)


    def test_year_validation_reports_pre_1950_as_unavailable_era5_coverage(self):
        with self.assertRaisesRegex(ValueError, "ERA5 coverage.*begins in 1950"):
            _validate_year("1949", "Start year")
        self.assertEqual(_validate_year("1950", "Start year"), 1950)

if __name__ == "__main__":
    unittest.main()
