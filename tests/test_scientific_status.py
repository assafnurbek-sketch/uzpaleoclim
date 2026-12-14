from __future__ import annotations

import unittest

from uzpac.api.scientific_status import build_scientific_status_report
from uzpac.science.exploratory_execution import IMPLEMENTED_FORMULAS, _HANDLERS


class ScientificStatusReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = build_scientific_status_report()

    def test_all_registered_datasets_are_included_without_promoting_unverified_sources(self) -> None:
        self.assertEqual(self.report["dataset_summary"]["registered_count"], 27)
        self.assertEqual(len(self.report["datasets"]), 27)
        self.assertEqual(self.report["dataset_summary"]["regional_assignment_confirmed_count"], 0)
        self.assertTrue(all(item["review_status"] in {
            "TASDIQLANGAN", "PARTIALLY_VERIFIED", "NOT_VERIFIED"
        } for item in self.report["datasets"]))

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

    def test_report_does_not_claim_paleoclimate_reconstruction(self) -> None:
        self.assertFalse(self.report["scientific_reconstruction"])
        self.assertEqual(self.report["status"], "DIAGNOSTIC_REVIEW_AVAILABLE")


if __name__ == "__main__":
    unittest.main()
