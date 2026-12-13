import unittest

from uzpac.api.result_synthesis import synthesize_data_analysis


class ResultSynthesisTests(unittest.TestCase):
    def payload(self, overlap=0, proxy=0, calibrated=0, period=None, oasis_blocked=False):
        datasets = [
            {"dataset_id": f"D{i}", "coverage_for_requested_period": "OVERLAP"}
            for i in range(overlap)
        ]
        return {
            "data_analysis": {"requested_period_ce": period or {"start": 300, "end": 400}, "datasets": datasets},
            "speleothem_proxy_evidence": {"requested_period_observations": proxy},
            "calibration_validation": {"scientifically_calibrated_models": calibrated},
            "oasis_comparison": {"comparison_allowed": not oasis_blocked},
        }

    def test_no_evidence_fails_closed(self):
        result = synthesize_data_analysis(self.payload())
        self.assertEqual(result["status"], "INSUFFICIENT_EVIDENCE")
        self.assertFalse(result["is_climate_reconstruction"])
        self.assertIn("uz", result["conclusions"])
        self.assertIn("en", result["conclusions"])

    def test_proxy_evidence_is_descriptive_not_temperature_or_precipitation(self):
        result = synthesize_data_analysis(self.payload(proxy=4))
        self.assertEqual(result["status"], "DESCRIPTIVE_EVIDENCE_ONLY")
        self.assertFalse(result["is_climate_reconstruction"])
        self.assertIn("bevosita °C yoki mm", " ".join(
            item for section in result["conclusions"]["uz"]["sections"]
            for item in section["items"]
        ))

    def test_overlapping_datasets_are_not_mislabeled_as_validated(self):
        result = synthesize_data_analysis(self.payload(overlap=3))
        self.assertEqual(result["metrics"]["registered_datasets_overlapping_period"], 3)
        self.assertEqual(result["status"], "DESCRIPTIVE_EVIDENCE_ONLY")
        self.assertIn("ilmiy validatsiyadan", " ".join(result["conclusions"]["uz"]["summary"]))

    def test_nonzero_model_count_does_not_claim_validated_reconstruction(self):
        result = synthesize_data_analysis(self.payload(proxy=1, calibrated=2))
        self.assertEqual(result["status"], "VALIDATION_REQUIRES_MODEL_LEVEL_REVIEW")
        self.assertFalse(result["is_climate_reconstruction"])

    def test_invalid_period_is_not_inferred(self):
        result = synthesize_data_analysis(self.payload(period={"start": 400, "end": 300}))
        self.assertEqual(result["status"], "INSUFFICIENT_EVIDENCE")
        self.assertIsNone(result["period"])

    def test_oasis_blocker_is_explicit(self):
        result = synthesize_data_analysis(self.payload(proxy=2, oasis_blocked=True))
        self.assertIn("regional_assignment_unresolved", result["limitations_codes"])
        self.assertIn("verify_regional_geography", result["next_step_codes"])


if __name__ == "__main__":
    unittest.main()
