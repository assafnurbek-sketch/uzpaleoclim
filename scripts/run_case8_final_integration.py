#!/usr/bin/env python3
"""Build a deterministic, read-only Case 8 integration and merge-readiness report.

This consolidates repository evidence; it does not execute paleoclimate formulas,
approve scientific models, rewrite source data, or deploy the application.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any


REQUIRED_FILES = (
    "data/formula_registry.json",
    "data/dataset_registry.json",
    "data/calibration_registry.json",
    "data/oasis_comparison_registry.json",
    "schemas/archaeobotanical_sample.schema.json",
    "uzpac/science/calculation_modes.py",
    "uzpac/api/calculation_readiness.py",
    "uzpac/science/ml_benchmark.py",
    "uzpac/science/independent_backtest.py",
    "uzpac/science/chronology_uncertainty.py",
    "provenance_runtime.py",
    "scripts/validate_formula_registry.py",
    "scripts/validate_calibration_audit.py",
    "scripts/validate_oasis_comparison_registry.py",
    "docs/case7_formula_registry_and_calculation_blocks_2026-12-13.md",
    "docs/phase8_archaeological_evidence_inventory_2026-12-12.md",
    "docs/a1-a9-implementation-plan.md",
    ".github/workflows/scientific-validation.yml",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_json(root: Path, relative: str, errors: list[str]) -> dict[str, Any] | None:
    path = root / relative
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{relative}: cannot read valid JSON ({exc})")
        return None
    if not isinstance(value, dict):
        errors.append(f"{relative}: root must be a JSON object")
        return None
    return value


def _git_value(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip()


def build_report(
    root: Path,
    *,
    commit_sha: str | None = None,
    branch: str | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Inspect repository integration contracts without modifying project inputs."""
    root = root.resolve()
    errors: list[str] = []
    missing = [item for item in REQUIRED_FILES if not (root / item).is_file()]
    if missing:
        errors.extend(f"Required integration component is missing: {item}" for item in missing)

    formula = _read_json(root, "data/formula_registry.json", errors)
    datasets = _read_json(root, "data/dataset_registry.json", errors)
    calibration = _read_json(root, "data/calibration_registry.json", errors)
    comparison = _read_json(root, "data/oasis_comparison_registry.json", errors)

    formula_records = formula.get("formulas", []) if formula else []
    formula_count = len(formula_records) if isinstance(formula_records, list) else 0
    if not isinstance(formula_records, list) or not formula_records:
        errors.append("Formula registry must contain a non-empty formulas list.")
    if formula and formula.get("formula_count") != formula_count:
        errors.append("Formula registry formula_count does not match formulas length.")
    if formula and formula_count != 48:
        errors.append(f"Case 7 baseline expects 48 formula records; found {formula_count}.")
    formula_ids = [
        item.get("id") for item in formula_records if isinstance(item, dict)
    ]
    if len(formula_ids) != len(set(formula_ids)):
        errors.append("Formula registry contains duplicate or unhashable formula IDs.")

    scientifically_approved = []
    for item in formula_records:
        if not isinstance(item, dict):
            continue
        permissions = item.get("mode_permissions", {})
        if (
            item.get("status") == "SCIENTIFICALLY_VERIFIED"
            or item.get("case2_gate") == "APPROVED_AFTER_INDEPENDENT_REVIEW"
            or (
                isinstance(permissions, dict)
                and permissions.get("scientific_reconstruction") == "ALLOW_SCIENTIFIC"
            )
        ):
            scientifically_approved.append(item.get("id", "UNKNOWN"))
    if scientifically_approved:
        errors.append(
            "Case 8 baseline expects no scientific approvals without a reviewed "
            f"decision update; found {scientifically_approved}."
        )

    dataset_records = datasets.get("datasets", []) if datasets else []
    if not isinstance(dataset_records, list) or not dataset_records:
        errors.append("Dataset registry must contain a non-empty datasets list.")

    calibration_policy = calibration.get("policy", {}) if calibration else {}
    calibrated_models = calibration_policy.get("scientifically_calibrated_models")
    if type(calibrated_models) is not int or calibrated_models != 0:
        errors.append(
            "Current accepted scientific state requires scientifically_calibrated_models=0."
        )

    comparison_units = comparison.get("comparison_units", []) if comparison else []
    if not isinstance(comparison_units, list) or len(comparison_units) != 2:
        errors.append("Oasis comparison registry must retain the two declared comparison units.")

    mode_source = root / "uzpac/science/calculation_modes.py"
    mode_text = mode_source.read_text(encoding="utf-8") if mode_source.is_file() else ""
    readiness_source = root / "uzpac/api/calculation_readiness.py"
    readiness_text = readiness_source.read_text(encoding="utf-8") if readiness_source.is_file() else ""
    if '"NOT_CONNECTED"' not in mode_text or '"execution_allowed": False' not in mode_text:
        errors.append("Calculation-mode policy no longer proves fail-closed, disconnected execution.")
    if "inputs_verified is server-controlled" not in readiness_text:
        errors.append("Calculation readiness no longer contains the server-owned input-verification guard.")

    archaeology_path = root / "docs/phase8_archaeological_evidence_inventory_2026-12-12.md"
    archaeology_text = archaeology_path.read_text(encoding="utf-8") if archaeology_path.is_file() else ""
    if "Axsikent and Qanqa" not in archaeology_text or "NOT PRESENT in repository inventory" not in archaeology_text:
        errors.append("Archaeological evidence boundary for Axsikent/Qanqa is missing from Phase 8 documentation.")

    workflow_path = root / ".github/workflows/scientific-validation.yml"
    workflow_text = workflow_path.read_text(encoding="utf-8") if workflow_path.is_file() else ""
    workflow_requirements = {
        "full unit/regression suite": "python -m unittest discover -s tests -v",
        "reproducible pseudoproxy suite": "phase7_pseudoproxy_experiments.py",
        "retained CI artifacts": "actions/upload-artifact@v4",
    }
    for label, token in workflow_requirements.items():
        if token not in workflow_text:
            errors.append(f"Scientific validation workflow is missing {label}.")

    manifest = {
        relative: _sha256(root / relative)
        for relative in REQUIRED_FILES
        if (root / relative).is_file()
    }
    commit_sha = commit_sha or os.environ.get("GITHUB_SHA") or _git_value(root, "rev-parse", "HEAD")
    branch = branch or os.environ.get("GITHUB_REF_NAME") or _git_value(root, "branch", "--show-current")
    run_id = run_id or os.environ.get("GITHUB_RUN_ID")

    checks = [
        {
            "id": "repository_components",
            "status": "PASS" if not missing else "FAIL",
            "detail": f"{len(REQUIRED_FILES) - len(missing)}/{len(REQUIRED_FILES)} required integration components present.",
        },
        {
            "id": "formula_registry",
            "status": "PASS" if formula and formula_count == 48 and not scientifically_approved else "FAIL",
            "detail": f"{formula_count} formula records; {len(scientifically_approved)} scientifically approved.",
        },
        {
            "id": "dataset_and_calibration",
            "status": "PASS" if datasets and dataset_records and calibrated_models == 0 else "FAIL",
            "detail": f"{len(dataset_records) if isinstance(dataset_records, list) else 0} registered datasets; scientifically calibrated models={calibrated_models}.",
        },
        {
            "id": "calculation_execution_safety",
            "status": "PASS" if '"NOT_CONNECTED"' in mode_text and '"execution_allowed": False' in mode_text and "inputs_verified is server-controlled" in readiness_text else "FAIL",
            "detail": "Readiness diagnostics only; scientific execution remains disabled and input verification is server-owned.",
        },
        {
            "id": "regional_comparison",
            "status": "EVIDENCE_INVENTORY_ONLY" if len(comparison_units) == 2 else "FAIL",
            "detail": "Two comparison units are registered; authoritative boundaries, site membership and common time window remain unresolved.",
        },
        {
            "id": "archaeological_evidence",
            "status": "INVENTORY_ONLY" if archaeology_text else "FAIL",
            "detail": "Axsikent/Qanqa archaeobotanical sample-level evidence is not present in the repository inventory; no finds are inferred or fabricated.",
        },
        {
            "id": "runtime_provenance",
            "status": "PARTIAL",
            "detail": "Run-manifest/provenance foundations exist, but one unified manifest across every API request, adapter, comparison and cache is not complete.",
        },
        {
            "id": "deployment_smoke_test",
            "status": "NOT_RUN",
            "detail": "No deployment or production smoke test is performed by this merge-preparation task.",
        },
    ]
    status = "FAILED" if errors else "PASS_WITH_DECLARED_LIMITATIONS"
    return {
        "schema_version": "1.0.0",
        "case": "8",
        "title": "UzPaC final integration and merge-readiness",
        "repository": "assafnurbek-sketch/uzpaleoclim",
        "source_commit": commit_sha,
        "source_branch": branch,
        "workflow_run_id": run_id,
        "status": status,
        "merge_readiness": "NOT_READY" if errors else "READY_FOR_REVIEW_PENDING_GITHUB_ACTIONS_AND_HUMAN_REVIEW",
        "scientific_release_status": "BLOCKED_PENDING_INDEPENDENT_VALIDATION",
        "deployment_status": "NOT_RUN_BY_DESIGN",
        "summary": {
            "formula_records": formula_count,
            "dataset_records": len(dataset_records) if isinstance(dataset_records, list) else 0,
            "scientifically_calibrated_models": calibrated_models,
            "scientifically_approved_formulas": len(scientifically_approved),
            "regional_comparison_units": len(comparison_units),
        },
        "checks": checks,
        "errors": errors,
        "source_sha256": manifest,
        "limitations": [
            "Software integration and successful CI do not establish scientific validity.",
            "No formula, coefficient, proxy chronology or source dataset is scientifically promoted by Case 8.",
            "Exploratory ML and pseudoproxy experiments remain method/software evidence, not validated ancient climate observations.",
            "Regional comparisons remain evidence-inventory work until historical geometry, site membership and common periods are verified.",
            "Axsikent and Qanqa archaeobotanical sample-level datasets are not present in the repository inventory.",
            "Runtime provenance is not yet unified across every API request, external adapter, comparison and cache.",
            "Deployment smoke testing and production release are outside this PR.",
        ],
        "source_manifest_scope": "SHA-256 of required integration contracts and evidence documents; no source files are modified.",
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# UzPaC Case 8 — final integration and merge-readiness",
        "",
        f"Status: {report['status']}  ",
        f"Merge readiness: {report['merge_readiness']}  ",
        f"Scientific release: {report['scientific_release_status']}  ",
        f"Deployment: {report['deployment_status']}",
        "",
        "## Repository snapshot",
        "",
        f"- Repository: {report['repository']}",
        f"- Source commit: {report['source_commit'] or 'NOT_AVAILABLE'}",
        f"- Source branch: {report['source_branch'] or 'NOT_AVAILABLE'}",
        f"- Workflow run ID: {report['workflow_run_id'] or 'NOT_AVAILABLE'}",
        f"- Formula records: {summary['formula_records']}",
        f"- Dataset records: {summary['dataset_records']}",
        f"- Scientifically calibrated models: {summary['scientifically_calibrated_models']}",
        f"- Scientifically approved formulas: {summary['scientifically_approved_formulas']}",
        f"- Regional comparison units: {summary['regional_comparison_units']}",
        "",
        "## Integration checks",
        "",
        "| Area | Status | Evidence / limitation |",
        "|---|---|---|",
    ]
    for item in report["checks"]:
        detail = item["detail"].replace("|", "\\|")
        lines.append(f"| {item['id']} | {item['status']} | {detail} |")
    lines.extend(["", "## Explicit limitations", ""])
    lines.extend(f"- {item}" for item in report["limitations"])
    if report["errors"]:
        lines.extend(["", "## Blocking errors", ""])
        lines.extend(f"- {item}" for item in report["errors"])
    lines.extend([
        "",
        "## Reproducibility manifest",
        "",
        "SHA-256 values identify the source contracts and evidence documents used for this integration snapshot.",
        "",
    ])
    lines.extend(f"- {path} — {digest}" for path, digest in sorted(report["source_sha256"].items()))
    lines.extend([
        "",
        "The report is deterministic for the same repository content and supplied Git metadata. Generated reports are written outside the source tree by CI; original data and result files are not changed.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    report = build_report(args.repo_root)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "case8_integration_manifest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (args.output_dir / "case8_integration_report.md").write_text(
        render_markdown(report),
        encoding="utf-8",
    )
    print(
        f"Case 8 integration: {report['status']}; "
        f"merge readiness: {report['merge_readiness']}; "
        f"scientific release: {report['scientific_release_status']}"
    )
    if report["errors"]:
        print("\n".join(report["errors"]))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
