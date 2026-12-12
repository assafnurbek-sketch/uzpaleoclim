import unittest

from uzpac.science.chronology_uncertainty import (
    age_interval_from_reported_uncertainty,
    age_interval_to_ce,
    assess_bayesian_hierarchical_readiness,
    summarize_observation_uncertainty,
)


class ChronologyUncertaintyTests(unittest.TestCase):
    def test_kyr_uncertainty_is_converted_to_calendar_years(self):
        interval = age_interval_from_reported_uncertainty(9890, 0.02, "ka (2σ)")
        self.assertIsNotNone(interval)
        self.assertEqual(interval.uncertainty_2sigma_years, 20)
        self.assertEqual(interval.lower_years_bp, 9870)
        self.assertEqual(interval.upper_years_bp, 9910)

    def test_year_uncertainty_is_preserved(self):
        interval = age_interval_from_reported_uncertainty(8171, 110, "yr (2σ)")
        self.assertEqual(interval.lower_years_bp, 8061)
        self.assertEqual(interval.upper_years_bp, 8281)

    def test_bp_to_ce_bounds_are_ordered(self):
        interval = age_interval_from_reported_uncertainty(8171, 110, "yr (2σ)")
        self.assertEqual(age_interval_to_ce(interval), (-6331, -6111))

    def test_missing_or_unsupported_uncertainty_is_not_imputed(self):
        self.assertIsNone(age_interval_from_reported_uncertainty(1000, None, None))
        self.assertIsNone(age_interval_from_reported_uncertainty(1000, 10, "unknown"))

    def test_negative_bp_is_valid_for_post_1950_calendar_ages(self):
        interval = age_interval_from_reported_uncertainty(-20, 5, "yr (2σ)")
        self.assertEqual(interval.lower_years_bp, -25)
        self.assertEqual(interval.upper_years_bp, -15)

    def test_invalid_values_fail_closed(self):
        for age, uncertainty, unit in (
            (1000, -2, "yr (2σ)"),
            (float("nan"), 2, "yr (2σ)"),
        ):
            with self.subTest(age=age, uncertainty=uncertainty):
                with self.assertRaises(ValueError):
                    age_interval_from_reported_uncertainty(age, uncertainty, unit)

    def test_summary_keeps_unlinked_observations_visible(self):
        result = summarize_observation_uncertainty([
            {"source_id": "A", "age_years_bp": 1000, "age_uncertainty": 20, "age_uncertainty_unit": "yr (2σ)"},
            {"source_id": "A", "age_years_bp": 900, "age_uncertainty": None, "age_uncertainty_unit": None},
        ])
        self.assertEqual(result["total_observations"], 2)
        self.assertEqual(result["observations_with_reported_2sigma_interval"], 1)
        self.assertEqual(result["observations_without_usable_interval"], 1)
        self.assertEqual(result["by_source"]["A"]["unlinked"], 1)

    def test_bayesian_model_is_blocked_without_required_evidence(self):
        result = assess_bayesian_hierarchical_readiness({})
        self.assertEqual(result.status, "BLOCKED")
        self.assertGreaterEqual(len(result.blockers), 7)

    def test_bayesian_model_gate_opens_only_when_all_evidence_is_present(self):
        result = assess_bayesian_hierarchical_readiness({
            "proxy_response_function_documented": True,
            "instrumental_calibration_available": True,
            "independent_validation_available": True,
            "chronology_covariance_available": True,
            "measurement_error_characterized": True,
            "site_metadata_verified": True,
            "independent_site_count": 2,
        })
        self.assertEqual(result.status, "READY_FOR_MODEL_FIT")
        self.assertEqual(result.blockers, ())


if __name__ == "__main__":
    unittest.main()
