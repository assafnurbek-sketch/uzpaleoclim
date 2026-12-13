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
    if (
        payload.get("schema_version") != "1.1.0"
        or not isinstance(records, list)
        or not records
        or payload.get("formula_count") != len(records)
    ):
        raise ScientificFormulaBlocked(
            "Scientific reconstruction blocked: formula registry schema or formula count is invalid."
        )

    by_id = {}
    for record in records:
        if not isinstance(record, dict):
            raise ScientificFormulaBlocked(
                "Scientific reconstruction blocked: formula registry contains a non-object record."
            )
        formula_id = record.get("id")
        status = record.get("status")
        if not isinstance(formula_id, str) or not formula_id.strip():
            raise ScientificFormulaBlocked(
                "Scientific reconstruction blocked: formula registry contains a missing formula ID."
            )
        if formula_id in by_id:
            raise ScientificFormulaBlocked(
                f"Scientific reconstruction blocked: duplicate formula ID {formula_id}."
            )
        if not isinstance(status, str) or not status.strip():
            raise ScientificFormulaBlocked(
                f"Scientific reconstruction blocked: formula {formula_id} has no status."
            )
        by_id[formula_id] = record
    blocked = []
    for formula_id in requested:
        record = by_id.get(formula_id)
        if record is None:
            blocked.append(f"{formula_id}=UNREGISTERED")
            continue
        if (
            record.get("status") != "SCIENTIFICALLY_VERIFIED"
            or record.get("mode_permissions", {}).get("scientific_reconstruction") != "ALLOW_SCIENTIFIC"
            or record.get("case2_gate") != "APPROVED_AFTER_INDEPENDENT_REVIEW"
            or not record.get("scientific_review_evidence")
        ):
            blocked.append(
                f"{formula_id}={record.get('status', 'UNCLASSIFIED')}"
                f"/{record.get('execution_policy', 'NO_POLICY')}"
            )

    if blocked:
        # Give the UI the registry-backed reason for every blocked formula.
        # This is diagnostic only: it never changes the fail-closed decision.
        details = []
        for formula_id in requested:
            record = by_id.get(formula_id)
            if (
                record is None
                or (
                    record.get("status") == "SCIENTIFICALLY_VERIFIED"
                    and record.get("mode_permissions", {}).get("scientific_reconstruction") == "ALLOW_SCIENTIFIC"
                    and record.get("case2_gate") == "APPROVED_AFTER_INDEPENDENT_REVIEW"
                    and record.get("scientific_review_evidence")
                )
            ):
                continue
            symbol = str(record.get("symbol") or "Unnamed method")
            status = str(record.get("status") or "UNCLASSIFIED")
            finding = str(record.get("finding") or "No scientific verification evidence is recorded.")
            details.append(f"{formula_id}={status} ({symbol}) — {finding}")
        raise ScientificFormulaBlocked(
            "Scientific reconstruction blocked. Required formula evidence is not complete. "
            + " | ".join(details or blocked)
            + ". The scientific gate remains closed; do not present these outputs as "
              "validated reconstructions until the required source-specific evidence, "
              "calibration and independent validation are documented."
        )
