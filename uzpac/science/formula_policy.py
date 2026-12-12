"""Runtime enforcement for the scientific-use policy in data/formula_registry.json.

Audit labels alone do not prevent an unsafe legacy engine from producing a
scientific-looking result. Every reconstruction entry point must call this
guard before reading data or calculating outputs. A formula is permitted in a
scientific reconstruction only after both its registry status and execution
policy have been explicitly upgraded with traceable evidence and validation.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

REGISTRY_PATH = Path(__file__).resolve().parents[2] / "data" / "formula_registry.json"
APPROVED_STATUS = "SCIENTIFICALLY_VERIFIED"
APPROVED_POLICY = "ALLOW_FOR_SCIENTIFIC_RECONSTRUCTION"


class ScientificUseBlocked(RuntimeError):
    """Raised when an audited formula is not approved for scientific use."""


def load_formula_registry(path: str | Path | None = None) -> dict:
    registry_path = Path(path) if path is not None else REGISTRY_PATH
    try:
        payload = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ScientificUseBlocked(
            f"Scientific calculation blocked: formula registry unavailable or invalid: {registry_path}"
        ) from exc
    formulas = payload.get("formulas")
    if not isinstance(formulas, list) or not formulas:
        raise ScientificUseBlocked("Scientific calculation blocked: formula registry has no formula records.")
    return payload


def require_scientific_formula_use(
    entrypoint: str,
    formula_ids: Iterable[str],
    *,
    registry_path: str | Path | None = None,
) -> None:
    """Fail closed unless every formula is explicitly scientifically approved.

    This is deliberately stricter than allowing a formula merely because its
    arithmetic is correct or its execution policy says exploratory/restricted.
    """
    ids = tuple(dict.fromkeys(formula_ids))
    if not entrypoint.strip() or not ids:
        raise ValueError("entrypoint and at least one formula ID are required.")

    payload = load_formula_registry(registry_path)
    records = {
        record.get("id"): record
        for record in payload["formulas"]
        if isinstance(record, dict) and isinstance(record.get("id"), str)
    }

    unknown = [formula_id for formula_id in ids if formula_id not in records]
    if unknown:
        raise ScientificUseBlocked(
            f"{entrypoint} blocked: formula IDs missing from the scientific registry: {', '.join(unknown)}"
        )

    blocked = []
    for formula_id in ids:
        record = records[formula_id]
        if (
            record.get("status") != APPROVED_STATUS
            or record.get("execution_policy") != APPROVED_POLICY
        ):
            blocked.append(
                f"{formula_id} [{record.get('status', 'NO_STATUS')}; "
                f"{record.get('execution_policy', 'NO_POLICY')}]"
            )

    if blocked:
        raise ScientificUseBlocked(
            f"{entrypoint} is disabled for scientific reconstruction because its formulae "
            f"have not passed evidence-backed calibration and independent validation: "
            + "; ".join(blocked)
            + ". The legacy output must not be presented as a validated paleoclimate result."
        )
