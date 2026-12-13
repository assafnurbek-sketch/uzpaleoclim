"""Tests for the Case 14–16 read-only scientific validation integrator."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.run_case14_16_scientific_validation import (
    build_report,
    render_markdown,
    write_report,
)


def write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def fixture(root: Path) -> None:
    write(root / "phase3/calibration_results.json", {
        "models": [{"status": "NO_HOLDOUT_SKILL"}, {"status": "PROVISIONAL_HOLDOUT_SKILL"}],
        "calibration_period": [1959, 1980],
        "primary_validation_period": [1981, 2005],
        "scientifically_validated_model_count": 0,
    })
    write(root / "phase3/pages2k_calibration_results.json", {
        "proxy_record_count": 2,
        "model_count": 4,
        "scientifically_validated_model_count": 0,
        "provisional_holdout_skill_models": [],
        "weak_non_robust_models": [{"status": "WEAK_HOLDOUT_SIGNAL_NOT_ROBUST"}],
    })
    write(root / "phase4/phase4_independent_backtest.json", {
        "status": "EXPERIMENTAL_BACKTEST_COMPLETE",
        "scientifically_validated_model_count": 0,
        "model_reports": [{"chronological_blocked": {"folds": [
            {"metrics": {"skill_score_vs_training_climatology": 0.2}},
            {"metrics": {"skill_score_vs_training_climatology": -0.1}},
        ]}}],
        "excluded_proxy_families": [{"proxy_family": "speleothem", "status": "NOT_ESTIMABLE"}],
        "leave_one_site_out": {"status": "ASSESSED", "raw_rwl_results": [], "pages2k_results": []},
        "leave_one_proxy_out": {"status": "NOT_ESTIMABLE", "eligible_grid_groups": 0, "results": []},
    })
    write(root / "phase6/phase6-chronology-uncertainty.json", {
        "status": "PARTIAL_EVIDENCE",
        "summary": {"coverage_fraction": 0.1},
        "bayesian_hierarchical_readiness": {
            "SPELEOTHEM_D18O": {"status": "BLOCKED", "blockers": ["no age covariance"]},
        },
    })
    write(root / "phase7/phase7_ppe_suite.json", [
        {"interval_coverage_90": 0.4, "provenance": "SYNTHETIC/MODELLED"},
        {"interval_coverage_90": 0.5, "provenance": "SYNTHETIC/MODELLED"},
    ])


class Case1416IntegrationTests(unittest.TestCase):
    def test_report_fails_closed_and_keeps_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            report = build_report(root)
            self.assertEqual(report["scientific_release_status"], "BLOCKED")
            self.assertEqual(report["scientifically_validated_model_count"], 0)
            self.assertEqual(report["case15_independent_validation"]["chronological_fold_count"], 2)
            self.assertEqual(report["case15_independent_validation"]["folds_with_positive_climatology_skill"], 1)
            self.assertEqual(report["case16_uncertainty_and_pseudoproxy"]["pseudoproxy_provenance"], "SYNTHETIC/MODELLED")
            self.assertEqual(report["case16_uncertainty_and_pseudoproxy"]["pseudoproxy_scenarios_meeting_nominal_90pct_coverage"], 0)

    def test_output_bundle_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            report = build_report(root)
            output = root / "out"
            write_report(report, output)
            saved = json.loads((output / "case14_16_integrated_validation.json").read_text())
            self.assertEqual(saved["scientific_release_status"], "BLOCKED")
            self.assertIn("Case 16", render_markdown(report))
            self.assertTrue((output / "sha256_manifest.json").is_file())

    def test_missing_artifact_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(FileNotFoundError, "Required Case 14–16 input"):
                build_report(Path(directory))


if __name__ == "__main__":
    unittest.main()
