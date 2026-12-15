import json
import unittest
from pathlib import Path

from uzpac.api.calculation_readiness import assess_calculation_readiness


class CalculationReadinessApiTests(unittest.TestCase):
    def test_default_data_analysis_reports_48_formulas_and_dataset_inventory(self):
        result = assess_calculation_readiness({})
        self.assertEqual(result["mode"], "data_analysis")
        self.assertEqual(result["request_scope"]["formula_count"], 48)
        self.assertEqual(len(result["formula_diagnostics"]), 48)
        self.assertEqual(result["request_scope"]["input_verification"], "NOT_PERFORMED")
        registry = json.loads((Path(__file__).resolve().parents[1] / "data/dataset_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(result["data_analysis"]["dataset_count"], len(registry["datasets"]))
        self.assertEqual(result["data_analysis"]["requested_period_ce"], {"start": 300, "end": 400})
        self.assertEqual(result["data_analysis"]["calibration"]["scientifically_calibrated_models"], 0)
        ks06a = next(item for item in result["data_analysis"]["datasets"] if item["dataset_id"] == "UZPAC-KS06A-D18O")
        self.assertEqual(ks06a["proxy_statistics"]["full_series_statistics"]["n"], 134)
        self.assertEqual(ks06a["proxy_statistics"]["requested_period_rows_nominal"], 0)
        self.assertEqual(ks06a["proxy_statistics"]["chronology_uncertainty"], "NOT_FULLY_PROPAGATED")
        self.assertEqual(ks06a["proxy_statistics"]["age_column_metadata_status"], "REGISTRY_COLUMN_MISMATCH")
        self.assertEqual(ks06a["coverage_for_requested_period"], "NO_OVERLAP")
        self.assertEqual(ks06a["proxy_statistics"]["nominal_calendar_coverage"], {"start": "7941 BCE", "end": "1621 BCE"})
        ton2 = next(item for item in result["data_analysis"]["datasets"] if item["dataset_id"] == "UZPAC-TON2-PROXY")
        self.assertEqual(ton2["proxy_statistics"]["requested_period_rows_nominal"], 2)
        guliya = next(item for item in result["data_analysis"]["datasets"] if item["dataset_id"] == "UZPAC-GULIYA-ICE")
        self.assertEqual(guliya["coverage_for_requested_period"], "NO_OVERLAP")
        self.assertFalse(result["execution_allowed"])
        self.assertFalse(result["ready_to_execute"])
        self.assertEqual(result["execution_integration"], "NOT_CONNECTED")

    def test_ks08_6_registry_exposes_both_isotopes_and_interpolated_age_limits(self):
        result = assess_calculation_readiness({"start": ["600"], "end": ["1100"]})
        d18o = next(
            item for item in result["data_analysis"]["datasets"]
            if item["dataset_id"] == "UZPAC-KS08-6-D18O"
        )
        d13c = next(
            item for item in result["data_analysis"]["datasets"]
            if item["dataset_id"] == "UZPAC-KS08-6-D13C"
        )
        for item, column, age_status in ((d18o, "d18OcarbVPDB", "VERIFIED_FROM_LOCAL_HEADER_COMMENT_AND_NOAA_PARENT_METADATA"), (d13c, "d13CcarbVPDB", "PARTIALLY_VERIFIED_FROM_NOAA_PARENT_STUDY_METADATA")):
            stats = item["proxy_statistics"]
            self.assertEqual(stats["full_series_statistics"]["n"], 46)
            self.assertEqual(stats["requested_period_rows_nominal"], 46)
            self.assertEqual(stats["age_column_used"], "age_calBP")
            self.assertEqual(stats["age_column_metadata_status"], "MATCH_OR_NOT_RECORDED")
            self.assertEqual(stats["value_column_used"], column)
            self.assertEqual(stats["isotope_column_metadata_status"], "MATCH_OR_NOT_RECORDED")
            self.assertEqual(stats["nominal_calendar_coverage"], {"start": "632 CE", "end": "1098 CE"})
            self.assertEqual(stats["age_uncertainty_status"], "NOT_AVAILABLE_PER_OBSERVATION")
            self.assertEqual(stats["age_unit_verification_status"], age_status)
            self.assertEqual(stats["source_copy_integrity_status"], "NOT_VERIFIED")
            self.assertEqual(stats["repository_file_header_status"], "SIMPLIFIED_HEADER_WITH_AGE_UNIT_COMMENT")
            self.assertIn("linear interpolation", stats["age_model_method"].casefold())
            self.assertEqual(item["coverage_for_requested_period"], "OVERLAP")
        self.assertNotEqual(
            d18o["proxy_statistics"]["full_series_statistics"]["mean"],
            d13c["proxy_statistics"]["full_series_statistics"]["mean"],
        )

    def test_data_analysis_marks_unknown_coverage_as_not_documented(self):
        result = assess_calculation_readiness({"start": ["300"], "end": ["400"]})
        unknown = [
            item for item in result["data_analysis"]["datasets"]
            if item["coverage_for_requested_period"] == "NOT_DOCUMENTED"
        ]
        self.assertTrue(unknown)
        self.assertIn("does not prove absence", result["data_analysis"]["interpretation"])

    def test_talisman_age_bp_coverage_is_counted_for_ce_period(self):
        result = assess_calculation_readiness({"start": ["300"], "end": ["400"]})
        datasets = result["data_analysis"]["datasets"]
        expected_coverage = {
            "UZPAC-TALISMAN-F11-ISOTOPES-TAN2024": (-5824, 1294),
            "UZPAC-TALISMAN-F11-TRACE-TAN2024": (-5813, 1233),
            "UZPAC-TALISMAN-F11-PUBLISHED-DROUGHT-INDEX-TAN2024": (-5810, 1234),
        }
        for dataset_id, (start, end) in expected_coverage.items():
            record = next(item for item in datasets if item["dataset_id"] == dataset_id)
            self.assertEqual((record["coverage_start_ce"], record["coverage_end_ce"]), (start, end))
            self.assertEqual(record["coverage_for_requested_period"], "OVERLAP")
        # The parent archive is a container for the three component series and
        # has no independent time range; counting it would duplicate coverage.
        parent = next(
            item for item in datasets
            if item["dataset_id"] == "UZPAC-TALISMAN-F11-2024"
        )
        self.assertEqual(parent["coverage_for_requested_period"], "NOT_DOCUMENTED")
        self.assertEqual(
            sum(item["coverage_for_requested_period"] == "OVERLAP" for item in datasets),
            5,
        )

    def test_formula_diagnostics_keep_status_and_permission_distinct(self):
        result = assess_calculation_readiness({
            "mode": ["data_analysis"],
            "formula_ids": ["GHG-005"],
        })
        formula = result["formula_diagnostics"][0]
        self.assertEqual(formula["permission"], "DIAGNOSTICS_ONLY")
        self.assertEqual(formula["status"], "UNVERIFIED_AND_VALIDATION_LEAKAGE_RISK")
        self.assertIn("ridge penalty parameter lambda", formula["finding"])

    def test_exploratory_mode_requires_opt_in_and_formula_allowlist(self):
        result = assess_calculation_readiness({
            "mode": ["exploratory_reconstruction"],
            "formula_ids": ["TR-004"],
        })
        self.assertFalse(result["policy_eligible"])
        self.assertTrue(any("opt-in" in item for item in result["blockers"]))
        self.assertFalse(result["execution_allowed"])

    def test_explicit_exploratory_opt_in_never_enables_execution(self):
        result = assess_calculation_readiness({
            "mode": ["exploratory_reconstruction"],
            "formula_ids": ["TR-004"],
            "explicit_opt_in": ["true"],
        })
        self.assertTrue(result["policy_eligible"])
        self.assertEqual(result["output_classification"], "EXPLORATORY_ONLY_NOT_EXECUTED")
        self.assertFalse(result["ready_to_execute"])
        self.assertFalse(result["execution_allowed"])
        self.assertEqual(result["execution_integration"], "NOT_CONNECTED")

    def test_client_cannot_assert_inputs_verified(self):
        with self.assertRaisesRegex(ValueError, "server-controlled"):
            assess_calculation_readiness({
                "mode": ["data_analysis"],
                "inputs_verified": ["true"],
            })

    def test_invalid_mode_duplicate_parameters_and_period_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "Unsupported calculation mode"):
            assess_calculation_readiness({"mode": ["invented_mode"]})
        with self.assertRaisesRegex(ValueError, "at most once"):
            assess_calculation_readiness({"mode": ["data_analysis", "scientific_reconstruction"]})
        with self.assertRaisesRegex(ValueError, "start must be less than"):
            assess_calculation_readiness({"start": ["400"], "end": ["300"]})

    def test_scientific_mode_is_blocked_without_formula_ids_and_evidence(self):
        result = assess_calculation_readiness({
            "mode": ["scientific_reconstruction"],
        })
        self.assertFalse(result["policy_eligible"])
        self.assertFalse(result["execution_allowed"])
        self.assertTrue(result["blockers"])


if __name__ == "__main__":
    unittest.main()
