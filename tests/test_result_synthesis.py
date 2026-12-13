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

    def test_no_evidence_returns_contextual_narrative_in_both_languages(self):
        result = synthesize_data_analysis(self.payload())
        self.assertEqual(result["status"], "INSUFFICIENT_EVIDENCE")
        self.assertFalse(result["is_climate_reconstruction"])
        for lang in ("uz", "en"):
            narrative = result["conclusions"][lang]["text"]
            self.assertIsInstance(narrative, str)
            self.assertIn(".", narrative)
            self.assertNotIn("sections", result["conclusions"][lang])
        self.assertIn("Ilmiy natijani aniqlash", result["conclusions"]["uz"]["text"])
        self.assertIn("insufficient", result["conclusions"]["en"]["text"].lower())

    def test_proxy_evidence_is_descriptive_not_temperature_or_precipitation(self):
        result = synthesize_data_analysis(self.payload(proxy=4))
        self.assertEqual(result["status"], "DESCRIPTIVE_EVIDENCE_ONLY")
        self.assertFalse(result["is_climate_reconstruction"])
        self.assertIn("bevosita harorat", result["conclusions"]["uz"]["text"])
        self.assertIn("direct temperature", result["conclusions"]["en"]["text"])

    def test_overlapping_datasets_are_not_mislabeled_as_validated(self):
        result = synthesize_data_analysis(self.payload(overlap=3))
        self.assertEqual(result["metrics"]["registered_datasets_overlapping_period"], 3)
        self.assertEqual(result["status"], "DESCRIPTIVE_EVIDENCE_ONLY")
        self.assertIn("validatsiyadan", result["conclusions"]["uz"]["text"])

    def test_nonzero_model_count_does_not_claim_validated_reconstruction(self):
        result = synthesize_data_analysis(self.payload(proxy=1, calibrated=2))
        self.assertEqual(result["status"], "VALIDATION_REQUIRES_MODEL_LEVEL_REVIEW")
        self.assertFalse(result["is_climate_reconstruction"])
        self.assertIn("validation status", result["conclusions"]["en"]["text"])

    def test_invalid_period_is_not_inferred(self):
        result = synthesize_data_analysis(self.payload(period={"start": 400, "end": 300}))
        self.assertEqual(result["status"], "INSUFFICIENT_EVIDENCE")
        self.assertIsNone(result["period"])
        self.assertIn("vaqt oralig'i", result["conclusions"]["uz"]["text"])

    def test_oasis_blocker_is_explicit_in_prose(self):
        result = synthesize_data_analysis(self.payload(proxy=2, oasis_blocked=True))
        self.assertIn("regional_assignment_unresolved", result["limitations_codes"])
        self.assertIn("Voha miqyosidagi sonli taqqoslash", result["conclusions"]["uz"]["text"])
        self.assertIn("numerical oasis-level comparison", result["conclusions"]["en"]["text"])


if __name__ == "__main__":
    unittest.main()
