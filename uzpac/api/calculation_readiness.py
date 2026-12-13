"""Read-only API adapter for calculation-mode readiness diagnostics.

This module never executes a reconstruction or accepts client assertions that
scientific inputs have been verified.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Sequence

from uzpac.science.calculation_modes import (
    CalculationModeError,
    SUPPORTED_MODES,
    assess_calculation_mode,
)
from uzpac.science.formula_policy import REGISTRY_PATH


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


def assess_calculation_readiness(query: Mapping[str, Sequence[str]]) -> dict:
    """Validate a readiness request and return fail-closed policy diagnostics.

    Input verification is deliberately server-owned and remains false here:
    a browser query parameter cannot certify provenance, integrity, coverage,
    or uncertainty checks.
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
            registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
            formula_ids = [item["id"] for item in registry["formulas"]]
        except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
            raise CalculationModeError("Formula registry is unavailable for data-analysis diagnostics.") from exc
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
    return result
