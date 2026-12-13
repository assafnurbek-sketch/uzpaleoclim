"""Fail-closed readiness checks for exploratory paleoclimate ML training.

This module assesses data eligibility and chronological fold feasibility only.
It never fits a model and never grants scientific reconstruction permission.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from uzpac.science.independent_backtest import chronological_folds

_REQUIRED_METADATA = (
    "source_id",
    "unit",
    "spatial_support",
    "temporal_support",
    "provenance_status",
    "calibration_status",
)
_ALLOWED_PROVENANCE = {"VERIFIED"}
_ALLOWED_CALIBRATION = {"ELIGIBLE_FOR_EXPLORATORY_MODELING"}


def _finite_values(values: Any) -> list[float] | None:
    if not isinstance(values, Sequence) or isinstance(values, (str, bytes)) or not values:
        return None
    try:
        converted = [float(value) for value in values]
    except (TypeError, ValueError):
        return None
    if any(not math.isfinite(value) for value in converted):
        return None
    return converted


def _metadata_blockers(metadata: Any, label: str) -> list[str]:
    if not isinstance(metadata, Mapping):
        return [f"{label}: metadata must be a mapping."]
    blockers = [
        f"{label}: missing required metadata field '{field}'."
        for field in _REQUIRED_METADATA
        if not isinstance(metadata.get(field), str) or not metadata[field].strip()
    ]
    provenance_status = metadata.get("provenance_status")
    if not isinstance(provenance_status, str) or provenance_status not in _ALLOWED_PROVENANCE:
        blockers.append(f"{label}: provenance_status must be VERIFIED.")
    calibration_status = metadata.get("calibration_status")
    if (
        not isinstance(calibration_status, str)
        or calibration_status not in _ALLOWED_CALIBRATION
    ):
        blockers.append(
            f"{label}: calibration_status must be "
            "ELIGIBLE_FOR_EXPLORATORY_MODELING."
        )
    return blockers


def assess_ml_training_readiness(
    *,
    years: Sequence[int],
    target_values: Sequence[float],
    target_metadata: Mapping[str, Any],
    features: Sequence[Mapping[str, Any]],
    min_train_years: int = 20,
    block_years: int = 5,
    step_years: int = 5,
    embargo_years: int = 1,
    min_folds: int = 3,
) -> dict[str, Any]:
    """Assess one target and its feature matrix for exploratory blocked-CV ML.

    Each feature mapping contains an id, required metadata fields, and a
    values sequence aligned one-to-one with years. Missing values are not
    imputed. A READY result means only that structural and declared
    eligibility checks passed; it is not scientific approval or execution.
    """
    if min_train_years < 20 or min_folds < 1:
        raise ValueError("min_train_years must be >= 20 and min_folds must be >= 1")
    if block_years < 5 or step_years < 1 or embargo_years < 0:
        raise ValueError("block_years must be >= 5, step_years positive, embargo non-negative")

    blockers: list[str] = []
    try:
        raw_years = list(years)
    except TypeError:
        raw_years = []
    clean_years = [
        year for year in raw_years
        if isinstance(year, int) and not isinstance(year, bool)
    ]
    if (
        not clean_years
        or len(clean_years) != len(raw_years)
        or any(right <= left for left, right in zip(clean_years, clean_years[1:]))
    ):
        blockers.append("Years must be non-empty, unique, strictly increasing calendar years.")
    elif any(right != left + 1 for left, right in zip(clean_years, clean_years[1:])):
        blockers.append("Annual ML input years must be consecutive; gaps are not imputed.")

    target = _finite_values(target_values)
    if target is None:
        blockers.append("Target values must be non-empty, finite numeric values.")
    elif clean_years and len(target) != len(clean_years):
        blockers.append("Target values length must match the year axis.")

    blockers.extend(_metadata_blockers(target_metadata, "Target"))
    if not isinstance(features, Sequence) or isinstance(features, (str, bytes)) or not features:
        blockers.append("At least one feature with source metadata is required.")
        feature_list: list[Mapping[str, Any]] = []
    else:
        feature_list = list(features)

    seen_ids: set[str] = set()
    for index, feature in enumerate(feature_list):
        label = f"Feature[{index}]"
        if not isinstance(feature, Mapping):
            blockers.append(f"{label}: feature definition must be a mapping.")
            continue
        feature_id = feature.get("id")
        if not isinstance(feature_id, str) or not feature_id.strip():
            blockers.append(f"{label}: non-empty id is required.")
        elif feature_id in seen_ids:
            blockers.append(f"{label}: duplicate feature id '{feature_id}'.")
        else:
            seen_ids.add(feature_id)
        blockers.extend(_metadata_blockers(feature, label))
        values = _finite_values(feature.get("values"))
        if values is None:
            blockers.append(
                f"{label}: values must be non-empty and finite; no imputation is allowed."
            )
        elif clean_years and len(values) != len(clean_years):
            blockers.append(f"{label}: values length must match the year axis.")

    folds: list[dict[str, int]] = []
    if clean_years and not blockers:
        folds = chronological_folds(
            clean_years,
            block_years=block_years,
            step_years=step_years,
            min_train_years=min_train_years,
            embargo_years=embargo_years,
        )
        if len(folds) < min_folds:
            blockers.append(
                f"Only {len(folds)} chronological folds are feasible; "
                f"at least {min_folds} are required."
            )

    ready = not blockers
    return {
        "status": "READY_FOR_EXPLORATORY_VALIDATION" if ready else "BLOCKED",
        "execution_allowed": False,
        "scientific_approval": False,
        "claim_level": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        "n_years": len(clean_years),
        "n_features": len(feature_list),
        "fold_count": len(folds),
        "folds": folds,
        "blockers": blockers,
        "note": (
            "Readiness assessment only: no model was fitted, no predictions were produced, "
            "and no scientific reconstruction permission is granted."
        ),
    }
