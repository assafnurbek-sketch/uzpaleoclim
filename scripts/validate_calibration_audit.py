#!/usr/bin/env python3
"""Validate phase-3 exploratory calibration evidence and scientific boundaries."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "calibration_registry.json"
REQUIRED_DATASET_FIELDS = {"id", "paths", "role", "status", "calibration_eligibility", "reasons"}
ALLOWED_STATUSES = {
    "NOT_ELIGIBLE",
    "POTENTIAL_OVERLAP_UNVERIFIED",
    "NO_MODERN_OVERLAP_ESTABLISHED",
    "INVENTORY_ONLY",
    "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
    "PUBLISHED_PROXY_DATA_AVAILABLE_FOR_PALEO_INTERPRETATION",
}
CRITICAL_DATASET_IDS = {
    "ERA5-LEGACY-DAILY",
    "ERA5-LOCAL-MASTER-LEGACY",
    "ERA5-LOCAL-SEASONAL-LEGACY",
    "ERA5-ANNUAL-MASTER-LEGACY",
    "ERA5-AXSIKENT-ANNUAL",
    "ERA5-QANQA-ANNUAL",
    "SPELEOTHEM-DELTA18O",
    "SPELEOTHEM-DELTA13C",
    "TREE-RING-KYRG",
    "TREE-RING-RAW-RWL-KYRG012-KYRG015",
    "TREE-RING-PAGES2K-V2-KYRG",
    "INSTRUMENTAL-STATION-OBSERVATIONS",
}
CRITICAL_CODE_FINDINGS = {"CAL-PY-001", "CAL-PY-002", "CAL-PY-003", "CAL-PY-004"}
REQUIRED_FUTURE_GROUPS = {"cave_monitoring", "archaeology_climate_series", "archaeology_proxy_series"}
REQUIRED_EXTERNAL_SOURCES = {"SISAL-MONV1", "GFZ-FOCUS-SITE-CENTRAL-ASIA"}


def validate_payload(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if payload.get("schema_version") != "1.0.0":
        errors.append("schema_version must be 1.0.0")
    if payload.get("base_branch") != "main" or not payload.get("base_commit"):
        errors.append("audit base branch and commit must be recorded")

    policy = payload.get("policy")
    if not isinstance(policy, dict):
        errors.append("policy must be an object")
        policy = {}
    if policy.get("calibration_performed") is not True:
        errors.append("policy.calibration_performed must be true for the exploratory tree-ring experiments")
    if policy.get("independent_validation_performed") is not True:
        errors.append("policy.independent_validation_performed must record chronological holdout evaluation")
    for key in ("source_data_modified", "result_data_modified"):
        if policy.get(key) is not False:
            errors.append(f"policy.{key} must be false; existing source/results must remain untouched")
    if policy.get("no_coefficients_replaced") is not True:
        errors.append("policy.no_coefficients_replaced must be true")
    if type(policy.get("scientifically_calibrated_models")) is not int or policy.get("scientifically_calibrated_models") != 0:
        errors.append("policy.scientifically_calibrated_models must be integer 0 until scientific review")
    if policy.get("no_synthetic_observations_created") is not True:
        errors.append("policy.no_synthetic_observations_created must be true")
    if policy.get("no_existing_results_overwritten") is not True:
        errors.append("policy.no_existing_results_overwritten must be true")
    if not policy.get("calibration_performed_scope") or not policy.get("independent_validation_scope"):
        errors.append("policy must distinguish exploratory fitting/holdout from scientific approval")

    datasets = payload.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        return errors + ["datasets must be a non-empty list"]
    ids: set[str] = set()
    for index, item in enumerate(datasets):
        prefix = f"datasets[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue
        missing = REQUIRED_DATASET_FIELDS - item.keys()
        if missing:
            errors.append(f"{prefix} missing fields: {sorted(missing)}")
            continue
        dataset_id = item.get("id")
        if not isinstance(dataset_id, str) or not dataset_id:
            errors.append(f"{prefix}.id must be non-empty text")
        elif dataset_id in ids:
            errors.append(f"duplicate dataset id: {dataset_id}")
        else:
            ids.add(dataset_id)
        if item.get("status") not in ALLOWED_STATUSES:
            errors.append(f"{prefix}.status is not recognized")
        if item.get("calibration_eligibility") != "BLOCKED":
            errors.append(f"{prefix} must remain BLOCKED until evidence review")
        if not isinstance(item.get("paths"), list):
            errors.append(f"{prefix}.paths must be a list")
        if not isinstance(item.get("reasons"), list) or not item["reasons"]:
            errors.append(f"{prefix}.reasons must be a non-empty list")

    missing_ids = CRITICAL_DATASET_IDS - ids
    if missing_ids:
        errors.append(f"critical dataset records missing: {sorted(missing_ids)}")

    findings = payload.get("code_path_findings")
    if not isinstance(findings, list):
        errors.append("code_path_findings must be a list")
        findings = []
    finding_ids = {item.get("id") for item in findings if isinstance(item, dict)}
    if CRITICAL_CODE_FINDINGS - finding_ids:
        errors.append(
            f"critical calibration code findings missing: {sorted(CRITICAL_CODE_FINDINGS - finding_ids)}"
        )
    for item in findings:
        if not isinstance(item, dict) or not item.get("path") or not item.get("finding") or not item.get("disposition"):
            errors.append("each code_path_finding requires id, path, finding and disposition")

    requirements = payload.get("minimum_requirements_before_calibration")
    if not isinstance(requirements, list) or len(requirements) < 6:
        errors.append("minimum calibration requirements must contain at least six controls")

    external = payload.get("external_research_sources")
    if not isinstance(external, list):
        errors.append("external_research_sources must be a list")
        external = []
    external_ids = {item.get("id") for item in external if isinstance(item, dict)}
    if REQUIRED_EXTERNAL_SOURCES - external_ids:
        errors.append(f"external research leads missing: {sorted(REQUIRED_EXTERNAL_SOURCES - external_ids)}")

    future = payload.get("future_data_requirements")
    if not isinstance(future, dict) or REQUIRED_FUTURE_GROUPS - future.keys():
        errors.append(f"future_data_requirements must include {sorted(REQUIRED_FUTURE_GROUPS)}")
    elif any(not isinstance(future[group], list) or not future[group] for group in REQUIRED_FUTURE_GROUPS):
        errors.append("each future data requirement group must be a non-empty list")

    for dataset_id in ("SPELEOTHEM-DELTA18O", "SPELEOTHEM-DELTA13C"):
        item = next((x for x in datasets if isinstance(x, dict) and x.get("id") == dataset_id), {})
        if not item.get("future_research_path"):
            errors.append(f"{dataset_id} must have an explicit future research path")
    for dataset_id in ("ERA5-AXSIKENT-ANNUAL", "ERA5-QANQA-ANNUAL"):
        item = next((x for x in datasets if isinstance(x, dict) and x.get("id") == dataset_id), {})
        if not item.get("future_rebuild"):
            errors.append(f"{dataset_id} must define a separate provenance-safe rebuild path")

    return errors


def validate_registry() -> list[str]:
    try:
        payload = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Cannot read calibration registry: {exc}"]
    return validate_payload(payload)


def main() -> int:
    errors = validate_registry()
    if errors:
        print("\n".join(errors))
        return 1
    payload = json.loads(REGISTRY.read_text(encoding="utf-8"))
    print(
        f"Phase-3 audit valid: {len(payload['datasets'])} dataset records, "
        f"{len(payload['code_path_findings'])} legacy code findings; exploratory fits recorded, "
        "scientifically calibrated models=0."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
