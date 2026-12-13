import unittest

from uzpac.api.analysis_interpretation import build_analysis_interpretation_report


class AnalysisInterpretationTests(unittest.TestCase):
    def setUp(self):
        self.analysis = {
            "data_analysis": {
                "requested_period_ce": {"start": 900, "end": 950},
                "dataset_count": 3,
                "datasets": [
                    {"dataset_id": "A", "provenance_class": "PROXY", "status": "VERIFIED",
                     "coverage_for_requested_period": "OVERLAP", "rows": 12},
                    {"dataset_id": "B", "provenance_class": "INSTRUMENTAL", "status": "PENDING",
                     "coverage_for_requested_period": "NO_OVERLAP", "rows": None},
                    {"dataset_id": "C", "provenance_class": "PROXY", "status": "NOT_VERIFIED",
                     "coverage_for_requested_period": "NOT_DOCUMENTED", "rows": 4,
                     "known_issues": ["coverage missing"]},
                ],
                "formula_registry": {
                    "formula_count": 8, "diagnostics_only": 8,
                    "blocked_from_scientific_claims": 8,
                },
                "calibration": {"scientifically_calibrated_models": 0},
            },
            "speleothem_proxy_evidence": {
                "requested_period_observations": 2,
                "total_source_observations": 100,
                "total_core_isotope_series": 4,
                "series": [
                    {"site_id": "cave-x", "core_id": "core-1",
                     "proxy_id": "SPELEOTHEM_DELTA18O", "measurement_unit": "permil",
                     "selected_observations": 2, "mean_value": -6.2,
                     "population_sd": 0.3, "minimum_value": -6.5,
                     "maximum_value": -5.9, "selected_period_ce": {"start": 910, "end": 930}},
                    {"site_id": "cave-x", "core_id": "core-2",
                     "proxy_id": "SPELEOTHEM_DELTA13C", "measurement_unit": "permil",
                     "selected_observations": 0, "mean_value": None,
                     "population_sd": None, "minimum_value": None, "maximum_value": None},
                ],
            },
            "ml_readiness": {
                "status": "BLOCKED_NO_VERIFIED_TRAINING_MATRIX",
                "training_matrix_available": False,
            },
            "calibration_validation": {"scientifically_calibrated_models": 0},
        }
        self.regional = {
            "requested_period_ce": {"start": 900, "end": 950},
            "comparison_allowed": False,
            "comparison_units": [
                {"id": "region-x", "site_candidates": [
                    {"site_id": "candidate-1", "membership_status": "UNRESOLVED_CANDIDATE_ONLY"}
                ]}
            ],
            "regional_evidence_period_counts": {
                "matched": 1, "outside": 2, "period_unresolved": 3
            },
            "source_catalog": [
                {"source_id": "S1", "review_status": "REVIEWED"},
                {"source_id": "S2", "review_status": "NOT_REVIEWED"},
            ],
        }

    def test_report_is_scoped_to_requested_period_and_bilingual(self):
        report = build_analysis_interpretation_report(self.analysis, self.regional)
        self.assertEqual(report["requested_period_ce"], {"start": 900, "end": 950})
        self.assertEqual(report["status"], "EXPLORATORY")
        self.assertEqual(report["scientific_reconstruction_status"], "BLOCKED")
        self.assertEqual(report["metrics"][0]["value"], 3)
        self.assertIn("uz", report["conclusions"][0]["text"])
        self.assertIn("en", report["conclusions"][0]["text"])

    def test_missing_coverage_is_not_reported_as_missing_data(self):
        report = build_analysis_interpretation_report(self.analysis, self.regional)
        metrics = {item["id"]: item["value"] for item in report["metrics"]}
        self.assertEqual(metrics["datasets_overlap"], 1)
        self.assertEqual(metrics["datasets_outside"], 1)
        self.assertEqual(metrics["datasets_undocumented"], 1)
        finding = next(item for item in report["findings"] if item["id"] == "data_coverage")
        self.assertIn("does not prove", finding["text"]["en"])

    def test_proxy_statistics_remain_separate_and_in_source_units(self):
        report = build_analysis_interpretation_report(self.analysis, self.regional)
        self.assertEqual(len(report["proxy_series"]), 1)
        row = report["proxy_series"][0]
        self.assertEqual(row["proxy_id"], "SPELEOTHEM_DELTA18O")
        self.assertEqual(row["measurement_unit"], "permil")
        self.assertEqual(row["n"], 2)
        self.assertIn("not direct", report["findings"][2]["text"]["en"])

    def test_no_unvalidated_climate_reconstruction_or_regional_ranking_is_claimed(self):
        report = build_analysis_interpretation_report(self.analysis, self.regional)
        self.assertEqual(report["scientific_reconstruction_status"], "BLOCKED")
        self.assertEqual(report["regional_summary"]["comparison_allowed"], False)
        all_text = " ".join(
            item["text"]["en"] for item in report["conclusions"]
        ).lower()
        self.assertIn("cannot yet claim", all_text)
        self.assertNotIn("temperature was", all_text)

    def test_model_count_alone_does_not_make_scientific_status_validated(self):
        analysis = {
            **self.analysis,
            "calibration_validation": {
                "scientifically_calibrated_models": 2,
                "scientific_status": "VALIDATION_PENDING",
            },
        }
        report = build_analysis_interpretation_report(analysis, self.regional)
        self.assertEqual(report["scientific_reconstruction_status"], "BLOCKED")

    def test_explicit_validation_status_is_required_for_validated_label(self):
        analysis = {
            **self.analysis,
            "calibration_validation": {
                "scientifically_calibrated_models": 1,
                "scientific_status": "VALIDATED",
            },
        }
        report = build_analysis_interpretation_report(analysis, self.regional)
        self.assertEqual(report["scientific_reconstruction_status"], "VALIDATED")

    def test_invalid_or_missing_period_is_rejected(self):
        bad = {"data_analysis": {"requested_period_ce": {"start": 950, "end": 900}}}
        with self.assertRaises(ValueError):
            build_analysis_interpretation_report(bad, {})


if __name__ == "__main__":
    unittest.main()
