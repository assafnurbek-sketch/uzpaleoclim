import unittest

from uzpac.science.validation_baselines import (
    asof_proxy_value,
    evaluate_chronological_baselines,
    regression_metrics,
    trailing_proxy_mean,
)


class ValidationBaselineTests(unittest.TestCase):
    def test_regression_metrics(self):
        metrics = regression_metrics([1, 2, 3], [1, 3, 2])
        self.assertAlmostEqual(metrics["mae"], 2 / 3)
        self.assertAlmostEqual(metrics["rmse"], (2 / 3) ** 0.5)
        self.assertAlmostEqual(metrics["bias"], 0.0)
        self.assertAlmostEqual(metrics["r2"], 0.0)
        self.assertEqual(metrics["n"], 3)

    def test_constant_validation_target_has_undefined_r2(self):
        metrics = regression_metrics([2, 2], [2, 3])
        self.assertIsNone(metrics["r2"])

    def test_rejects_empty_mismatched_and_nonfinite_data(self):
        with self.assertRaisesRegex(ValueError, "must not be empty"):
            regression_metrics([], [])
        with self.assertRaisesRegex(ValueError, "equal lengths"):
            regression_metrics([1, 2], [1])
        with self.assertRaisesRegex(ValueError, "finite"):
            regression_metrics([1, float("nan")], [1, 2])

    def test_climatology_and_rolling_one_step_persistence(self):
        result = evaluate_chronological_baselines(
            train_values=[10, 12, 14],
            validation_values=[13, 15, 14],
            train_years=[2000, 2001, 2002],
            validation_years=[2003, 2004, 2005],
        )
        self.assertEqual(result["validation_n"], 3)
        self.assertEqual(result["climatology"]["prediction"], 12)
        self.assertAlmostEqual(result["climatology"]["metrics"]["mae"], 2)
        self.assertEqual(
            result["persistence_1step"]["protocol"],
            "rolling_one_step_previous_observation",
        )
        self.assertAlmostEqual(
            result["persistence_1step"]["metrics"]["mae"],
            4 / 3,
        )

    def test_persistence_is_not_reported_for_gapped_years(self):
        result = evaluate_chronological_baselines(
            train_values=[10, 12, 14],
            validation_values=[13, 15],
            train_years=[2000, 2001, 2002],
            validation_years=[2004, 2005],
        )
        self.assertIsNone(result["persistence_1step"])
        self.assertIn("consecutive annual", result["persistence_unavailable_reason"])


    def test_trailing_proxy_mean_excludes_future_observations(self):
        values = {1999: 2.0, 2000: 4.0, 2001: 1000.0}
        self.assertEqual(trailing_proxy_mean(values, 2000, radius=1), 3.0)

    def test_trailing_proxy_mean_rejects_missing_or_invalid_window(self):
        with self.assertRaisesRegex(ValueError, "No tree-ring observations"):
            trailing_proxy_mean({2001: 5.0}, 2000, radius=1)
        with self.assertRaisesRegex(ValueError, "finite"):
            trailing_proxy_mean({1999: float("inf")}, 2000, radius=1)


    def test_asof_proxy_value_never_uses_future_endpoint(self):
        values = {1990: 2.0, 2000: 4.0, 2010: 1000.0}
        self.assertEqual(asof_proxy_value(values, 2005), 4.0)
        self.assertEqual(asof_proxy_value(values, 2010), 1000.0)

    def test_asof_proxy_value_rejects_empty_precoverage_and_nonfinite(self):
        with self.assertRaisesRegex(ValueError, "empty series"):
            asof_proxy_value({}, 2000)
        with self.assertRaisesRegex(ValueError, "at or before"):
            asof_proxy_value({2001: 5.0}, 2000)
        with self.assertRaisesRegex(ValueError, "not finite"):
            asof_proxy_value({1999: float("nan")}, 2000)

    def test_rejects_year_value_length_mismatch(self):
        with self.assertRaisesRegex(ValueError, "Year arrays must match"):
            evaluate_chronological_baselines([1, 2], [3], [2000], [2001])


if __name__ == "__main__":
    unittest.main()
