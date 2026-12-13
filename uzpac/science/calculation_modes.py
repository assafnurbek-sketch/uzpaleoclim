"""Policy assessment for the three user-visible UzPaC calculation modes.

This module assesses readiness only. It does not execute proxy transformations,
calibration, ML, or climate reconstruction.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from uzpac.science.formula_policy import REGISTRY_PATH


SUPPORTED_MODES = {
    "data_analysis",
    "exploratory_reconstruction",
    "scientific_reconstruction",
}


class CalculationModeError(RuntimeError):
    """Raised when a calculation-mode request cannot be assessed safely."""


def _load_registry(registry_path: str | Path) -> tuple[dict, dict[str, dict]]:
    path = Path(registry_path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CalculationModeError(f"Formula registry unavailable or invalid: {path}") from exc

    records = payload.get("formulas")
    if (
        payload.get("schema_version") != "1.1.0"
        or not isinstance(records, list)
        or not records
        or payload.get("formula_count") != len(records)
    ):
        raise CalculationModeError("Formula registry schema or formula count is invalid.")

    by_id: dict[str, dict] = {}
    for record in records:
        if not isinstance(record, dict):
            raise CalculationModeError("Formula registry contains a non-object record.")
        formula_id = record.get("id")
        if not isinstance(formula_id, str) or not formula_id.strip() or formula_id in by_id:
            raise CalculationModeError("Formula registry contains a missing or duplicate formula ID.")
        permissions = record.get("mode_permissions")
        if not isinstance(permissions, dict) or set(permissions) != SUPPORTED_MODES:
            raise CalculationModeError(f"{formula_id} has incomplete calculation-mode permissions.")
        by_id[formula_id] = record

    modes = payload.get("calculation_modes")
    if not isinstance(modes, dict) or set(modes) != SUPPORTED_MODES:
        raise CalculationModeError("Formula registry does not define the three supported calculation modes.")
    return payload, by_id


def assess_calculation_mode(
    mode: str,
    formula_ids: Iterable[str] = (),
    *,
    explicit_opt_in: bool = False,
    inputs_verified: bool = False,
    registry_path: str | Path = REGISTRY_PATH,
) -> dict:
    """Return policy and readiness diagnostics without executing any calculation.

    `inputs_verified` must only be true after the caller has independently checked
    source provenance, dataset integrity, coverage, and applicable uncertainty.
    """
    if mode not in SUPPORTED_MODES:
        raise CalculationModeError(f"Unsupported calculation mode: {mode}")
    if type(explicit_opt_in) is not bool or type(inputs_verified) is not bool:
        raise CalculationModeError("explicit_opt_in and inputs_verified must be boolean values.")

    payload, by_id = _load_registry(registry_path)
    if isinstance(formula_ids, str):
        raise CalculationModeError("Formula IDs must be supplied as a sequence, not a string.")
    requested = tuple(dict.fromkeys(str(item).strip() for item in formula_ids))
    if any(not item for item in requested):
        raise CalculationModeError("Formula IDs must be non-empty strings.")

    blockers: list[str] = []
    diagnostics: list[dict] = []
    for formula_id in requested:
        record = by_id.get(formula_id)
        if record is None:
            blockers.append(f"{formula_id}: formula is not registered.")
            diagnostics.append({"id": formula_id, "status": "UNREGISTERED", "permission": "BLOCKED"})
            continue
        permission = record["mode_permissions"][mode]
        diagnostics.append({
            "id": formula_id,
            "symbol": record.get("symbol"),
            "status": record.get("status"),
            "execution_policy": record.get("execution_policy"),
            "permission": permission,
            "finding": record.get("finding"),
            "conditions": record.get("exploratory_conditions", []),
        })
        if mode == "data_analysis" and permission != "DIAGNOSTICS_ONLY":
            blockers.append(f"{formula_id}: registry does not permit diagnostic inspection.")
        elif mode == "exploratory_reconstruction" and permission != "ALLOW_LABELLED":
            blockers.append(f"{formula_id}: exploratory reconstruction is not permitted for this formula.")
        elif mode == "scientific_reconstruction":
            if (
                permission != "ALLOW_SCIENTIFIC"
                or record.get("status") != "SCIENTIFICALLY_VERIFIED"
                or record.get("case2_gate") != "APPROVED_AFTER_INDEPENDENT_REVIEW"
            ):
                blockers.append(f"{formula_id}: scientific verification and independent approval are incomplete.")

    if mode == "exploratory_reconstruction":
        if not requested:
            blockers.append("At least one registered formula ID must be supplied.")
        if not explicit_opt_in:
            blockers.append("Explicit user opt-in is required for exploratory calculations.")
    elif mode == "scientific_reconstruction" and not requested:
        blockers.append("At least one scientifically verified formula ID must be supplied.")

    policy_allowed = not blockers
    input_requirements = payload["calculation_modes"][mode].get("readiness_requires", [])
    checks_complete = policy_allowed and inputs_verified
    if policy_allowed and not inputs_verified:
        blockers.append("Required source, integrity, coverage and uncertainty checks have not been confirmed.")
    return {
        "mode": mode,
        "label": payload["calculation_modes"][mode]["label"],
        "policy_eligible": policy_allowed,
        "input_checks_reported_complete": inputs_verified,
        "readiness_checks_complete": checks_complete,
        "ready_to_execute": False,
        "execution_allowed": False,
        "execution_integration": "NOT_CONNECTED",
        "reconstruction_claims_allowed": False,
        "formula_execution": payload["calculation_modes"][mode]["formula_execution"],
        "required_checks": input_requirements,
        "formula_diagnostics": diagnostics,
        "blockers": blockers,
        "scientific_status": "NOT_SCIENTIFICALLY_VALIDATED",
    }
