import json
import math
import tempfile
import unittest
from pathlib import Path

from scripts.run_ml_benchmark import load_benchmark_inputs

from uzpac.science.ml_benchmark import benchmark_exploratory_models


def metadata(**overrides):
    result = {
        "source_id": "SYNTHETIC-TEST-ONLY",
        "unit": "degC",
        "spatial_support": "synthetic grid cell",
        "temporal_support": "annual",
        "provenance_status": "VERIFIED",
        "calibration_status": "ELIGIBLE_FOR_EXPLORATORY_MODELING",
    }
    result.update(overrides)
    return result


class MLBenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.years = list(range(1950, 2015))
        self.target = [12.0 + 0.025 * (year - 1950) + ((year % 7) - 3) * 0.12 for year in self.years]
        self.features = [
            {
                "id": "synthetic_proxy_a",
                **metadata(unit="dimensionless"),
                "values": [((year % 9) - 4) * 0.2 for year in self.years],
            },
            {
                "id": "synthetic_proxy_b",
                **metadata(unit="dimensionless", source_id="SYNTHETIC-TEST-ONLY-B"),
                "values": [0.03 * (year - 1950) + ((year % 5) - 2) * 0.1 for year in self.years],
            },
        ]

    def run_benchmark(self, **overrides):
        args = {
            "years": self.years,
            "target_values": self.target,
            "target_metadata": metadata(),
            "features": self.features,
        }
        args.update(overrides)
        return benchmark_exploratory_models(**args)

    def test_runs_three_models_on_identical_chronological_folds(self):
        result = self.run_benchmark()
        self.assertEqual(result["status"], "EXPLORATORY_BENCHMARK_COMPLETE")
        self.assertEqual(set(result["models"]), {"random_forest", "gradient_boosting", "gaussian_process"})
        fold_periods = {
            name: [(fold["train_period"], fold["test_period"]) for fold in model["folds"]]
            for name, model in result["models"].items()
        }
        self.assertEqual(fold_periods["random_forest"], fold_periods["gradient_boosting"])
        self.assertEqual(fold_periods["random_forest"], fold_periods["gaussian_process"])
        self.assertGreaterEqual(result["fold_count"], 3)
        self.assertFalse(result["scientific_approval"])
        self.assertFalse(result["production_execution_allowed"])
        self.assertTrue(result["benchmark_executed"])
        self.assertIn("models were fitted", result["readiness"]["note"])
        self.assertIn("scientific approval", result["readiness"]["note"])

    def test_gaussian_process_reports_explicit_uncalibrated_intervals(self):
        result = self.run_benchmark()
        interval = result["models"]["gaussian_process"]["folds"][0]["predictive_interval"]
        self.assertEqual(interval["kind"], "uncalibrated_model_based_95pct")
        self.assertGreaterEqual(interval["coverage"], 0.0)
        self.assertLessEqual(interval["coverage"], 1.0)
        self.assertGreaterEqual(interval["mean_width"], 0.0)

    def test_equal_weight_ensemble_uses_same_folds_and_is_reported_separately(self):
        result = self.run_benchmark()
        self.assertEqual(len(result["ensemble"]["folds"]), result["fold_count"])
        self.assertIsNotNone(result["ensemble"]["pooled_out_of_fold_metrics"])
        self.assertIn("fixed equal-weight", result["ensemble"]["composition"])

    def test_unverified_inputs_block_before_any_model_fit(self):
        features = [dict(self.features[0], provenance_status="UNKNOWN")]
        result = self.run_benchmark(features=features)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertFalse(result["benchmark_executed"])
        self.assertEqual(result["models"], {})
        self.assertIn("no model was fitted", result["readiness"]["note"])

    def test_missing_values_are_not_imputed(self):
        values = list(self.features[0]["values"])
        values[10] = float("nan")
        result = self.run_benchmark(features=[dict(self.features[0], values=values)])
        self.assertEqual(result["status"], "BLOCKED")
        self.assertFalse(result["benchmark_executed"])


    def test_overlapping_test_blocks_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "step_years must be >= block_years"):
            self.run_benchmark(step_years=2, block_years=5)

    def test_cli_loader_preserves_missing_cells_as_nonfinite_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_path = root / "annual.csv"
            csv_path.write_text("year,target,proxy\n1950,10.0,1.0\n1951,11.0,\n", encoding="utf-8")
            metadata_path = root / "metadata.json"
            metadata_path.write_text(json.dumps({
                "target": {"column": "target", "metadata": metadata()},
                "features": [{"id": "proxy", "column": "proxy", "metadata": metadata(unit="index")}],
            }), encoding="utf-8")
            loaded = load_benchmark_inputs(csv_path, metadata_path)
        self.assertTrue(math.isnan(loaded["features"][0]["values"][1]))


if __name__ == "__main__":
    unittest.main()
