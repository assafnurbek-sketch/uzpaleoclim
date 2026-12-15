"""Read-only API adapter for calculation-mode readiness diagnostics.

The data-analysis mode reports registry metadata and coverage evidence only.
No proxy transfer, calibration, ML, or climate reconstruction is executed.
"""
from __future__ import annotations

import csv
import json
import math
import re
import statistics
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
        raise ValueError(f"{key} must be an integer calendar year (signed astronomical-year numbering).") from exc
    if value < -200000 or value > 3000:
        raise ValueError(
            f"{key} is outside the supported calendar-year range "
            "(200001 BCE to 3000 CE; data coverage is source-dependent)."
        )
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
    temporal_coverage = record.get("temporal_coverage")
    if isinstance(temporal_coverage, dict):
        age_min = temporal_coverage.get("age_min_cal_yr_bp")
        age_max = temporal_coverage.get("age_max_cal_yr_bp")
        bp_reference = temporal_coverage.get("bp_reference_year", record.get("bp_reference_year", 1950))
        if (
            isinstance(age_min, (int, float))
            and not isinstance(age_min, bool)
            and isinstance(age_max, (int, float))
            and not isinstance(age_max, bool)
            and isinstance(bp_reference, (int, float))
            and not isinstance(bp_reference, bool)
            and age_min <= age_max
        ):
            return (
                math.floor(bp_reference - age_max),
                math.ceil(bp_reference - age_min),
            )
    coverage = record.get("nominal_coverage") or record.get("status")
    if isinstance(coverage, str):
        match = re.search(r"(-?\d{3,4})\s*[-–_]\s*(-?\d{3,4})", coverage)
        if match:
            first, last = int(match.group(1)), int(match.group(2))
            if first <= last:
                return first, last
    return None, None


def _format_calendar_year(value: float) -> str:
    year = int(round(value))
    if year <= 0:
        return f"{1 - year} BCE"
    return f"{year} CE"


def _proxy_statistics(item: dict, start_ce: int, end_ce: int) -> dict | None:
    relative_path = item.get("path")
    time_unit = item.get("time_unit")
    if not isinstance(relative_path, str) or not time_unit:
        return None
    path = (REPOSITORY_ROOT / relative_path).resolve()
    if REPOSITORY_ROOT not in path.parents or not path.is_file():
        return None
    unit = str(time_unit).casefold()
    if "ka" in unit:
        years_per_unit = 1000
    elif "yr" in unit or "year" in unit:
        years_per_unit = 1
    else:
        return None
    bp_reference = item.get("bp_reference_year", 1950)
    if not isinstance(bp_reference, (int, float)):
        return None

    registered_age_column = item.get("age_column")
    age_column_used = None
    ages: list[float] = []
    values: list[float] = []
    period_values: list[float] = []
    value_column_used = None
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            # NOAA text exports contain comment metadata before a tab-delimited
            # table; cleaned repository CSVs contain ordinary comma-delimited rows.
            data_lines = [
                line for line in stream
                if line.strip() and not line.lstrip().startswith("#")
            ]
            if not data_lines:
                return None
            delimiter = "\t" if "\t" in data_lines[0] else ","
            reader = csv.DictReader(data_lines, delimiter=delimiter)
            fields = set(reader.fieldnames or [])
            age_candidates = (
                registered_age_column,
                "age_bp",
                "age_calBP",
                "age_calkaBP",
                "age",
            )
            age_column = next(
                (name for name in age_candidates if isinstance(name, str) and name in fields),
                None,
            )
            registered_value_column = item.get("isotope_column")
            value_candidates = (
                registered_value_column,
                "proxy_val",
                "d18OcarbVPDB",
                "d13CcarbVPDB",
                "value",
            )
            value_column = next(
                (name for name in value_candidates if isinstance(name, str) and name in fields),
                None,
            )
            if not age_column or not value_column:
                return None
            age_column_used = age_column
            value_column_used = value_column
            for row in reader:
                try:
                    age = float(row[age_column])
                    value = float(row[value_column])
                except (TypeError, ValueError, KeyError):
                    continue
                if not math.isfinite(age) or not math.isfinite(value):
                    continue
                year_ce = float(bp_reference) - age * years_per_unit
                ages.append(age)
                values.append(value)
                if start_ce <= year_ce <= end_ce:
                    period_values.append(value)
    except (OSError, UnicodeError, csv.Error):
        return None

    if not values:
        return None

    def stats(series: list[float]) -> dict | None:
        if not series:
            return None
        return {
            "n": len(series),
            "min": round(min(series), 6),
            "max": round(max(series), 6),
            "mean": round(sum(series) / len(series), 6),
            "sample_sd": round(statistics.stdev(series), 6) if len(series) > 1 else None,
        }

    years = [float(bp_reference) - age * years_per_unit for age in ages]
    return {
        "value_unit": item.get("isotope_unit") or item.get("value_unit") or "unit_not_recorded",
        "registered_age_column": registered_age_column,
        "age_column_used": age_column_used,
        "age_column_metadata_status": "REGISTRY_COLUMN_MISMATCH" if registered_age_column and registered_age_column != age_column_used else "MATCH_OR_NOT_RECORDED",
        "registered_value_column": item.get("isotope_column"),
        "value_column_used": value_column_used,
        "isotope_column_metadata_status": "REGISTRY_COLUMN_MISMATCH" if item.get("isotope_column") and item.get("isotope_column") != value_column_used else "MATCH_OR_NOT_RECORDED",
        "age_model_method": item.get("age_model_method"),
        "age_uncertainty_status": item.get("age_uncertainty_status", "NOT_RECORDED"),
        "age_unit_verification_status": item.get("age_unit_verification_status", "NOT_RECORDED"),
        "age_unit_source_url": item.get("age_unit_source_url"),
        "repository_file_header_status": item.get("repository_file_header_status"),
        "source_copy_integrity_status": item.get("source_copy_integrity_status", "NOT_RECORDED"),
        "nominal_year_axis_coverage": {"start": round(min(years), 2), "end": round(max(years), 2)},
        "nominal_calendar_coverage": {"start": _format_calendar_year(min(years)), "end": _format_calendar_year(max(years))},
        "full_series_statistics": stats(values),
        "requested_period_rows_nominal": len(period_values),
        "requested_period_statistics_nominal": stats(period_values),
        "chronology_uncertainty": "NOT_FULLY_PROPAGATED",
        "note": "Descriptive statistics only; age conversion follows dataset registry units and BP reference. No proxy-to-climate transfer is applied.",
    }


