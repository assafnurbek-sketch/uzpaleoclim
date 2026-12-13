import json
import tempfile
import unittest
from pathlib import Path

from scripts.run_case2_pipeline import build_report, render_markdown


class Case2PipelineReportTests(unittest.TestCase):
    def test_missing_empirical_evidence_keeps_reconstruction_blocked(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "artifacts"
            output.mkdir()
            (root / "data").mkdir()
            (root / "data" / "dataset_registry.json").write_text(
                json.dumps({"datasets": []}), encoding="utf-8"
            )
            (root / "data" / "calibration_registry.json").write_text(
                json.dumps({"policy": {"scientifically_calibrated_models": 0}}),
                encoding="utf-8",
            )
            (root / "data" / "formula_registry.json").write_text(
                json.dumps({"formulas": [{"id": "ISO-001", "status": "BLOCKED"}]}),
                encoding="utf-8",
            )
            (root / "data" / "uzb_archaeological_sites.json").write_text(
                json.dumps([{
                    "site_id": "uzpac_site_001",
                    "classification_status": "needs_review",
                    "region_id": None,
                }]),
                encoding="utf-8",
            )
            (root / "data" / "archaeological_regions.json").write_text(
                json.dumps({"regions": [{"id": "fergana_valley"}]}),
                encoding="utf-8",
            )
            (output / "phase3").mkdir()
            (output / "phase4").mkdir()
            (output / "phase6").mkdir()
            (output / "phase7").mkdir()
            (output / "phase3" / "calibration_results.json").write_text(
                json.dumps({"models": []}), encoding="utf-8"
            )
            (output / "phase3" / "pages2k_calibration_results.json").write_text(
                json.dumps({
                    "proxy_record_count": 0,
                    "model_count": 0,
                    "scientifically_validated_model_count": 0,
                    "provisional_holdout_skill_models": [],
                    "weak_non_robust_models": [],
                }), encoding="utf-8"
            )
            (output / "phase4" / "phase4_independent_backtest.json").write_text(
                json.dumps({
                    "status": "EXPERIMENTAL_BACKTEST_COMPLETE",
                    "model_reports": [],
                    "scientifically_validated_model_count": 0,
                    "leave_one_site_out": {"status": "NOT_ESTIMABLE"},
                    "leave_one_proxy_out": {"status": "NOT_ESTIMABLE"},
                    "excluded_proxy_families": [],
                }), encoding="utf-8"
            )
            (output / "phase6" / "phase6_chronology_uncertainty.json").write_text(
                json.dumps({"summary": {}, "bayesian_hierarchical_readiness": {}}),
                encoding="utf-8",
            )
            report = build_report(root, output, [])
            self.assertEqual(
                report["monument_and_oasis_comparison"]["status"],
                "BLOCKED_FOR_PALEOCLIMATE_OUTPUT",
            )
            self.assertFalse(
                report["monument_and_oasis_comparison"]["scientific_reconstruction_allowed"]
            )
            self.assertEqual(
                report["global_scientific_gate"]["scientifically_validated_models"], 0
            )
            self.assertEqual(
                report["speleothem_calibration"]["status"], "NOT_ESTIMABLE"
            )
            self.assertTrue(report["global_scientific_gate"]["no_synthetic_observations_created"])

    def test_sisal_v82_has_no_site_match_for_repository_caves(self):
        from scripts.audit_sisal_monitoring_match import audit

        report = audit()
        self.assertEqual(report["site_metadata_rows"], 75)
        self.assertEqual(len(report["results"]), 2)
        for result in report["results"]:
            with self.subTest(site=result["proxy_site_id"]):
                self.assertEqual(result["status"], "NO_EXACT_MONITORING_SITE_MATCH")
                self.assertEqual(result["matched_site_ids"], [])
                self.assertGreater(result["nearest_sisal_site"]["distance_km"], 1000)

    def test_ghcnd_daily_parser_preserves_raw_units_and_flags(self):
        import tempfile
        from pathlib import Path
        from scripts.fetch_ghcnd_near_archaeological_sites import parse_dly

        first_day = "00123   "
        missing_days = "-9999   " * 30
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "station.dly"
            path.write_text(
                "USC00000001" + "1950" + "01" + "TMAX" + first_day + missing_days + "\\n",
                encoding="ascii",
            )
            rows = parse_dly(path, "USC00000001")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["date"], "1950-01-01")
        self.assertEqual(rows[0]["value_raw"], 123)
        self.assertEqual(rows[0]["unit_scale"], "tenths_C")
        self.assertTrue(rows[0]["quality_pass"])

    def test_report_explains_synthetic_benchmark_limit(self):
        report = {
            "overall_status": "PIPELINE_COMPLETED_WITH_SCIENTIFIC_BLOCKERS",
            "generated_at_utc": "2026-12-13T00:00:00+00:00",
            "era5_site_acquisition": {"status": "ACQUIRED_WITH_PROVENANCE", "manifest": {"row_count": 1, "sites": [{}]}},
            "tree_ring_calibration": {
                "raw_rwl_models": 4, "raw_rwl_status_counts": {},
                "pages2k_proxy_records": 13, "pages2k_models": 26,
                "pages2k_status_counts": {}, "status": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
            },
            "speleothem_calibration": {"status": "NOT_ESTIMABLE", "reason": "No matched monitoring."},
            "archaeobotanical_integration": {"status": "CONTEXTUAL_EVIDENCE_ONLY", "reason": "Context data required."},
            "chronology_uncertainty": {},
            "chronology_bayesian_readiness": {},
            "independent_backtest": {
                "status": "EXPERIMENTAL_BACKTEST_COMPLETE", "model_report_count": 10,
                "loso_status": "ASSESSED", "lopo_status": "NOT_ESTIMABLE",
                "scientifically_validated_model_count": 0,
            },
            "monument_and_oasis_comparison": {
                "status": "BLOCKED_FOR_PALEOCLIMATE_OUTPUT", "site_count": 220,
                "region_count": 8, "classification_status_counts": {},
            },
            "pseudoproxy_experiments": {
                "status": "SYNTHETIC_METHOD_BENCHMARK_ONLY", "outputs": [],
                "warning": "Not empirical validation.",
            },
            "source_manifest": {},
            "formula_registry": {"formula_count": 48, "scientifically_verified_count": 0},
        }
        markdown = render_markdown(report)
        self.assertIn("Synthetic/modelled truth tests software behaviour", markdown)
        self.assertIn("BLOCKED_FOR_PALEOCLIMATE_OUTPUT", markdown)
        self.assertIn("not station observations", markdown)


if __name__ == "__main__":
    unittest.main()
