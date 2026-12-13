from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.run_case8_final_integration import REQUIRED_FILES, build_report, render_markdown


class Case8FinalIntegrationTests(unittest.TestCase):
    def _repository(self, root: Path) -> None:
        for relative in REQUIRED_FILES:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("integration fixture\n", encoding="utf-8")

        formulas = [
            {
                "id": f"FORMULA-{index:03d}",
                "status": "NOT_VERIFIED",
                "case2_gate": "PENDING_EVIDENCE_AND_INDEPENDENT_REVIEW",
                "mode_permissions": {"scientific_reconstruction": "BLOCKED_PENDING_EVIDENCE"},
            }
            for index in range(48)
        ]
        (root / "data/formula_registry.json").write_text(
            json.dumps({"formula_count": 48, "formulas": formulas}),
            encoding="utf-8",
        )
        (root / "data/dataset_registry.json").write_text(
            json.dumps({"datasets": [{"id": "DATASET-1"}]}),
            encoding="utf-8",
        )
        (root / "data/calibration_registry.json").write_text(
            json.dumps({"policy": {"scientifically_calibrated_models": 0}}),
            encoding="utf-8",
        )
        (root / "data/oasis_comparison_registry.json").write_text(
            json.dumps({"comparison_units": [{"id": "fergana_valley"}, {"id": "tashkent_oasis"}]}),
            encoding="utf-8",
        )
        (root / "uzpac/science/calculation_modes.py").write_text(
            'EXECUTION = "NOT_CONNECTED"\nPOLICY = {"execution_allowed": False}\n',
            encoding="utf-8",
        )
        (root / "uzpac/api/calculation_readiness.py").write_text(
            "inputs_verified is server-controlled\n",
            encoding="utf-8",
        )
        (root / "docs/phase8_archaeological_evidence_inventory_2026-12-12.md").write_text(
            "Axsikent and Qanqa: NOT PRESENT in repository inventory\n",
            encoding="utf-8",
        )
        (root / ".github/workflows/scientific-validation.yml").write_text(
            "python -m unittest discover -s tests -v\n"
            "phase7_pseudoproxy_experiments.py\n"
            "actions/upload-artifact@v4\n",
            encoding="utf-8",
        )

    def test_builds_merge_review_report_without_scientific_approval(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._repository(root)
            report = build_report(
                root,
                commit_sha="abc123",
                branch="case8/test",
                run_id="123",
            )

        self.assertEqual(report["status"], "PASS_WITH_DECLARED_LIMITATIONS")
        self.assertEqual(report["merge_readiness"], "READY_FOR_REVIEW_PENDING_GITHUB_ACTIONS_AND_HUMAN_REVIEW")
        self.assertEqual(report["scientific_release_status"], "BLOCKED_PENDING_INDEPENDENT_VALIDATION")
        self.assertEqual(report["summary"]["formula_records"], 48)
        self.assertEqual(report["summary"]["scientifically_calibrated_models"], 0)
        self.assertEqual(report["summary"]["regional_comparison_units"], 2)
        self.assertEqual(report["source_commit"], "abc123")
        self.assertTrue(report["source_sha256"])
        self.assertIn("Axsikent and Qanqa", render_markdown(report))

    def test_scientific_approval_requires_explicit_reviewed_decision_update(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._repository(root)
            path = root / "data/formula_registry.json"
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["formulas"][0]["status"] = "SCIENTIFICALLY_VERIFIED"
            path.write_text(json.dumps(payload), encoding="utf-8")
            report = build_report(root)

        self.assertEqual(report["status"], "FAILED")
        self.assertTrue(any("scientific approvals" in error for error in report["errors"]))

    def test_missing_component_blocks_merge_readiness(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._repository(root)
            (root / "provenance_runtime.py").unlink()
            report = build_report(root)

        self.assertEqual(report["merge_readiness"], "NOT_READY")
        self.assertTrue(any("provenance_runtime.py" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
