import unittest

from scripts.run_phase4_independent_backtest import (
    benjamini_hochberg,
    pages2k_models_from_summary,
    run_pages2k_lopo,
    run_pages2k_loso,
    run_raw_rwl_loso,
    score,
)


class Phase4RunnerTests(unittest.TestCase):
    def test_phase5_holdout_score_distinguishes_re_from_ce(self):
        metrics = score([1.0, 2.0, 4.0], [1.0, 3.0, 3.0], 0.0)
        self.assertAlmostEqual(metrics["re"], 19 / 21)
        self.assertAlmostEqual(metrics["ce"], 4 / 7)
        self.assertAlmostEqual(metrics["skill_score_vs_training_climatology"], 19 / 21)

    def test_pages2k_models_are_loaded_from_phase3_summary_rows(self):
        rows = [
            {
                "site_id": "KYRG002",
                "climate_variable": "temperature",
                "selected_target": "temperature_may_sep_c",
                "status": "WEAK_HOLDOUT_SIGNAL_NOT_ROBUST",
            },
            {
                "site_id": "KYRG002",
                "climate_variable": "precipitation",
                "selected_target": "precipitation_jja_mm",
                "status": "NO_HOLDOUT_SKILL",
            },
        ]
        models = pages2k_models_from_summary(rows)
        self.assertEqual(len(models), 2)
        self.assertEqual(models[0]["site_id"], "KYRG002")
        self.assertEqual(models[0]["selected_target"], "temperature_may_sep_c")
        self.assertEqual(models[1]["climate_variable"], "precipitation")

    def test_raw_rwl_leave_one_site_out_uses_other_sites_for_training(self):
        proxy_rows = []
        target_rows = []
        for site_index, site in enumerate(("A", "B", "C", "D")):
            for year in range(1959, 2006):
                proxy_value = (year - 1959) / 10 + site_index * 0.1
                proxy_rows.append({
                    "site_id": site,
                    "year_CE": str(year),
                    "rwi_z_train_scaled": str(proxy_value),
                })
                target_rows.append({
                    "site_id": site,
                    "year_CE": str(year),
                    "era5_temperature_jja_c": str(2 * proxy_value + 4),
                })
        results = run_raw_rwl_loso(
            proxy_rows, target_rows, ["era5_temperature_jja_c"]
        )
        self.assertEqual(len(results), 4)
        for result in results:
            self.assertEqual(result["status"], "ASSESSED")
            self.assertNotIn(result["held_out_site"], result["training_sites"])
            self.assertEqual(result["n_test_years"], 25)
            self.assertAlmostEqual(result["holdout_metrics"]["rmse"], 0.0, places=8)

    def test_pages2k_leave_one_site_out_uses_other_sites_only(self):
        rows = []
        models = []
        for proxy_id, offset in (("S1", 0.0), ("S2", 0.0), ("S3", 0.0)):
            models.append({
                "site_id": proxy_id,
                "climate_variable": "temperature",
                "selected_target": "temperature_jja_c",
            })
            for year in range(1959, 2006):
                proxy = (year - 1959) / 10 + offset
                rows.append({
                    "proxy_id": proxy_id,
                    "year_CE": str(year),
                    "proxy_value": str(proxy),
                    "era5_temperature_jja_c": str(2 * proxy + 5),
                })
        results = run_pages2k_loso(rows, models)
        self.assertEqual(len(results), 3)
        for result in results:
            self.assertEqual(result["status"], "ASSESSED")
            self.assertNotIn(result["held_out_site"], result["training_sites"])
            self.assertAlmostEqual(result["holdout_metrics"]["rmse"], 0.0, places=8)

    def test_pages2k_leave_one_proxy_out_requires_exact_shared_grid(self):
        rows = []
        models = []
        for proxy_id, offset in (("P1", 0.0), ("P2", 0.0)):
            models.append({
                "site_id": proxy_id,
                "climate_variable": "temperature",
                "selected_target": "temperature_jja_c",
            })
            for year in range(1959, 2006):
                proxy = (year - 1959) / 10 + offset
                rows.append({
                    "proxy_id": proxy_id,
                    "year_CE": str(year),
                    "proxy_value": str(proxy),
                    "climate_grid_latitude": "42.25",
                    "climate_grid_longitude": "79.00",
                    "era5_temperature_jja_c": str(3 * proxy + 2),
                })
        result = run_pages2k_lopo(rows, models)
        self.assertEqual(result["status"], "ASSESSED")
        self.assertEqual(len(result["results"]), 2)
        for item in result["results"]:
            self.assertNotIn(item["held_out_proxy"], item["training_proxies"])
            self.assertEqual(item["status"], "ASSESSED")
            self.assertAlmostEqual(item["holdout_metrics"]["rmse"], 0.0, places=8)

    def test_pages2k_lopo_does_not_invent_co_located_replicates(self):
        rows = [{
            "proxy_id": "P1",
            "year_CE": "1980",
            "proxy_value": "1.0",
            "climate_grid_latitude": "42.25",
            "climate_grid_longitude": "79.00",
        }]
        result = run_pages2k_lopo(rows, [])
        self.assertEqual(result["status"], "NOT_ESTIMABLE")
        self.assertEqual(result["eligible_grid_groups"], 0)

    def test_benjamini_hochberg_adjusts_all_tested_models(self):
        items = [
            {"autocorrelation_aware_significance": {"p_value": 0.01}},
            {"autocorrelation_aware_significance": {"p_value": 0.04}},
            {"autocorrelation_aware_significance": {"p_value": 0.03}},
            {"autocorrelation_aware_significance": {"p_value": None}},
        ]
        benjamini_hochberg(items)
        adjusted = [item["autocorrelation_aware_significance"].get("p_value_fdr_bh") for item in items]
        self.assertAlmostEqual(adjusted[0], 0.03)
        self.assertAlmostEqual(adjusted[1], 0.04)
        self.assertAlmostEqual(adjusted[2], 0.04)
        self.assertIsNone(adjusted[3])


if __name__ == "__main__":
    unittest.main()
