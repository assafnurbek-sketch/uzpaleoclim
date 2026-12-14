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


if __name__ == "__main__":
    unittest.main()
