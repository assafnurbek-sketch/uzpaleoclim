import copy
import json
import unittest
from pathlib import Path

from scripts.validate_calibration_audit import validate_payload, validate_registry


class CalibrationAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "data" / "calibration_registry.json"
        cls.payload = json.loads(path.read_text(encoding="utf-8"))

    def test_registry_is_structurally_valid(self):
        self.assertEqual(validate_registry(), [])

    def test_exploratory_tree_ring_experiments_are_recorded_without_approval(self):
        policy = self.payload["policy"]
        self.assertTrue(policy["calibration_performed"])
        self.assertTrue(policy["independent_validation_performed"])
        self.assertEqual(policy["scientifically_calibrated_models"], 0)
        self.assertIn("exploratory", policy["calibration_performed_scope"].lower())
        self.assertIn("not scientific approval", policy["independent_validation_scope"].lower())

    def test_every_dataset_remains_blocked_until_evidence_review(self):
        for dataset in self.payload["datasets"]:
            self.assertEqual(dataset["calibration_eligibility"], "BLOCKED")
            self.assertNotEqual(dataset["status"], "CALIBRATED")

    def test_critical_instrumental_and_proxy_candidates_are_inventoried(self):
        ids = {item["id"] for item in self.payload["datasets"]}
        for dataset_id in (
            "ERA5-AXSIKENT-ANNUAL",
            "ERA5-QANQA-ANNUAL",
            "SPELEOTHEM-DELTA18O",
            "SPELEOTHEM-DELTA13C",
            "TREE-RING-KYRG",
            "TREE-RING-RAW-RWL-KYRG012-KYRG015",
            "TREE-RING-PAGES2K-V2-KYRG",
            "INSTRUMENTAL-STATION-OBSERVATIONS",
        ):
            self.assertIn(dataset_id, ids)

    def test_speleothem_and_archaeology_gaps_have_future_data_contracts(self):
        future = self.payload["future_data_requirements"]
        self.assertTrue(future["cave_monitoring"])
        self.assertTrue(future["archaeology_climate_series"])
        self.assertTrue(future["archaeology_proxy_series"])
        datasets = {item["id"]: item for item in self.payload["datasets"]}
        self.assertIn("SISAL_monv1", datasets["SPELEOTHEM-DELTA18O"]["future_research_path"])
        self.assertIn("new", datasets["ERA5-AXSIKENT-ANNUAL"]["future_rebuild"].lower())

    def test_legacy_calibration_leakage_paths_are_documented(self):
        findings = {item["id"]: item for item in self.payload["code_path_findings"]}
        self.assertIn("future information", findings["CAL-PY-002"]["finding"])
        self.assertIn("independent holdout", findings["CAL-PY-004"]["finding"])
        self.assertIn("synthesized_1900_2025", findings["CAL-PY-003"]["finding"])
        self.assertIn("synthetic monthly", findings["CAL-PY-001"]["finding"])


    def test_tonnelnaya_2012_spot_samples_remain_context_only(self):
        root = Path(__file__).resolve().parents[1]
        evidence = json.loads(
            (root / "data" / "external_sources" / "tonnelnaya_2012_water_sampling_evidence.json")
            .read_text(encoding="utf-8")
        )
        self.assertEqual(evidence["calibration_assessment"]["status"], "INVENTORY_ONLY")
        self.assertEqual(evidence["calibration_assessment"]["calibration_eligibility"], "BLOCKED")
        self.assertFalse(evidence["preservation"]["source_measurements_copied"])
        datasets = {item["id"]: item for item in self.payload["datasets"]}
        spot = datasets["TONNELNAYA-2012-SPOT-WATER-ISOTOPES"]
        self.assertEqual(spot["status"], "INVENTORY_ONLY")
        self.assertEqual(spot["calibration_eligibility"], "BLOCKED")
        self.assertIn("SISAL_monv1", datasets["SPELEOTHEM-DELTA18O"]["future_research_path"])
        self.assertEqual(self.payload["policy"]["scientifically_calibrated_models"], 0)

    def test_cave_monitoring_followup_does_not_overstate_calibration_evidence(self):
        root = Path(__file__).resolve().parents[1]
        followup = json.loads(
            (root / "data" / "external_sources" / "cave_monitoring_followup_evidence.json")
            .read_text(encoding="utf-8")
        )
        ton = followup["tonnel_naya"]
        self.assertIn("RAW_TIME_SERIES_NOT_RETRIEVED", ton["original_researcher_monitoring"]["classification"])
        self.assertIn("SPECIMEN_LEVEL_CROSSWALK_NOT_ESTABLISHED", ton["2012_water_to_stalagmite_crosswalk"]["assessment"])
        self.assertIn("Do not assign", ton["2012_water_to_stalagmite_crosswalk"]["decision"])
        self.assertFalse(ton["modern_carbonate"]["modern_farmed_calcite_found"])
        self.assertFalse(ton["modern_carbonate"]["modern_carbonate_isotope_time_series_found"])
        self.assertEqual(followup["scientific_decision"]["scientifically_calibrated_models"], 0)
        self.assertIn("PROXY_USE_ALLOWED", followup["scientific_decision"]["speleothem_delta18o"])
        self.assertIn("PROXY_USE_ALLOWED", followup["scientific_decision"]["speleothem_delta13c"])
        kesang = followup["kesang"]
        self.assertIn("NO_DATED_CAVE_LOGGER", kesang["classification"])
        self.assertFalse(followup["scientific_decision"]["source_measurements_copied"])
        self.assertFalse(followup["scientific_decision"]["synthetic_values_created"])

    def test_speleothem_proxy_use_is_allowed_separately_from_transfer_calibration(self):
        datasets = {item["id"]: item for item in self.payload["datasets"]}
        for dataset_id in ("SPELEOTHEM-DELTA18O", "SPELEOTHEM-DELTA13C"):
            dataset = datasets[dataset_id]
            self.assertEqual(dataset["proxy_use_status"], "ELIGIBLE_AS_PUBLISHED_PROXY_EVIDENCE")
            self.assertEqual(
                dataset["paleo_reconstruction_eligibility"],
                "ALLOW_WITH_EXPLICIT_PROXY_INTERPRETATION_AND_CHRONOLOGY_LIMITS",
            )
            self.assertEqual(dataset["calibration_eligibility"], "BLOCKED")
            self.assertEqual(
                dataset["instrumental_transfer_calibration"],
                "PENDING_TARGET_SITE_MODERN_MONITORING_AND_INDEPENDENT_VALIDATION",
            )
        self.assertIn("proxy_use_policy", self.payload["policy"])

    def test_registry_cannot_claim_scientific_calibration_from_experiment(self):
        altered = copy.deepcopy(self.payload)
        altered["policy"]["scientifically_calibrated_models"] = 1
        errors = validate_payload(altered)
        self.assertTrue(any("scientifically_calibrated_models" in error for error in errors))

    def test_registry_requires_exploratory_fit_and_holdout_to_be_disclosed(self):
        altered = copy.deepcopy(self.payload)
        altered["policy"]["calibration_performed"] = False
        altered["policy"]["independent_validation_performed"] = False
        errors = validate_payload(altered)
        self.assertTrue(any("calibration_performed" in error for error in errors))
        self.assertTrue(any("independent_validation_performed" in error for error in errors))

    def test_dataset_cannot_be_promoted_without_a_new_evidence_review(self):
        altered = copy.deepcopy(self.payload)
        altered["datasets"][0]["calibration_eligibility"] = "ELIGIBLE"
        errors = validate_payload(altered)
        self.assertTrue(any("must remain BLOCKED" in error for error in errors))

    def test_missing_critical_inventory_entry_fails(self):
        altered = copy.deepcopy(self.payload)
        altered["datasets"] = [
            item for item in altered["datasets"] if item["id"] != "ERA5-AXSIKENT-ANNUAL"
        ]
        errors = validate_payload(altered)
        self.assertTrue(any("ERA5-AXSIKENT-ANNUAL" in error for error in errors))

    def test_audit_cannot_claim_synthetic_observations_were_created(self):
        altered = copy.deepcopy(self.payload)
        altered["policy"]["no_synthetic_observations_created"] = False
        errors = validate_payload(altered)
        self.assertTrue(any("no_synthetic_observations_created" in error for error in errors))

    def test_source_and_existing_result_preservation_are_mandatory(self):
        for key in ("source_data_modified", "result_data_modified", "no_existing_results_overwritten"):
            altered = copy.deepcopy(self.payload)
            altered["policy"][key] = not altered["policy"][key]
            errors = validate_payload(altered)
            self.assertTrue(any(key in error for error in errors))

    def test_missing_external_monitoring_leads_fails(self):
        altered = copy.deepcopy(self.payload)
        altered["external_research_sources"] = [
            item for item in altered["external_research_sources"]
            if item["id"] != "SISAL-MONV1"
        ]
        errors = validate_payload(altered)
        self.assertTrue(any("SISAL-MONV1" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
