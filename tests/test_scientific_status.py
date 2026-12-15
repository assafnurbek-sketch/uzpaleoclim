from __future__ import annotations

import json
import unittest
from pathlib import Path

from uzpac.api.scientific_status import build_scientific_status_report
from uzpac.science.exploratory_execution import IMPLEMENTED_FORMULAS, _HANDLERS


class ScientificStatusReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = build_scientific_status_report()

    def test_all_registered_datasets_are_included_without_promoting_unverified_sources(self) -> None:
        registry = json.loads((Path(__file__).resolve().parents[1] / "data/dataset_registry.json").read_text(encoding="utf-8"))
        expected_count = len(registry["datasets"])
        self.assertEqual(self.report["dataset_summary"]["registered_count"], expected_count)
        self.assertEqual(len(self.report["datasets"]), expected_count)
        self.assertEqual(self.report["dataset_summary"]["regional_assignment_confirmed_count"], 0)
        self.assertTrue(all(item["review_status"] in {
            "TASDIQLANGAN", "PARTIALLY_VERIFIED", "NOT_VERIFIED"
        } for item in self.report["datasets"]))

    def test_every_registered_dataset_has_a_descriptive_domain_label(self) -> None:
        registry = json.loads((Path(__file__).resolve().parents[1] / "data/dataset_registry.json").read_text(encoding="utf-8"))
        self.assertTrue(all(item.get("domain") for item in registry["datasets"]))
        self.assertEqual(
            {
                item["dataset_id"]: item["domain_classification_status"]
                for item in registry["datasets"]
                if item.get("domain_classification_status")
            },
            {
                "UZPAC-CLIMATE-ANNUAL": "DESCRIPTIVE_CLASSIFICATION_ONLY_SOURCE_NOT_VERIFIED",
                "UZPAC-SEASONAL-BASELINE": "DESCRIPTIVE_CLASSIFICATION_ONLY_SOURCE_NOT_VERIFIED",
                "UZPAC-HYDROLOGY": "DESCRIPTIVE_CLASSIFICATION_ONLY_SOURCE_NOT_VERIFIED",
                "UZPAC-SOIL": "DESCRIPTIVE_CLASSIFICATION_ONLY_SOURCE_NOT_VERIFIED",
                "UZPAC-ANOMALIES-220": "DESCRIPTIVE_CLASSIFICATION_ONLY_SOURCE_NOT_VERIFIED",
            },
        )

    def test_all_48_formulas_receive_one_of_four_review_categories(self) -> None:
        self.assertEqual(self.report["formula_summary"]["registered_count"], 48)
        self.assertEqual(len(self.report["formulas"]), 48)
        self.assertEqual(
            set(self.report["formula_summary"]["review_category_counts"]),
            {"TASDIQLANGAN", "SHARTLI", "EKSPERIMENTAL", "BLOKLANGAN"},
        )
        self.assertEqual(self.report["formula_summary"]["scientifically_confirmed_count"], 0)
        self.assertTrue(all(item["review_category"] in {
            "TASDIQLANGAN", "SHARTLI", "EKSPERIMENTAL", "BLOKLANGAN"
        } for item in self.report["formulas"]))

    def test_six_runtime_handlers_match_the_allowlisted_implementations(self) -> None:
        self.assertEqual(len(IMPLEMENTED_FORMULAS), 6)
        self.assertEqual(set(IMPLEMENTED_FORMULAS), set(_HANDLERS))
        self.assertEqual(self.report["runtime_summary"]["implemented_count"], 6)
        self.assertEqual(self.report["runtime_summary"]["implementation_handler_mismatch"], [])

    def test_ml_and_bayesian_remain_gated_without_required_evidence(self) -> None:
        self.assertEqual(self.report["ml"]["status"], "BLOCKED_NO_VERIFIED_TRAINING_MATRIX")
        self.assertFalse(self.report["ml"]["training_matrix_created"])
        self.assertEqual(self.report["bayesian"]["status"], "BLOCKED_INCOMPLETE_CHRONOLOGY_POSTERIOR")
        self.assertFalse(self.report["bayesian"]["activated"])

    def test_each_runtime_formula_has_a_specific_unit_test_mapping(self) -> None:
        runtime = self.report["runtime_implementations"]
        self.assertEqual(len(runtime), 6)
        self.assertTrue(all(item["test_file"] == "tests/test_exploratory_execution.py" for item in runtime))
        self.assertTrue(all(item["test_methods"] for item in runtime))
        self.assertEqual(self.report["runtime_summary"]["test_mapping_missing"], [])

    def test_cave_proxy_periods_are_derived_only_from_existing_clean_csv_values(self) -> None:
        cave_ids = {
            "UZPAC-KS06A-D18O", "UZPAC-KS08-D18O",
            "UZPAC-TON1-PROXY", "UZPAC-TON2-PROXY",
            "UZPAC-KS06A-D13C", "UZPAC-KS08-D13C",
            "UZPAC-TON1-D13C", "UZPAC-TON2-D13C",
        }
        rows = {item["dataset_id"]: item for item in self.report["datasets"]}
        for dataset_id in cave_ids:
            period = rows[dataset_id]["period"]
            self.assertEqual(
                period.get("period_basis"),
                "RANGE_DERIVED_FROM_EXISTING_CLEAN_CSV_AGE_VALUES",
            )
            self.assertIn("historical_calendar_range", period)
            self.assertEqual(period["calendar_convention"], "Historical BCE/CE numbering; no year zero.")
            self.assertNotIn("calendar_year_ce_min", period)
            self.assertNotIn("calendar_year_ce_max", period)

        self.assertEqual(
            rows["UZPAC-KS06A-D18O"]["period"]["historical_calendar_range"]["older"],
            "7941 BCE",
        )
        self.assertEqual(
            rows["UZPAC-TON2-PROXY"]["period"]["historical_calendar_range"]["younger"],
            "2008 CE",
        )
        ks08_6 = rows["UZPAC-KS08-6-D18O"]
        self.assertEqual(
            ks08_6["period"]["historical_calendar_range"],
            {"older": "632 CE", "younger": "1098 CE"},
        )
        self.assertEqual(
            ks08_6["period"]["period_basis"],
            "SOURCE_REGISTERED_NOMINAL_AGE_EXTENT",
        )
        self.assertEqual(
            ks08_6["period"]["age_model_method_status"],
            "PUBLISHED_LINEAR_INTERPOLATION_BETWEEN_FOUR_230TH_HORIZONS",
        )
        self.assertEqual(
            ks08_6["period"]["age_uncertainty_status"],
            "NOT_AVAILABLE_PER_OBSERVATION",
        )
        self.assertEqual(
            ks08_6["period"]["age_unit_verification_status"],
            "VERIFIED_FROM_LOCAL_HEADER_COMMENT_AND_NOAA_PARENT_METADATA",
        )
        self.assertEqual(
            ks08_6["period"]["source_copy_integrity_status"],
            "NOT_VERIFIED",
        )

    def test_formula_categories_are_explicitly_labelled_as_rule_based_triage(self) -> None:
        self.assertIn("rule-based triage", self.report["formula_summary"]["classification_basis"])
        self.assertIn("not independent peer review", self.report["formula_summary"]["classification_basis"])

    def test_report_does_not_claim_paleoclimate_reconstruction(self) -> None:
        self.assertFalse(self.report["scientific_reconstruction"])
        self.assertEqual(self.report["status"], "DIAGNOSTIC_REVIEW_AVAILABLE")


    def test_phase1_file_level_audit_is_exposed_without_scientific_promotion(self):
        phase1 = self.report["phase1_data_audit"]
        self.assertGreater(phase1["data_file_count"], 0)
        self.assertGreater(phase1["total_bytes"], 0)
        self.assertIsInstance(phase1["files"], list)
        self.assertEqual(len(phase1["files"]), phase1["data_file_count"])
        self.assertTrue(all(item["audit_status"] != "VERIFIED" for item in phase1["files"]))

if __name__ == "__main__":
    unittest.main()
