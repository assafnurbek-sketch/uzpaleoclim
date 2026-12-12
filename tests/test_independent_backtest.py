import math
import random
import unittest

from uzpac.science.independent_backtest import (
    autocorrelation_aware_significance,
    chronological_backtest,
    chronological_folds,
    effective_sample_size,
    lag1_autocorrelation,
    multi_cross_validation,
    phase_randomized_surrogate,
)


class IndependentBacktestTests(unittest.TestCase):
    def test_chronological_folds_never_train_on_or_after_test_block(self):
        folds = chronological_folds(list(range(1900, 2001)), block_years=5, step_years=5)
        self.assertTrue(folds)
        for fold in folds:
            self.assertLess(fold["train_end"], fold["test_start"])
            self.assertGreaterEqual(fold["test_start"] - fold["train_end"], 2)
            self.assertGreaterEqual(fold["n_train"], 15)
            self.assertGreaterEqual(fold["n_test"], 5)

    def test_chronological_backtest_reports_multiple_out_of_sample_folds(self):
        proxy = {year: math.sin(year / 3) for year in range(1900, 2001)}
        target = {year: 2 * proxy[year] + 0.3 for year in proxy}
        result = chronological_backtest(proxy, target)
        self.assertEqual(result["status"], "ASSESSED")
        self.assertGreaterEqual(result["fold_count"], 5)
        self.assertLess(result["pooled_metrics"]["rmse"], 1e-8)

    def test_multi_cross_validation_runs_distinct_block_widths(self):
        proxy = {year: float(year % 11) for year in range(1900, 2001)}
        target = {year: proxy[year] * 1.7 - 2 for year in proxy}
        result = multi_cross_validation(proxy, target)
        self.assertEqual(result["status"], "ASSESSED")
        self.assertEqual(
            [run["folds"][0]["n_test"] for run in result["window_scenarios"]],
            [5, 10],
        )

    def test_insufficient_overlap_is_not_scored(self):
        proxy = {year: float(year) for year in range(2000, 2018)}
        target = {year: float(year) for year in range(2000, 2018)}
        result = chronological_backtest(proxy, target)
        self.assertEqual(result["status"], "INSUFFICIENT_OVERLAP")
        significance = autocorrelation_aware_significance(list(proxy.values()), list(target.values()))
        self.assertEqual(significance["status"], "ASSESSED")

    def test_phase_randomization_preserves_mean_and_variance(self):
        values = [math.sin(i / 3) + 0.2 * math.cos(i / 7) for i in range(64)]
        surrogate = phase_randomized_surrogate(values, random.Random(7))
        self.assertAlmostEqual(sum(values) / len(values), sum(surrogate) / len(surrogate), places=10)
        self.assertAlmostEqual(
            sum((v - sum(values) / len(values)) ** 2 for v in values),
            sum((v - sum(surrogate) / len(surrogate)) ** 2 for v in surrogate),
            places=8,
        )

    def test_autocorrelation_aware_significance_is_reproducible(self):
        x = [math.sin(i / 5) + 0.1 * math.sin(i / 1.7) for i in range(40)]
        y = [math.sin((i - 1) / 5) + 0.1 * math.sin(i / 2.1) for i in range(40)]
        first = autocorrelation_aware_significance(x, y, iterations=199, seed=123)
        second = autocorrelation_aware_significance(x, y, iterations=199, seed=123)
        self.assertEqual(first, second)
        self.assertEqual(first["status"], "ASSESSED")
        self.assertGreaterEqual(first["p_value"], 0)
        self.assertLessEqual(first["p_value"], 1)
        self.assertEqual(first["iterations"], 199)

    def test_effective_sample_size_accounts_for_persistence(self):
        persistent = [math.sin(i / 10) for i in range(80)]
        effective = effective_sample_size(persistent, persistent)
        self.assertIsNotNone(effective)
        self.assertLess(effective, len(persistent))
        self.assertIsNotNone(lag1_autocorrelation(persistent))


if __name__ == "__main__":
    unittest.main()
