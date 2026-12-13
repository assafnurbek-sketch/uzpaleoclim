"""Read-only API adapter for calculation-mode readiness diagnostics.

The data-analysis mode reports registry metadata and coverage evidence only.
No proxy transfer, calibration, ML, or climate reconstruction is executed.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Sequence

from uzpac.science.calculation_modes import (
    CalculationModeError,
    SUPPORTED_MODES,
    assess_calculation_mode,
)
from uzpac.science.formula_policy import REGISTRY_PATH

REPOSITORY_ROOT = REGISTRY_PATH.resolve().parents[1]
DATASET_REGISTRY_PATH = REPOSITORY_ROOT / "data" / "dataset_registry.json"
CALIBRATION_REGISTRY_PATH = REPOSITORY_ROOT / "data" / "calibration_registry.json"


def _single(query: Mapping[str, Sequence[str]], key: str, default: str = "") -> str:
    values = query.get(key, ())
    if len(values) > 1:
        raise ValueError(f"{key} must be supplied at most once.")
    return str(values[0]).strip() if values else default


def _parse_boolean(value: str, *, field: str) -> bool:
    normalized = value.casefold()
    if normalized in {"1", "true", "yes"}:
        return True
    if normalized in {"", "0", "false", "no"}:
        return False
    raise ValueError(f"{field} must be true or false.")


def _year(query: Mapping[str, Sequence[str]], key: str, default: int) -> int:
    raw = _single(query, key, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{key} must be an integer CE year.") from exc
    if value < -10000 or value > 3000:
        raise ValueError(f"{key} is outside the supported CE year range.")
    return value


def _read_json(path: Path, label: str) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CalculationModeError(f"{label} is unavailable or invalid.") from exc
    if not isinstance(value, dict):
        raise CalculationModeError(f"{label} must contain a JSON object.")
    return value


def _documented_coverage(record: dict) -> tuple[int | None, int | None]:
    start = record.get("coverage_start_ce")
    end = record.get("coverage_end_ce")
    if isinstance(start, int) and isinstance(end, int) and start <= end:
        return start, end
    coverage = record.get("nominal_coverage")
    if isinstance(coverage, str):
        match = re.search(r"(-?\d{3,4})\s*[-–]\s*(-?\d{3,4})", coverage)
        if match:
            first, last = int(match.group(1)), int(match.group(2))
            if first <= last:
                return first, last
    return None, None


def _data_analysis_inventory(start_ce: int, end_ce: int) -> dict:
    datasets_payload = _read_json(DATASET_REGISTRY_PATH, "Dataset registry")
    datasets = datasets_payload.get("datasets")
    if not isinstance(datasets, list):
        raise CalculationModeError("Dataset registry has no valid datasets list.")

    inventory = []
    for item in datasets:
        if not isinstance(item, dict):
            continue
        first, last = _documented_coverage(item)
        if first is None or last is None:
            coverage_status = "NOT_DOCUMENTED"
        elif last < start_ce or first > end_ce:
            coverage_status = "NO_OVERLAP"
        else:
            coverage_status = "OVERLAP"
        inventory.append({
            "dataset_id": item.get("dataset_id") or item.get("id") or "UNNAMED_DATASET",
            "path": item.get("path") or item.get("paths") or item.get("source_file"),
            "provenance_class": item.get("provenance_class") or item.get("role"),
            "status": item.get("status") or "STATUS_NOT_RECORDED",
            "rows": item.get("rows"),
            "site": item.get("site"),
            "sample_id": item.get("sample_id"),
            "time_unit": item.get("time_unit"),
            "nominal_coverage": item.get("nominal_coverage"),
            "coverage_start_ce": first,
            "coverage_end_ce": last,
            "coverage_for_requested_period": coverage_status,
            "source_value_match_status": item.get("source_value_match_status"),
            "source_value_match_rows": item.get("source_value_match_rows"),
            "known_issues": item.get("known_issues", []),
        })

    calibration = _read_json(CALIBRATION_REGISTRY_PATH, "Calibration registry")
    policy = calibration.get("policy", {})
    calibration_datasets = calibration.get("datasets", [])
    return {
        "requested_period_ce": {"start": start_ce, "end": end_ce},
        "dataset_registry_version": datasets_payload.get("registry_version"),
        "dataset_registry_updated_at": datasets_payload.get("updated_at"),
        "dataset_count": len(inventory),
        "datasets": inventory,
        "calibration": {
            "audit_date": calibration.get("audit_date"),
            "scientifically_calibrated_models": policy.get("scientifically_calibrated_models"),
            "calibration_performed_scope": policy.get("calibration_performed_scope"),
            "independent_validation_scope": policy.get("independent_validation_scope"),
            "source_data_modified": policy.get("source_data_modified"),
            "result_data_modified": policy.get("result_data_modified"),
            "datasets_count": len(calibration_datasets) if isinstance(calibration_datasets, list) else 0,
            "note": "Registry audit statements are reported as recorded; they are not recomputed by this endpoint.",
        },
        "interpretation": (
            "NO_OVERLAP means the registry documents a time range outside the requested period. "
            "NOT_DOCUMENTED means the registry does not provide a usable CE range; it does not prove absence."
        ),
    }


def assess_calculation_readiness(query: Mapping[str, Sequence[str]]) -> dict:
    """Validate a readiness request and return fail-closed policy diagnostics.

    Input verification is server-owned and remains false: browser query
    parameters cannot certify provenance, integrity, coverage, or uncertainty.
    """
    mode = _single(query, "mode", "data_analysis")
    if mode not in SUPPORTED_MODES:
        raise ValueError(f"Unsupported calculation mode: {mode}")

    formula_text = _single(query, "formula_ids")
    if formula_text:
        formula_ids = [item.strip() for item in formula_text.split(",")]
        if any(not item for item in formula_ids):
            raise ValueError("formula_ids must be a comma-separated list of non-empty IDs.")
        if len(set(formula_ids)) != len(formula_ids):
            raise ValueError("formula_ids must not contain duplicates.")
    elif mode == "data_analysis":
        try:
            registry = _read_json(REGISTRY_PATH, "Formula registry")
            formula_ids = [item["id"] for item in registry["formulas"]]
        except (KeyError, TypeError) as exc:
            raise CalculationModeError("Formula registry has no valid formula list.") from exc
    else:
        formula_ids = []

    explicit_opt_in = _parse_boolean(
        _single(query, "explicit_opt_in"), field="explicit_opt_in"
    )
    client_verified = _parse_boolean(
        _single(query, "inputs_verified"), field="inputs_verified"
    )
    if client_verified:
        raise ValueError(
            "inputs_verified is server-controlled; client requests cannot certify scientific inputs."
        )

    result = assess_calculation_mode(
        mode,
        formula_ids,
        explicit_opt_in=explicit_opt_in,
        inputs_verified=False,
    )
    result["request_scope"] = {
        "formula_count": len(formula_ids),
        "formula_ids": formula_ids,
        "input_verification": "NOT_PERFORMED",
    }
    result["execution_allowed"] = False
    result["ready_to_execute"] = False
    result["execution_integration"] = "NOT_CONNECTED"

    if mode == "data_analysis":
        start_ce = _year(query, "start", 300)
        end_ce = _year(query, "end", 400)
        if start_ce > end_ce:
            raise ValueError("start must be less than or equal to end.")
        result["data_analysis"] = _data_analysis_inventory(start_ce, end_ce)
        result["data_analysis"]["formula_registry"] = {
            "formula_count": len(result["formula_diagnostics"]),
            "diagnostics_only": sum(
                1 for item in result["formula_diagnostics"]
                if item.get("permission") == "DIAGNOSTICS_ONLY"
            ),
            "blocked_from_scientific_claims": sum(
                1 for item in result["formula_diagnostics"]
                if item.get("permission") != "ALLOW_SCIENTIFIC"
            ),
        }
    return result