def _data_analysis_inventory(start_ce: int, end_ce: int) -> dict:
    datasets_payload = _read_json(DATASET_REGISTRY_PATH, "Dataset registry")
    datasets = datasets_payload.get("datasets")
    if not isinstance(datasets, list):
        raise CalculationModeError("Dataset registry has no valid datasets list.")

    inventory = []
    for item in datasets:
        if not isinstance(item, dict):
            continue
        proxy_summary = _proxy_statistics(item, start_ce, end_ce) if item.get("provenance_class") == "PROXY" else None
        first, last = _documented_coverage(item)
        if (first is None or last is None) and proxy_summary:
            first = int(proxy_summary["nominal_year_axis_coverage"]["start"])
            last = int(proxy_summary["nominal_year_axis_coverage"]["end"])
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
            "age_column": item.get("age_column"),
            "isotope_column": item.get("isotope_column"),
            "age_uncertainty_column": item.get("age_uncertainty_column"),
            "age_uncertainty_status": item.get("age_uncertainty_status"),
            "age_unit_verification_status": item.get("age_unit_verification_status"),
            "age_unit_source_url": item.get("age_unit_source_url"),
            "repository_file_header_status": item.get("repository_file_header_status"),
            "source_copy_integrity_status": item.get("source_copy_integrity_status"),
            "age_model_method": item.get("age_model_method"),
            "chronology_status": item.get("chronology_status"),
            "source_doi": item.get("noaa_dataset_doi"),
            "publication_doi": item.get("publication_doi"),
            "noaa_landing_page": item.get("noaa_landing_page"),
            "nominal_coverage": item.get("nominal_coverage"),
            "coverage_start_ce": first,
            "coverage_end_ce": last,
            "coverage_for_requested_period": coverage_status,
            "source_value_match_status": item.get("source_value_match_status"),
            "source_value_match_rows": item.get("source_value_match_rows"),
            "known_issues": item.get("known_issues", []),
            "proxy_statistics": proxy_summary,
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
    result["output_classification"] = {
        "data_analysis": "DATA_DIAGNOSTICS_ONLY",
        "exploratory_reconstruction": "EXPLORATORY_ONLY_NOT_EXECUTED",
        "scientific_reconstruction": "BLOCKED_NOT_SCIENTIFICALLY_VALIDATED",
    }[mode]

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
