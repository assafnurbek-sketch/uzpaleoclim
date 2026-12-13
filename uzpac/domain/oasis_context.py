"""Evidence-gated regional context for paleoclimate workflows.

This module deliberately does not infer historical region membership from coordinates
and does not apply regional climate-correction coefficients.
"""
from __future__ import annotations

from typing import Any


class OasisContextError(ValueError):
    """Raised when an invalid or scientifically unsupported context is requested."""


def build_oasis_context(
    region: dict[str, Any],
    *,
    membership_status: str,
    membership_evidence_id: str | None,
    period: dict[str, Any] | None,
    feature_values: dict[str, Any] | None = None,
    feature_sources: dict[str, list[str]] | None = None,
    feature_evidence_classes: dict[str, str] | None = None,
    feature_uncertainty: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build descriptive regional context; never silently alter proxy estimates."""
    if not region.get("id"):
        raise OasisContextError("region.id is required")
    if membership_status not in {"confirmed_with_citation", "candidate", "unresolved"}:
        raise OasisContextError("unsupported membership_status")
    if membership_status == "confirmed_with_citation" and not membership_evidence_id:
        raise OasisContextError("confirmed membership requires membership_evidence_id")
    if period is None or not {"start", "end", "date_convention"}.issubset(period):
        raise OasisContextError("an explicit period with start, end and date_convention is required")
    if period["start"] > period["end"]:
        raise OasisContextError("period start must not exceed period end")

    dimensions = region.get("background_model_contract", {}).get("dimensions", [])
    # The canonical contract normally lives at registry root; accept it on region
    # only for this pure function so callers must pass the selected contract explicitly.
    known_variables = {
        variable
        for dimension in dimensions
        for variable in dimension.get("variables", [])
    }
    values = feature_values or {}
    unknown = sorted(set(values) - known_variables) if known_variables else []
    if unknown:
        raise OasisContextError(f"unknown background variables: {', '.join(unknown)}")

    confirmed = membership_status == "confirmed_with_citation"
    return {
        "region_id": region["id"],
        "membership_status": membership_status,
        "membership_evidence_id": membership_evidence_id,
        "period": dict(period),
        "feature_values": dict(values) if confirmed else {},
        "feature_status": {
            key: ("available" if value is not None else "unknown")
            for key, value in (values.items() if confirmed else [])
        },
        "source_ids": dict(feature_sources or {}) if confirmed else {},
        "evidence_classes": dict(feature_evidence_classes or {}) if confirmed else {},
        "uncertainty": dict(feature_uncertainty or {}) if confirmed else {},
        "model_role": (
            "contextual_covariates_and_stratification"
            if confirmed
            else "candidate_context_only_not_injected"
        ),
        "proxy_adjustment_applied": False,
        "regional_correction_coefficients": None,
    }
