import json
import math
import unittest
from pathlib import Path

from uzpac.api.evidence_analysis import (
    build_data_analysis,
    build_ml_readiness,
    build_oasis_comparison,
    build_speleothem_proxy_evidence,
    calendar_year_fields,
)


class EvidenceAnalysisTests(unittest.TestCase):
    def test_data_analysis_returns_real_registry_inventory_without_reconstruction(self):
        result = build_data_analysis(632, 1098)
        self.assertEqual(result["mode"], "data_analysis")
        self.assertEqual(result["analysis_kind"], "DESCRIPTIVE_DATA_INVENTORY")
        self.assertEqual(result["data_analysis"]["formula_registry"]["formula_count"], 48)
        registry = json.loads((Path(__file__).resolve().parents[1] / "data/dataset_registry.json").read_text(encoding="utf-8"))
        self.assertEqual(result["data_analysis"]["dataset_count"], len(registry["datasets"]))
        # SOIL-001 is intentionally excluded because its legacy reconstruction is blocked.
        self.assertEqual(result["data_analysis"]["formula_registry"]["exploratory_allowlisted_count"], 9)
        self.assertEqual(result["data_analysis"]["formula_registry"]["runtime_implemented_count"], 6)
        self.assertEqual(result["data_analysis"]["formula_registry"]["runtime_unimplemented_count"], 3)
        self.assertEqual(result["ml_readiness"]["status"], "BLOCKED_NO_VERIFIED_TRAINING_MATRIX")
        self.assertEqual(result["calibration_validation"]["scientifically_calibrated_models"], 0)
        self.assertEqual(result["calibration_validation"]["scientific_status"], "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED")
        self.assertFalse(result["calculation_executed"])
        self.assertFalse(result["scientific_reconstruction"])
        self.assertFalse(result["execution_allowed"])
        self.assertEqual(result["analysis_conclusion"]["algorithm"], "EVIDENCE_GATED_NARRATIVE_V1")
        self.assertFalse(result["analysis_conclusion"]["is_climate_reconstruction"])
        self.assertIn("uz", result["analysis_conclusion"]["conclusions"])
        self.assertIn("en", result["analysis_conclusion"]["conclusions"])

    def test_speleothem_proxy_evidence_returns_real_observations_without_climate_conversion(self):
        result = build_speleothem_proxy_evidence(632, 1098)
        self.assertEqual(result["status"], "AVAILABLE_FOR_PALEO_PROXY_INTERPRETATION")
        self.assertEqual(result["proxy_use_status"], "ALLOWED_WITH_EXPLICIT_PROXY_INTERPRETATION_AND_CHRONOLOGY_LIMITS")
        self.assertEqual(result["instrumental_transfer_calibration"], "PENDING_TARGET_SITE_MODERN_MONITORING_AND_INDEPENDENT_VALIDATION")
        self.assertEqual(result["total_source_observations"], 18964)
        self.assertEqual(result["total_core_isotope_series"], 12)
        self.assertEqual(result["total_core_proxy_series"], 13)
        self.assertGreater(result["requested_period_observations"], 0)
        self.assertTrue(all(632 <= row["year_CE"] <= 1098 for row in result["records"]))
        self.assertTrue(all(row["climate_variable_conversion"] == "NONE" for row in result["records"]))
        self.assertTrue(all("air_T_C" not in row and "precip_mm" not in row for row in result["records"]))
        self.assertTrue(any(row["core_id"] == "KS08-6" and row["proxy_id"] == "SPELEOTHEM_DELTA18O" for row in result["records"]))
        self.assertTrue(any(row["core_id"] == "KS08-6" and row["proxy_id"] == "SPELEOTHEM_DELTA13C" for row in result["records"]))

    def test_data_analysis_reports_requested_period_count_separately_from_archive_size(self):
        result = build_data_analysis(632, 1098)
        proxy = result["speleothem_proxy_evidence"]
        self.assertEqual(proxy["status"], "AVAILABLE_FOR_PALEO_PROXY_INTERPRETATION")
        self.assertEqual(proxy["total_source_observations"], 18964)
        self.assertEqual(proxy["total_core_isotope_series"], 12)
        self.assertEqual(proxy["total_core_proxy_series"], 13)
        self.assertEqual(proxy["requested_period_ce"], {"start": 632, "end": 1098})
        self.assertGreater(proxy["requested_period_observations"], 0)
        self.assertEqual(
            proxy["instrumental_transfer_calibration"],
            "PENDING_TARGET_SITE_MODERN_MONITORING_AND_INDEPENDENT_VALIDATION",
        )

    def test_data_analysis_proxy_rows_are_scoped_to_selected_300_400_period(self):
        result = build_data_analysis(300, 400)
        proxy = result["speleothem_proxy_evidence"]
        self.assertEqual(proxy["requested_period_ce"], {"start": 300, "end": 400})
        self.assertEqual(proxy["requested_period_observations"], 52)
        selected_series = [item for item in proxy["series"] if item["selected_observations"]]
        self.assertEqual(len(selected_series), 5)
        self.assertEqual(
            {
                (item["core_id"], item["proxy_id"], item["selected_observations"])
                for item in selected_series
            },
            {
                ("TON-2", "SPELEOTHEM_DELTA18O", 2),
                ("TON-2", "SPELEOTHEM_DELTA13C", 2),
                ("F11", "SPELEOTHEM_DELTA18O", 16),
                ("F11", "SPELEOTHEM_DELTA13C", 16),
                ("F11", "SPELEOTHEM_SR_CA", 16),
            },
        )

    def test_calendar_year_fields_use_historical_bce_ce_without_year_zero(self):
        self.assertEqual(
            calendar_year_fields(0),
            {
                "year_astronomical": 0.0,
                "calendar_year": 1.0,
                "calendar_era": "BCE",
                "calendar_year_label": "1 BCE",
            },
        )
        self.assertEqual(calendar_year_fields(1)["calendar_year_label"], "1 CE")
        self.assertEqual(calendar_year_fields(-4999)["calendar_year_label"], "5000 BCE")
        self.assertEqual(calendar_year_fields(0.4)["calendar_year_label"], "1 BCE")
        self.assertEqual(calendar_year_fields(0.6)["calendar_year_label"], "1 CE")

    def test_bce_proxy_selection_exposes_explicit_calendar_labels(self):
        result = build_speleothem_proxy_evidence(-4999, -2999)
        self.assertGreater(result["requested_period_observations"], 0)
        self.assertEqual(
            result["calendar_convention"]["mapping"],
            "1 BCE = 0; 1 CE = 1; no historical year zero; calendar labels round to the nearest whole year",
        )
        self.assertTrue(all(row["calendar_era"] == "BCE" for row in result["records"]))
        self.assertTrue(all(row["year_astronomical"] <= 0 for row in result["records"]))
        self.assertTrue(all(row["calendar_year"] == 1 - math.floor(row["year_astronomical"] + 0.5) for row in result["records"]))
        self.assertTrue(all(row["calendar_year_label"].endswith(" BCE") for row in result["records"]))

    def test_analysis_accepts_oldest_registered_ton1_proxy_year(self):
        result = build_data_analysis(-132109, -132109)
        self.assertEqual(result["data_analysis"]["requested_period_ce"], {"start": -132109, "end": -132109})
        self.assertGreater(result["speleothem_proxy_evidence"]["requested_period_observations"], 0)
    def test_oasis_comparison_uses_open_ended_geography_registry(self):
        result = build_oasis_comparison(1998, 2014)
        self.assertEqual(result["status"], "EVIDENCE_INVENTORY_ONLY")
        self.assertFalse(result["comparison_allowed"])
        self.assertGreaterEqual(len(result["comparison_units"]), 7)
        ids = {item["id"] for item in result["comparison_units"]}
        self.assertTrue({"fergana_valley", "tashkent_oasis"}.issubset(ids))
        for unit in result["comparison_units"]:
            self.assertEqual(unit["site_membership_status"], "unresolved")
            self.assertFalse(unit["confirmed_polygon_available"])
            self.assertEqual(
                unit["numeric_regional_comparison"],
                "BLOCKED_UNTIL_REGIONALLY_ASSIGNED_EVIDENCE_EXISTS",
            )
            self.assertTrue(all(site["membership_status"] == "UNRESOLVED_CANDIDATE_ONLY" for site in unit["site_candidates"]))
        self.assertTrue(all(item["region_assignment"] == "NOT_ESTABLISHED" for item in result["dataset_evidence"]))
        self.assertTrue(result["source_catalog"])
        self.assertTrue(result["regional_evidence_records"])
        self.assertTrue(all(item["selected_period_status"] in {"OVERLAPS_REQUESTED_CE_PERIOD", "REPORTED_YEAR_WITHIN_REQUESTED_CE_PERIOD"} for item in result["regional_evidence_records"]))
        self.assertTrue(result["regional_evidence_period_unresolved"])
        self.assertTrue(result["historical_map_catalog"])
        self.assertEqual(result["analysis_conclusion"]["algorithm"], "EVIDENCE_GATED_NARRATIVE_V1")
        self.assertIn("regional_assignment_unresolved", result["analysis_conclusion"]["limitations_codes"])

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
