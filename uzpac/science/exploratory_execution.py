"""Explicit allowlist for labelled exploratory calculations.

No eval/exec is used. Each supported formula has a dedicated implementation and
strict input checks. Results are never scientific reconstructions.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

from uzpac.science.formula_policy import REGISTRY_PATH

EXPLORATORY_ALLOWLIST = frozenset({
    "ISO-005", "ISO-006", "SOIL-001", "AGRO-001", "AGRO-002",
    "ML-001", "ML-002", "HOL-001", "AGRO-003", "TR-004",
})
IMPLEMENTED_FORMULAS = frozenset({
    "ISO-005", "ISO-006", "AGRO-001", "HOL-001", "AGRO-003", "TR-004",
})
ROOT = Path(__file__).resolve().parents[2]


class ExploratoryCalculationBlocked(ValueError):
    """Raised when a requested exploratory calculation is not permitted."""


def _finite(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ExploratoryCalculationBlocked(f"{label} must be a finite number.") from exc
    if not math.isfinite(number):
        raise ExploratoryCalculationBlocked(f"{label} must be a finite number.")
    return number


def _registry_record(formula_id: str) -> dict[str, Any]:
    try:
        payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ExploratoryCalculationBlocked("Formula registry is unavailable or invalid.") from exc
    formulas = payload.get("formulas")
    if payload.get("schema_version") != "1.1.0" or payload.get("formula_count") != len(formulas or []) or not isinstance(formulas, list):
        raise ExploratoryCalculationBlocked("Formula registry schema or formula count is invalid.")
    matches = [item for item in formulas if isinstance(item, dict) and item.get("id") == formula_id]
    if len(matches) != 1:
        raise ExploratoryCalculationBlocked(f"{formula_id} is not uniquely registered.")
    record = matches[0]
    if record.get("mode_permissions", {}).get("exploratory_reconstruction") != "ALLOW_LABELLED":
        raise ExploratoryCalculationBlocked(f"{formula_id} is not in the registry's exploratory permission set.")
    if formula_id not in EXPLORATORY_ALLOWLIST:
        raise ExploratoryCalculationBlocked(f"{formula_id} is not in the runtime exploratory allowlist.")
    return record


def _source_audit(source: Any, inputs: dict[str, Any], formula_id: str, parameters: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(source, dict):
        raise ExploratoryCalculationBlocked("source_metadata must be an object.")
    required = ("source_id", "source_reference", "source_version", "retrieval_date_utc", "units", "temporal_support", "spatial_support")
    missing = [key for key in required if not str(source.get(key, "")).strip()]
    if missing:
        raise ExploratoryCalculationBlocked("Missing source metadata: " + ", ".join(missing))
    try:
        canonical = json.dumps(inputs, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ExploratoryCalculationBlocked("Inputs must be finite JSON-compatible values.") from exc
    manifest = json.dumps(
        {"formula_id": formula_id, "inputs": inputs, "parameters": parameters, "source_metadata": source},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    )
    return {
        "source_id": str(source["source_id"]),
        "source_reference": str(source["source_reference"]),
        "source_version": str(source["source_version"]),
        "retrieval_date_utc": str(source["retrieval_date_utc"]),
        "declared_units": str(source["units"]),
        "temporal_support": str(source["temporal_support"]),
        "spatial_support": str(source["spatial_support"]),
        "input_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "run_manifest_sha256": hashlib.sha256(manifest.encode("utf-8")).hexdigest(),
        "verification_status": "DECLARED_NOT_INDEPENDENTLY_VERIFIED",
    }


def _iso005(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    observations = inputs.get("observations")
    if not isinstance(observations, list) or not observations:
        raise ExploratoryCalculationBlocked("ISO-005 requires a non-empty observations list.")
    time_unit = str(parameters.get("time_unit", "")).casefold()
    if "ka" in time_unit:
        scale = 1000.0
    elif "yr" in time_unit or "year" in time_unit:
        scale = 1.0
    else:
        raise ExploratoryCalculationBlocked("ISO-005 time_unit must explicitly identify years or ka.")
    bp = _finite(parameters.get("bp_reference_year", 1950), "bp_reference_year")
    step = _finite(parameters.get("step_years"), "step_years")
    if step <= 0 or step > 10000 or not step.is_integer():
        raise ExploratoryCalculationBlocked("step_years must be a positive whole number up to 10,000.")
    grouped: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for index, row in enumerate(observations):
        if not isinstance(row, dict) or not str(row.get("archive_id", "")).strip():
            raise ExploratoryCalculationBlocked(f"Observation {index} requires archive_id.")
        age = _finite(row.get("age"), f"observations[{index}].age")
        value = _finite(row.get("value"), f"observations[{index}].value")
        if age < 0:
            raise ExploratoryCalculationBlocked("BP ages cannot be negative.")
        grouped[str(row["archive_id"])].append((bp - age * scale, value))
    output = []
    for archive_id, rows in sorted(grouped.items()):
        mean_value = sum(value for _, value in rows) / len(rows)
        for year, value in rows:
            output.append({
                "archive_id": archive_id,
                "calendar_year_ce": year,
                "raw_value": value,
                "centered_value": value - mean_value,
                "bin_year_ce": round(year / step) * step,
            })
    return {
        "records": output,
        "archives": len(grouped),
        "chronology_uncertainty": "NOT_PROPAGATED",
        "interpretation_limit": "Per-archive centred values are not comparable as absolute climate levels.",
    }


def _iso006(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    anchors = inputs.get("anchors")
    targets = inputs.get("target_years")
    if not isinstance(anchors, list) or len(anchors) < 2 or not isinstance(targets, list) or not targets:
        raise ExploratoryCalculationBlocked("ISO-006 requires at least two anchors and target_years.")
    clean = []
    for index, item in enumerate(anchors):
        if not isinstance(item, dict):
            raise ExploratoryCalculationBlocked("Every interpolation anchor must be an object.")
        clean.append((_finite(item.get("year"), f"anchors[{index}].year"), _finite(item.get("value"), f"anchors[{index}].value")))
    if any(clean[i][0] >= clean[i + 1][0] for i in range(len(clean) - 1)):
        raise ExploratoryCalculationBlocked("Interpolation anchor years must be strictly increasing.")
    output = []
    for index, target in enumerate(targets):
        year = _finite(target, f"target_years[{index}]")
        if year < clean[0][0] or year > clean[-1][0]:
            raise ExploratoryCalculationBlocked("ISO-006 does not extrapolate or edge-clamp outside source coverage.")
        for (t1, x1), (t2, x2) in zip(clean, clean[1:]):
            if t1 <= year <= t2:
                fraction = (year - t1) / (t2 - t1)
                output.append({"year": year, "value": x1 + fraction * (x2 - x1), "source_gap_years": t2 - t1})
                break
    return {"records": output, "uncertainty": "INTERPOLATION_UNCERTAINTY_NOT_PROPAGATED"}


def _agro001(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    p = _finite(inputs.get("precipitation"), "precipitation")
    et0 = _finite(inputs.get("et0_baseline"), "et0_baseline")
    delta_t = _finite(inputs.get("delta_temperature_c"), "delta_temperature_c")
    p_unit = str(inputs.get("precipitation_unit", "")).strip()
    et_unit = str(inputs.get("et0_unit", "")).strip()
    p_period = str(inputs.get("precipitation_period", "")).strip()
    et_period = str(inputs.get("et0_period", "")).strip()
    if not p_unit or p_unit != et_unit or not p_period or p_period != et_period:
        raise ExploratoryCalculationBlocked("AGRO-001 requires matching precipitation/ET0 units and temporal aggregation.")
    if et0 <= 0 or p < 0:
        raise ExploratoryCalculationBlocked("Precipitation must be non-negative and ET0 must be positive.")
    estimated_et0 = et0 * (1.0 + 0.035 * delta_t)
    if estimated_et0 <= 0:
        raise ExploratoryCalculationBlocked("Temperature-adjusted ET0 is non-positive.")
    return {
        "estimated_et0": estimated_et0,
        "aridity_index": p / estimated_et0,
        "unit": p_unit,
        "period": p_period,
        "limitation": "Temperature-multiplier ET0 is not FAO-56 Penman–Monteith.",
    }


def _hol001(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    observations = inputs.get("observations")
    if not isinstance(observations, list) or not observations:
        raise ExploratoryCalculationBlocked("HOL-001 requires a non-empty observations list.")
    grouped: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for index, item in enumerate(observations):
        if not isinstance(item, dict) or not str(item.get("archive_id", "")).strip():
            raise ExploratoryCalculationBlocked(f"Observation {index} requires archive_id.")
        age = _finite(item.get("age_years"), f"observations[{index}].age_years")
        if age < 0:
            raise ExploratoryCalculationBlocked("HOL-001 ages must be non-negative years BP.")
        value = _finite(item.get("value"), f"observations[{index}].value")
        grouped[str(item["archive_id"])].append((age, value))
    output = []
    for archive_id, rows in sorted(grouped.items()):
        mean_value = sum(value for _, value in rows) / len(rows)
        bins: dict[int, list[float]] = defaultdict(list)
        for age, value in rows:
            bins[int(round(age / 100.0) * 100)].append(value - mean_value)
        for bin_year, values in sorted(bins.items()):
            output.append({
                "archive_id": archive_id,
                "age_bin_years": bin_year,
                "n": len(values),
                "mean_centered_value": sum(values) / len(values),
            })
    return {
        "records": output,
        "chronology_uncertainty": "NOT_PROPAGATED",
        "interpretation_limit": "Do not interpret the per-archive centred composite as an absolute climate series.",
    }


def _agro003(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    daily = inputs.get("daily_temperature_c")
    if not isinstance(daily, list) or len(daily) not in (365, 366):
        raise ExploratoryCalculationBlocked("AGRO-003 requires 365 or 366 source daily temperatures; synthetic daily cycles are not generated.")
    values = [_finite(value, f"daily_temperature_c[{i}]") for i, value in enumerate(daily)]
    latitude = _finite(inputs.get("latitude"), "latitude")
    annual_t = _finite(inputs.get("mean_annual_temperature_c"), "mean_annual_temperature_c")
    if not -90 <= latitude <= 90:
        raise ExploratoryCalculationBlocked("latitude must be between -90 and 90.")
    gdd = sum(max(value - 10.0, 0.0) for value in values)
    pet_base = 1120.0 + (41.0 - latitude) * 38.0
    if pet_base <= 0:
        raise ExploratoryCalculationBlocked("AGRO-003 latitude makes the heuristic PET base non-positive.")
    pet = pet_base * math.exp(0.043 * (annual_t - 14.5))
    return {
        "gdd10_c_day": gdd,
        "potential_et_heuristic_mm_year": pet,
        "daily_input_count": len(values),
        "limitation": "PET is a latitude/temperature heuristic, not a physically complete ET0 model.",
    }


def _tr004(inputs: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:
    records = inputs.get("records")
    if not isinstance(records, list) or not records:
        raise ExploratoryCalculationBlocked("TR-004 requires tree-ring records.")
    by_year = {}
    for index, row in enumerate(records):
        if not isinstance(row, dict):
            raise ExploratoryCalculationBlocked(f"records[{index}] must be an object.")
        year_value = _finite(row.get("year"), f"records[{index}].year")
        if not year_value.is_integer():
            raise ExploratoryCalculationBlocked("Tree-ring years must be integer calendar years.")
        year = int(year_value)
        width = _finite(row.get("width"), f"records[{index}].width")
        if width <= 0 or year in by_year:
            raise ExploratoryCalculationBlocked("Tree-ring widths must be positive with unique annual years.")
        by_year[year] = width
    calibration_years = list(range(1959, 1981))
    if any(year not in by_year for year in calibration_years):
        raise ExploratoryCalculationBlocked("TR-004 requires every calibration year 1959–1980; no missing-year imputation is allowed.")
    xs = [float(year) for year in calibration_years]
    ys = [math.log(by_year[year]) for year in calibration_years]
    xbar, ybar = sum(xs) / len(xs), sum(ys) / len(ys)
    denominator = sum((x - xbar) ** 2 for x in xs)
    slope = sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys)) / denominator
    intercept = ybar - slope * xbar
    detrended = {year: width / math.exp(intercept + slope * year) for year, width in by_year.items()}
    norm = sum(detrended[year] for year in calibration_years) / len(calibration_years)
    if norm <= 0:
        raise ExploratoryCalculationBlocked("TR-004 calibration normalization is not positive.")
    return {
        "records": [
            {"year": year, "raw_width": by_year[year], "rwi": detrended[year] / norm}
            for year in sorted(by_year)
        ],
        "calibration_period": [1959, 1980],
        "normalization_mean": norm,
        "limitation": "Species/site-specific detrending assumptions are not validated; retain original measurements.",
    }


_HANDLERS = {
    "ISO-005": _iso005,
    "ISO-006": _iso006,
    "AGRO-001": _agro001,
    "HOL-001": _hol001,
    "AGRO-003": _agro003,
    "TR-004": _tr004,
}


def run_exploratory_calculation(request: Any) -> dict[str, Any]:
    if not isinstance(request, dict):
        raise ExploratoryCalculationBlocked("Request must be a JSON object.")
    if request.get("explicit_opt_in") is not True:
        raise ExploratoryCalculationBlocked("Explicit exploratory opt-in is required.")
    formula_id = str(request.get("formula_id", "")).strip()
    if not formula_id:
        raise ExploratoryCalculationBlocked("A single formula_id is required.")
    record = _registry_record(formula_id)
    if formula_id not in IMPLEMENTED_FORMULAS:
        raise ExploratoryCalculationBlocked(
            f"{formula_id} is registry-allowlisted but has no safe runtime implementation. "
            "No calculation was executed; missing weights, input contracts or dedicated ML data must be supplied and reviewed first."
        )
    inputs = request.get("inputs")
    parameters = request.get("parameters", {})
    if not isinstance(inputs, dict) or not isinstance(parameters, dict):
        raise ExploratoryCalculationBlocked("inputs and parameters must be JSON objects.")
    source_metadata = request.get("source_metadata")
    audit = _source_audit(source_metadata, inputs, formula_id, parameters)
    if formula_id == "AGRO-003":
        if str(source_metadata.get("temporal_support", "")).casefold() != "daily":
            raise ExploratoryCalculationBlocked("AGRO-003 requires source_metadata.temporal_support='daily'.")
        normalized_units = str(source_metadata.get("units", "")).strip().casefold()
        if normalized_units not in {"°c", "degc", "celsius", "degree celsius", "degrees celsius"}:
            raise ExploratoryCalculationBlocked("AGRO-003 daily temperature inputs must declare Celsius units.")
    result = _HANDLERS[formula_id](inputs, parameters)
    return {
        "status": "EXPLORATORY",
        "label": "EXPLORATORY / NOT VALIDATED",
        "formula_id": formula_id,
        "formula_name": record.get("symbol"),
        "formula_status": record.get("status"),
        "formula_expression": record.get("expression"),
        "execution_policy": record.get("execution_policy"),
        "scientific_reconstruction": False,
        "scientific_approval": False,
        "claim_level": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        "input_audit": audit,
        "parameters": parameters,
        "units": request["source_metadata"].get("units"),
        "result": result,
        "limitations": record.get("exploratory_conditions", []),
        "independent_validation": "NOT_PERFORMED",
    }
