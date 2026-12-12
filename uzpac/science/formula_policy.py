"""Fail-closed runtime policy for scientific reconstruction formulas.

The formula registry is the source of truth. A formula is permitted in a
scientific reconstruction only after an explicit scientific verification
status is recorded. Audit-only, exploratory, restricted, and validation-only
formulae are not approved reconstruction equations.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable


REGISTRY_PATH = Path(__file__).resolve().parents[2] / "data" / "formula_registry.json"


class ScientificFormulaBlocked(RuntimeError):
    """Raised when an unverified formula is requested for scientific output."""


def require_scientific_formula_use(
    formula_ids: Iterable[str],
    *,
    registry_path: str | Path = REGISTRY_PATH,
) -> None:
    """Fail closed unless every requested formula is explicitly scientifically verified.

    This gate does not change coefficients or data. It prevents legacy outputs
    from being presented as scientific reconstructions while calibration,
    physical justification, or independent validation is missing.
    """
    requested = tuple(dict.fromkeys(str(item).strip() for item in formula_ids))
    if not requested or any(not item for item in requested):
        raise ScientificFormulaBlocked(
            "Scientific reconstruction blocked: formula IDs must be explicitly supplied."
        )

    path = Path(registry_path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ScientificFormulaBlocked(
            f"Scientific reconstruction blocked: formula registry unavailable or invalid ({path})."
        ) from exc

    records = payload.get("formulas")
    if not isinstance(records, list):
        raise ScientificFormulaBlocked(
            "Scientific reconstruction blocked: formula registry has no valid formula list."
        )

    by_id = {
        record.get("id"): record
        for record in records
        if isinstance(record, dict) and isinstance(record.get("id"), str)
    }
    blocked = []
    for formula_id in requested:
        record = by_id.get(formula_id)
        if record is None:
            blocked.append(f"{formula_id}=UNREGISTERED")
            continue
        if record.get("status") != "SCIENTIFICALLY_VERIFIED":
            blocked.append(
                f"{formula_id}={record.get('status', 'UNCLASSIFIED')}"
                f"/{record.get('execution_policy', 'NO_POLICY')}"
            )

    if blocked:
        raise ScientificFormulaBlocked(
            "Scientific reconstruction blocked by formula policy: "
            + "; ".join(blocked)
            + ". Use these calculations only as explicitly labelled exploratory "
              "outputs until source-specific calibration and independent validation "
              "are documented."
        )
