#!/usr/bin/env python3
"""Validate the completeness and integrity of the phase-2 formula registry."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "formula_registry.json"
REQUIRED = {
    "id", "file", "symbol", "expression", "units",
    "status", "execution_policy", "finding",
}
ALLOWED_POLICIES = {
    "BLOCK_FROM_SCIENTIFIC_CLAIMS",
    "BLOCK_AS_PHYSICAL_PROJECTION",
    "BLOCK_AS_SCIENTIFIC_FORECAST",
    "BLOCK_AS_VALIDATION_EVIDENCE",
    "BLOCK_AS_SITE_CALIBRATION",
    "BLOCK_FROM_SCIENTIFIC_FORECAST",
    "BLOCK_FROM_SCIENTIFIC_USE",
    "EXPLORATORY_ONLY",
    "NEVER_SCIENTIFIC_INPUT",
    "RETROSPECTIVE_ONLY_IF_LABELLED",
    "RESTRICTED",
    "ALLOWED_FOR_VALIDATION_ONLY",
    "ALLOWED_FOR_BASELINE_ONLY",
}


def validate_registry() -> list[str]:
    errors: list[str] = []
    try:
        payload = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Cannot read formula registry: {exc}"]

    if payload.get("schema_version") != "1.1.0":
        errors.append("schema_version must be 1.1.0")
    if payload.get("base_branch") != "main" or not payload.get("base_commit"):
        errors.append("audit base branch and commit must be recorded")
    formulas = payload.get("formulas")
    if not isinstance(formulas, list) or not formulas:
        return errors + ["formulas must be a non-empty list"]
    if payload.get("formula_count") != len(formulas):
        errors.append("formula_count does not match formulas length")
    inventory_note = payload.get("policy", {}).get("formula_inventory_note")
    inventory_total = (
        re.search(r"\btotal\s+(\d+)\b", inventory_note, flags=re.IGNORECASE)
        if isinstance(inventory_note, str) else None
    )
    if inventory_total is None or int(inventory_total.group(1)) != len(formulas):
        errors.append("formula_inventory_note total does not match formulas length")
    breakdown = payload.get("policy", {})
    breakdown_keys = (
        "phase2_formula_method_families",
        "phase3_phase4_method_extensions",
        "later_method_extensions",
    )
    breakdown_values = [breakdown.get(key) for key in breakdown_keys]
    if any(type(value) is not int or value < 0 for value in breakdown_values):
        errors.append("formula inventory breakdown values must be non-negative integers")
    elif sum(breakdown_values) != len(formulas):
        errors.append("formula inventory breakdown does not match formulas length")

    modes = payload.get("calculation_modes")
    expected_modes = {"data_analysis", "exploratory_reconstruction", "scientific_reconstruction"}
    if not isinstance(modes, dict) or set(modes) != expected_modes:
        errors.append("calculation_modes must define exactly the three supported modes")

    ids: set[str] = set()
    for index, formula in enumerate(formulas):
        prefix = f"formulas[{index}]"
        if not isinstance(formula, dict):
            errors.append(f"{prefix} must be an object")
            continue
        missing = REQUIRED - formula.keys()
        if missing:
            errors.append(f"{prefix} missing fields: {sorted(missing)}")
        formula_id = formula.get("id")
        if not isinstance(formula_id, str) or not formula_id:
            errors.append(f"{prefix}.id must be a non-empty string")
        elif formula_id in ids:
            errors.append(f"duplicate formula id: {formula_id}")
        else:
            ids.add(formula_id)
        if formula.get("execution_policy") not in ALLOWED_POLICIES:
            errors.append(f"{prefix}.execution_policy is not recognized")
        for field in ("file", "symbol", "expression", "units", "status", "finding"):
            if not isinstance(formula.get(field), str) or not formula[field].strip():
                errors.append(f"{prefix}.{field} must be non-empty text")
        permissions = formula.get("mode_permissions")
        if not isinstance(permissions, dict) or set(permissions) != expected_modes:
            errors.append(f"{prefix}.mode_permissions must define exactly the three supported modes")
        else:
            if permissions.get("data_analysis") != "DIAGNOSTICS_ONLY":
                errors.append(f"{prefix}.data_analysis must be diagnostics-only")
            exploratory_permission = permissions.get("exploratory_reconstruction")
            if exploratory_permission not in {"ALLOW_LABELLED", "BLOCKED"}:
                errors.append(f"{prefix}.exploratory_reconstruction permission is invalid")
            if exploratory_permission == "ALLOW_LABELLED":
                conditions = formula.get("exploratory_conditions")
                if not isinstance(conditions, list) or not conditions or any(
                    not isinstance(item, str) or not item.strip() for item in conditions
                ):
                    errors.append(f"{prefix}.exploratory_conditions must explain every allowed exploratory use")
            scientific_permission = permissions.get("scientific_reconstruction")
            if scientific_permission not in {"BLOCKED_PENDING_EVIDENCE", "ALLOW_SCIENTIFIC"}:
                errors.append(f"{prefix}.scientific_reconstruction permission is invalid")
            if scientific_permission == "ALLOW_SCIENTIFIC":
                if formula.get("status") != "SCIENTIFICALLY_VERIFIED":
                    errors.append(f"{prefix} cannot allow scientific reconstruction without verified status")
                if formula.get("case2_gate") != "APPROVED_AFTER_INDEPENDENT_REVIEW":
                    errors.append(f"{prefix} scientific permission requires independent approval")
                if not isinstance(formula.get("scientific_review_evidence"), list) or not formula["scientific_review_evidence"]:
                    errors.append(f"{prefix} scientific permission requires review evidence")

        requirements = formula.get("case2_requirements")
        if (
            not isinstance(requirements, list)
            or len(requirements) < 2
            or any(not isinstance(item, str) or not item.strip() for item in requirements)
        ):
            errors.append(f"{prefix}.case2_requirements must contain at least two explicit evidence requirements")
        if formula.get("case2_gate") not in {
            "PENDING_EVIDENCE_AND_INDEPENDENT_REVIEW",
            "APPROVED_AFTER_INDEPENDENT_REVIEW",
        }:
            errors.append(f"{prefix}.case2_gate has an unknown state")
        if (
            formula.get("case2_gate") == "APPROVED_AFTER_INDEPENDENT_REVIEW"
            and formula.get("status") != "SCIENTIFICALLY_VERIFIED"
        ):
            errors.append(f"{prefix} cannot be independently approved without verified status")

    critical = {
        "ISO-003", "TR-002", "HYD-002", "CAL-001",
        "GHG-003", "SCEN-001", "AGRO-003",
        "TR-004", "TR-005", "CAL-005", "VAL-001", "VAL-002",
        "MET-003", "MET-004", "GEO-001",
    }
    missing_critical = critical - ids
    if missing_critical:
        errors.append(f"critical audit records missing: {sorted(missing_critical)}")

    if payload.get("policy", {}).get("no_coefficients_replaced") is not True:
        errors.append("registry must state that no coefficients were replaced")
    if payload.get("policy", {}).get("no_source_data_modified") is not True:
        errors.append("registry must state that source data were not modified")
    return errors


def main() -> int:
    errors = validate_registry()
    if errors:
        print("\n".join(errors))
        return 1
    payload = json.loads(REGISTRY.read_text(encoding="utf-8"))
    print(
        f"Formula registry valid: {len(payload['formulas'])} records; "
        "critical unsupported formula families are registered."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
