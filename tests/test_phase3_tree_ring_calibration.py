import math
import tempfile
import unittest
from pathlib import Path

from scripts.run_phase3_tree_ring_calibration import (
    build_chronology,
    fit_and_validate,
    monthly_climate_from_daily,
    parse_ghcn_dly,
    parse_rwl,
    score_predictions,
    seasonal_targets,
    standardize_core,
)


class Phase3CalibrationPipelineTests(unittest.TestCase):
    def test_log_linear_detrending_uses_calibration_years_only(self):
        values = {
            year: 10.0 * math.exp(-0.01 * year) * (1 + 0.05 * math.sin(year))
            for year in range(1959, 2006)
        }
        index = standardize_core(values, 1959, 1980)
        self.assertEqual(len(index), 47)
        self.assertAlmostEqual(
            sum(index[year] for year in range(1959, 1981)) / 22, 1.0, places=10
        )

    def test_validation_values_cannot_change_training_detrending(self):
        original = {
            year: 10.0 * math.exp(-0.01 * year) * (1 + 0.05 * math.sin(year))
            for year in range(1959, 2006)
        }
        altered = dict(original)
        for year in range(1981, 2006):
            altered[year] *= 100.0
        first = standardize_core(original, 1959, 1980)
        second = standardize_core(altered, 1959, 1980)
        for year in range(1959, 1981):
            self.assertAlmostEqual(first[year], second[year], places=12)
        self.assertNotAlmostEqual(first[1981], second[1981], places=6)

    def test_short_core_is_rejected(self):
        self.assertEqual(standardize_core({year: 1.0 for year in range(10)}), {})

    def test_parse_rwl_reads_noaa_tabular_data_and_metadata(self):
        content = """# Site_Name: Test Site
# Northernmost_Latitude: 42.0
# Species_Name: Picea schrenkiana
age_CE\tcore_a_raw\tcore_b_raw
1950\t0.40\tNA
1951\t0.45\t0.52
1952\t0.42\t0.55
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.txt"
            path.write_text(content, encoding="utf-8")
            series, metadata = parse_rwl(path)
        self.assertEqual(series["core_a_raw"][1950], 0.40)
        self.assertNotIn(1950, series["core_b_raw"])
        self.assertEqual(metadata["Site_Name"], "Test Site")
        self.assertEqual(metadata["Species_Name"], "Picea schrenkiana")

    def test_ghcn_dly_parser_handles_daily_fixed_width_values_and_quality_flags(self):
        def record(year, month, element, values):
            fields = []
            for day in range(1, 32):
                value = values.get(day, -9999)
                qflag = " " if day != 2 else "Q"
                fields.append(f"{value:5d} {qflag} ")
            return f"KG000036982{year:04d}{month:02d}{element}" + "".join(fields)

        text = "\n".join([
            record(1980, 6, "TMAX", {1: 200, 2: 250}),
            record(1980, 6, "TMIN", {1: 100, 2: 150}),
            record(1980, 6, "TAVG", {1: 150, 2: 175}),
            record(1980, 6, "PRCP", {1: 30, 2: 40}),
        ])
        parsed = parse_ghcn_dly(text)
        self.assertEqual(parsed[(1980, 6, 1)]["TMAX"], 20.0)
        self.assertEqual(parsed[(1980, 6, 1)]["TAVG"], 15.0)
        self.assertNotIn((1980, 6, 2), parsed)
        self.assertEqual(parsed[(1980, 6, 1)]["PRCP"], 3.0)

    def test_monthly_station_temperature_prefers_tavg(self):
        daily = {
            (1980, 6, day): {"TAVG": 12.5, "TMAX": 20.0, "TMIN": 5.0, "PRCP": 0.0}
            for day in range(1, 31)
        }
        monthly = monthly_climate_from_daily(daily)
        self.assertAlmostEqual(monthly["1980-06"]["temperature_mean_c"], 12.5)

    def test_seasonal_aggregation_uses_previous_july_for_july_june_window(self):
        daily = {}
        for year in (2000, 2001):
            for month in range(1, 13):
                for day in range(1, 29):
                    daily[f"{year:04d}-{month:02d}-{day:02d}"] = {
                        "temperature_2m_mean": float(month),
                        "precipitation_sum": 1.0,
                    }
        targets = seasonal_targets(daily, 2001, 2001)
        self.assertAlmostEqual(targets[2001]["temperature_jja_c"], 7.0)
        self.assertEqual(targets[2001]["precipitation_prev_jul_current_jun_mm"], 336.0)

    def test_seasonal_targets_include_annual_temperature_and_precipitation(self):
        daily = {}
        for month in range(1, 13):
            for day in range(1, 29):
                daily[f"2001-{month:02d}-{day:02d}"] = {
                    "temperature_2m_mean": 10.0,
                    "precipitation_sum": 1.0,
                }
        targets = seasonal_targets(daily, 2001, 2001)
        self.assertAlmostEqual(targets[2001]["temperature_annual_mean_c"], 10.0)
        self.assertAlmostEqual(targets[2001]["precipitation_annual_mm"], 336.0)

    def test_fit_and_validate_keeps_holdout_out_of_training(self):
        proxy = {year: float(year - 1950) for year in range(1959, 1997)}
        targets = {
            year: {"temperature_jja_c": 5.0 + 0.4 * proxy[year]}
            for year in proxy
        }
        result = fit_and_validate(
            "TEST", proxy, targets, ["temperature_jja_c"], "fixture", 1996
        )
        self.assertEqual(result["calibration_period"], [1959, 1980])
        self.assertEqual(result["validation_period"], [1981, 1996])
        self.assertAlmostEqual(result["coefficients"]["slope"], 0.4)
        self.assertGreater(result["validation_metrics"]["skill_vs_climatology"], 0.9)
        self.assertEqual(result["status"], "PROVISIONAL_HOLDOUT_SKILL")

    def test_prediction_metrics_include_re_ce_and_baseline_skill(self):
        observed = [1.0, 2.0, 3.0, 4.0]
        predicted = [1.1, 1.9, 3.1, 3.9]
        metrics = score_predictions(observed, predicted, train_mean=2.5)
        self.assertGreater(metrics["ce"], 0.9)
        self.assertGreater(metrics["re"], 0.9)
        self.assertGreater(metrics["skill_vs_climatology"], 0.0)

    def test_proxy_chronology_requires_sufficient_training_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = [
                "# Site_Name: test",
                "age_CE\tcore_a_raw\tcore_b_raw\tcore_c_raw\tcore_d_raw\tcore_e_raw",
            ]
            for year in range(1900, 2006):
                base = 1.0 + (year - 1900) * 0.001
                data.append(
                    f"{year}\t{base:.4f}\t{base * 1.01:.4f}\t{base * 0.99:.4f}"
                    f"\t{base * 1.02:.4f}\t{base * 0.98:.4f}"
                )
            (root / "rwl.txt").write_text("\n".join(data), encoding="utf-8")
            site = {
                "id": "TEST", "path": "rwl.txt",
            }
            chronology = build_chronology(site, root)
            self.assertGreaterEqual(chronology["series_count"], 1)
            self.assertGreaterEqual(chronology["mean_sample_depth_calibration"], 1)


if __name__ == "__main__":
    unittest.main()
