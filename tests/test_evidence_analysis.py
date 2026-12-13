import unittest

from uzpac.api.evidence_analysis import (
    build_data_analysis,
    build_ml_readiness,
    build_oasis_comparison,
)


class EvidenceAnalysisTests(unittest.TestCase):
    def test_data_analysis_returns_real_registry_inventory_without_reconstruction(self):
        result = build_data_analysis(300, 400)
        self.assertEqual(result["mode"], "data_analysis")
        self.assertEqual(result["analysis_kind"], "DESCRIPTIVE_DATA_INVENTORY")
        self.assertEqual(result["data_analysis"]["formula_registry"]["formula_count"], 48)
        self.assertEqual(result["data_analysis"]["dataset_count"], 25)
        self.assertEqual(result["data_analysis"]["formula_registry"]["exploratory_allowlisted_count"], 10)
        self.assertEqual(result["data_analysis"]["formula_registry"]["runtime_implemented_count"], 6)
        self.assertEqual(result["data_analysis"]["formula_registry"]["runtime_unimplemented_count"], 4)
        self.assertEqual(result["ml_readiness"]["status"], "BLOCKED_NO_VERIFIED_TRAINING_MATRIX")
        self.assertEqual(result["calibration_validation"]["scientifically_calibrated_models"], 0)
        self.assertEqual(result["calibration_validation"]["scientific_status"], "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED")
        self.assertFalse(result["calculation_executed"])
        self.assertFalse(result["scientific_reconstruction"])
        self.assertFalse(result["execution_allowed"])

    def test_oasis_comparison_reports_two_evidence_gated_units(self):
        result = build_oasis_comparison(300, 400)
        self.assertEqual(result["status"], "EVIDENCE_INVENTORY_ONLY")
        self.assertFalse(result["comparison_allowed"])
        self.assertEqual(
            {item["id"] for item in result["comparison_units"]},
            {"fergana_valley", "tashkent_oasis"},
        )
        for unit in result["comparison_units"]:
            self.assertEqual(unit["site_membership_status"], "unresolved")
            self.assertFalse(unit["confirmed_polygon_available"])
            self.assertEqual(
                unit["numeric_regional_comparison"],
                "BLOCKED_UNTIL_REGIONALLY_ASSIGNED_EVIDENCE_EXISTS",
            )
        self.assertTrue(all(item["region_assignment"] == "NOT_ESTABLISHED" for item in result["dataset_evidence"]))
        self.assertTrue(result["source_catalog"])
        self.assertTrue(result["regional_evidence_records"])
        self.assertTrue(result["historical_map_catalog"])
        for unit in result["comparison_units"]:
            self.assertTrue(unit["site_candidates"])
            self.assertTrue(all(site["membership_status"] == "UNRESOLVED_CANDIDATE_ONLY" for site in unit["site_candidates"]))

    def test_ml_readiness_does_not_promote_pending_or_legacy_caches(self):
        result = build_ml_readiness()
        self.assertEqual(result["status"], "BLOCKED_NO_VERIFIED_TRAINING_MATRIX")
        self.assertFalse(result["training_matrix_available"])
        self.assertFalse(result["scientific_approval"])
        self.assertEqual(result["scientifically_calibrated_models"], 0)
        self.assertTrue(result["blockers"])
        self.assertTrue(result["candidate_acquisition_records"])


if __name__ == "__main__":
    unittest.main()
