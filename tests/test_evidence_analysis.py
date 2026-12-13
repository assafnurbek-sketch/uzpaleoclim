import unittest

from uzpac.api.evidence_analysis import (
    build_data_analysis,
    build_ml_readiness,
    build_oasis_comparison,
    build_speleothem_proxy_evidence,
)


class EvidenceAnalysisTests(unittest.TestCase):
    def test_data_analysis_returns_real_registry_inventory_without_reconstruction(self):
        result = build_data_analysis(300, 400)
        self.assertEqual(result["mode"], "data_analysis")
        self.assertEqual(result["analysis_kind"], "DESCRIPTIVE_DATA_INVENTORY")
        self.assertEqual(result["data_analysis"]["formula_registry"]["formula_count"], 48)
        self.assertEqual(result["data_analysis"]["dataset_count"], 27)
        self.assertEqual(result["data_analysis"]["formula_registry"]["exploratory_allowlisted_count"], 10)
        self.assertEqual(result["data_analysis"]["formula_registry"]["runtime_implemented_count"], 6)
        self.assertEqual(result["data_analysis"]["formula_registry"]["runtime_unimplemented_count"], 4)
        self.assertEqual(result["ml_readiness"]["status"], "BLOCKED_NO_VERIFIED_TRAINING_MATRIX")
        self.assertEqual(result["calibration_validation"]["scientifically_calibrated_models"], 0)
        self.assertEqual(result["calibration_validation"]["scientific_status"], "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED")
        self.assertFalse(result["calculation_executed"])
        self.assertFalse(result["scientific_reconstruction"])
        self.assertFalse(result["execution_allowed"])

    def test_speleothem_proxy_evidence_returns_real_observations_without_climate_conversion(self):
        result = build_speleothem_proxy_evidence(300, 400)
        self.assertEqual(result["status"], "AVAILABLE_FOR_PALEO_PROXY_INTERPRETATION")
        self.assertEqual(result["proxy_use_status"], "ALLOWED_WITH_EXPLICIT_PROXY_INTERPRETATION_AND_CHRONOLOGY_LIMITS")
        self.assertEqual(result["instrumental_transfer_calibration"], "PENDING_TARGET_SITE_MODERN_MONITORING_AND_INDEPENDENT_VALIDATION")
        self.assertEqual(result["total_source_observations"], 12978)
        self.assertEqual(result["total_core_isotope_series"], 10)
        self.assertGreater(result["requested_period_observations"], 0)
        self.assertTrue(all(300 <= row["year_CE"] <= 400 for row in result["records"]))
        self.assertTrue(all(row["climate_variable_conversion"] == "NONE" for row in result["records"]))
        self.assertTrue(all("air_T_C" not in row and "precip_mm" not in row for row in result["records"]))
        self.assertTrue(any(row["core_id"] == "TON-2" and row["proxy_id"] == "SPELEOTHEM_DELTA18O" for row in result["records"]))
        self.assertTrue(any(row["core_id"] == "TON-2" and row["proxy_id"] == "SPELEOTHEM_DELTA13C" for row in result["records"]))

    def test_data_analysis_reports_proxy_use_and_transfer_calibration_separately(self):
        result = build_data_analysis(300, 400)
        proxy = result["speleothem_proxy_evidence"]
        self.assertEqual(proxy["status"], "AVAILABLE_FOR_PALEO_PROXY_INTERPRETATION")
        self.assertEqual(proxy["total_source_observations"], 12978)
        self.assertEqual(proxy["total_core_isotope_series"], 10)
        self.assertEqual(proxy["requested_period_ce"], {"start": 300, "end": 400})
        self.assertEqual(proxy["requested_period_observations"], 4)
        selected_series = [item for item in proxy["series"] if item["selected_observations"]]
        self.assertEqual(len(selected_series), 2)
        self.assertEqual(
            {(item["core_id"], item["proxy_id"], item["selected_observations"]) for item in selected_series},
            {
                ("TON-2", "SPELEOTHEM_DELTA18O", 2),
                ("TON-2", "SPELEOTHEM_DELTA13C", 2),
            },
        )
        self.assertEqual(
            proxy["instrumental_transfer_calibration"],
            "PENDING_TARGET_SITE_MODERN_MONITORING_AND_INDEPENDENT_VALIDATION",
        )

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
