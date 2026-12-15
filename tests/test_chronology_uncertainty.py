import unittest
from pathlib import Path

from scripts.audit_phase6_chronology_uncertainty import build_report
from scripts.build_speleothem_proxy_evidence import build_proxy_records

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

    def test_repository_phase6_audit_includes_ks08_6_raw_only_rows(self):
        repository_root = Path(__file__).resolve().parents[1]
        report = build_report(repository_root)
        self.assertEqual(report["summary"]["dataset_count"], 13)
        self.assertEqual(report["summary"]["total_observations"], 18964)
        self.assertEqual(report["summary"]["observations_with_reported_2sigma_interval"], 268)
        self.assertEqual(report["summary"]["observations_without_usable_interval"], 18696)
        self.assertAlmostEqual(report["summary"]["coverage_fraction"], 268 / 18964)
        proxy_records, _manifest = build_proxy_records(repository_root)
        raw_source_links = sum(
            row.get("age_uncertainty_2sigma_years") is not None
            for row in proxy_records
        )
        self.assertEqual(raw_source_links, 269)
        self.assertEqual(raw_source_links - report["summary"]["observations_with_reported_2sigma_interval"], 1)
        for core_id, expected in (("KS06A-H", 7), ("KS08-2-H", 5)):
            links = sum(
                row.get("age_uncertainty_2sigma_years") is not None
                for row in proxy_records
                if row["core_id"] == core_id and row["proxy_id"] == "SPELEOTHEM_DELTA18O"
            )
            self.assertEqual(links, expected)
        self.assertEqual(report["proxy_evidence_series_count"], 13)
        self.assertEqual(report["derived_series_exclusions"][0]["observation_count"], 1762)
        for source_id, count in (
            ("TALISMAN_F11_ISO_2024_D18O", 2001),
            ("TALISMAN_F11_ISO_2024_D13C", 2001),
            ("TALISMAN_F11_TRACE_2024_SR_CA", 1984),
        ):
            item = next(row for row in report["datasets"] if row["source_id"] == source_id)
            self.assertEqual(item["total_observations"], count)
            self.assertEqual(item["observations_with_reported_2sigma_interval"], 33)
            self.assertEqual(item["age_model_method_status"], "PUBLISHED_COPRA_AGE_MODEL_REPORTED_NOT_IMPORTED")
            self.assertEqual(item["chronology_ensemble_status"], "BLOCKED_FULL_COPRA_POSTERIOR_NOT_IMPORTED; CROSS_DEPTH_COVARIANCE_UNAVAILABLE")
        self.assertIn("SPELEOTHEM_SR_CA", report["bayesian_hierarchical_readiness"])
        for source_id in ("KESANG_KS08_6_D18O", "KESANG_KS08_6_D13C"):
            item = next(row for row in report["datasets"] if row["source_id"] == source_id)
            self.assertEqual(item["total_observations"], 46)
            self.assertEqual(item["observations_with_reported_2sigma_interval"], 0)
            self.assertEqual(item["observations_without_usable_interval"], 46)
            self.assertEqual(
                item["age_model_method_status"],
                "PUBLISHED_LINEAR_INTERPOLATION_BETWEEN_FOUR_230TH_HORIZONS",
            )
            self.assertEqual(item["age_uncertainty_status"], "NOT_AVAILABLE_PER_OBSERVATION")
            expected_age_unit_status = ("PARTIALLY_VERIFIED_FROM_NOAA_PARENT_STUDY_METADATA" if source_id.endswith("_D13C") else "VERIFIED_FROM_LOCAL_HEADER_COMMENT_AND_NOAA_PARENT_METADATA")
            self.assertEqual(item["age_unit_verification_status"], expected_age_unit_status)
            self.assertEqual(item["source_copy_integrity_status"], "NOT_BYTE_COMPARED_TO_NOAA_ORIGINAL")
            self.assertEqual(
                item["chronology_ensemble_status"],
                "BLOCKED_NO_PER_OBSERVATION_2SIGMA_OR_CROSS_DEPTH_COVARIANCE",
            )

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
