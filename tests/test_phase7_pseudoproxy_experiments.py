import math
import tempfile
import unittest
from pathlib import Path

from scripts.phase7_pseudoproxy_experiments import (
    PROVENANCE,
    compare_independent_reference,
    generate_pseudoproxies,
    generate_truth_field,
    metrics,
    run_experiment,
    run_suite,
    write_outputs,
)


class Phase7PseudoproxyTests(unittest.TestCase):
    def test_snr_infinity_has_no_added_noise(self):
        truth = generate_truth_field(50, 5)
        proxies = generate_pseudoproxies(truth, [0, 2, 4], math.inf, 1.0, 11)
        for proxy in proxies:
            self.assertEqual(proxy["noise_sd_target"], 0.0)
            for year, value in enumerate(proxy["values"]):
                self.assertAlmostEqual(value, truth[year][proxy["grid_cell"]])
            self.assertEqual(proxy["provenance"], PROVENANCE)

    def test_noise_standard_deviation_obeys_snr_definition(self):
        truth = generate_truth_field(80, 5)
        proxy = generate_pseudoproxies(truth, [2], 2.0, 1.0, 13)[0]
        self.assertAlmostEqual(proxy["noise_sd_target"], proxy["signal_sd"] / 2.0)
        self.assertGreater(proxy["noise_sd_realized"], 0.0)
        self.assertTrue(math.isfinite(proxy["snr_realized"]))

    def test_temporal_sampling_is_explicit_and_seeded(self):
        truth = generate_truth_field(100, 5)
        first = generate_pseudoproxies(truth, [0, 2, 4], 1.0, 0.5, 23)
        second = generate_pseudoproxies(truth, [0, 2, 4], 1.0, 0.5, 23)
        self.assertEqual(first, second)
        self.assertTrue(any(value is None for value in first[0]["values"]))
        self.assertTrue(any(value is not None for value in first[0]["values"]))

    def test_reconstruction_is_better_than_climatology_for_clean_signal(self):
        result = run_experiment(math.inf, 1.0, seed=3, n_years=100,
                                n_cells=9, bootstrap_replicates=30)
        metrics_result = result["overall_verification_metrics"]
        self.assertEqual(result["provenance"], PROVENANCE)
        self.assertEqual(result["scientific_status"],
                         "METHOD_DEMONSTRATION_NOT_REAL_PALEOCLIMATE_VALIDATION")
        self.assertGreater(metrics_result["skill_vs_climatology_rmse"], 0.0)

    def test_metrics_distinguish_re_and_ce(self):
        result = metrics([1.0, 2.0, 4.0], [1.0, 3.0, 3.0], 0.0)
        self.assertAlmostEqual(result["re_vs_training_climatology"], 19 / 21)
        self.assertAlmostEqual(result["ce_vs_validation_mean"], 4 / 7)

    def test_independent_comparison_accepts_exact_metadata_match(self):
        meta = {"variable": "temperature", "unit": "degC", "season": "JJA",
                "start_year": 1000, "end_year": 1100, "geography": "Central Asia"}
        result = compare_independent_reference([1.0, 2.0, 3.0],
                                                [1.1, 1.9, 3.2], meta, dict(meta))
        self.assertEqual(result["status"], "COMPARABLE_EXPLORATORY_ONLY")
        self.assertIn("rmse", result["metrics"])
        self.assertNotIn("re_vs_training_climatology", result["metrics"])

    def test_independent_comparison_fails_closed_on_metadata_mismatch(self):
        meta = {"variable": "temperature", "unit": "degC", "season": "JJA",
                "start_year": 1000, "end_year": 1100, "geography": "Central Asia"}
        other = dict(meta, season="annual")
        result = compare_independent_reference([1, 2, 3], [1, 2, 3], meta, other)
        self.assertEqual(result["status"], "NOT_COMPARABLE_METADATA_MISMATCH")
        self.assertIn("season", result["mismatches"])

    def test_suite_covers_noise_temporal_and_spatial_designs(self):
        scenarios = run_suite(seed=9, bootstrap_replicates=20)
        self.assertEqual(len(scenarios), 54)
        self.assertEqual({row["network_design"] for row in scenarios},
                         {"3_site_wide", "5_site_wide", "5_site_clustered"})
        self.assertEqual({row["sampling_fraction_target"] for row in scenarios},
                         {1.0, 0.65, 0.35})
        self.assertEqual({row["snr"] for row in scenarios},
                         {"inf", 10.0, 2.0, 1.0, 0.5, 0.25})

    def test_outputs_are_machine_readable(self):
        result = run_experiment(1.0, 0.7, seed=5, n_years=60,
                                n_cells=5, site_cells=[0, 2, 4],
                                bootstrap_replicates=30)
        with tempfile.TemporaryDirectory() as directory:
            write_outputs(result, Path(directory))
            self.assertTrue((Path(directory) / "phase7_ppe_experiment.json").is_file())
            self.assertTrue((Path(directory) / "phase7_ppe_cell_metrics.csv").is_file())


if __name__ == "__main__":
    unittest.main()
