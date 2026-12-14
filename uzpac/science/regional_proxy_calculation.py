"""Regional proxy calculations with explicit geographic and chronology gates.

This module computes descriptive statistics per independent archive/core/proxy.
It never combines unassigned external archives into a regional composite and
never converts isotope values into temperature or precipitation.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any


def _valid_period(start_ce: int, end_ce: int) -> None:
    if type(start_ce) is not int or type(end_ce) is not int or start_ce > end_ce:
        raise ValueError("A valid inclusive CE interval is required.")


def _assignment_index(assignments: Any, region_id: str) -> set[tuple[str, str, str]]:
    if not isinstance(assignments, list):
        raise ValueError("Regional proxy assignment registry must contain an assignments list.")
    confirmed = set()
    for item in assignments:
        if not isinstance(item, dict):
            continue
        if item.get("status") != "CONFIRMED" or item.get("region_id") != region_id:
            continue
        keys = (item.get("site_id"), item.get("core_id"), item.get("proxy_id"))
        if all(isinstance(value, str) and value.strip() for value in keys):
            confirmed.add(keys)
    return confirmed


def _summarize_series(key: tuple[str, str, str], rows: list[dict[str, Any]]) -> dict[str, Any]:
    values = [float(row["measurement_value"]) for row in rows]
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    sd = math.sqrt(variance)
    standardized = []
    for row in rows:
        value = float(row["measurement_value"])
        standardized.append({
            "year_ce": row["year_ce"],
            "measurement_value": value,
            "anomaly_from_selected_period_mean": round(value - mean, 8),
            "z_score": round((value - mean) / sd, 8) if sd > 0 and len(rows) >= 2 else None,
            "measurement_unit": row.get("measurement_unit"),
            "age_calBP": row.get("age_calBP"),
            "age_uncertainty_status": row.get("age_uncertainty_status"),
            "age_uncertainty_2sigma_years": row.get("age_uncertainty_2sigma_years"),
            "lower_bracketing_age_calBP": row.get("lower_bracketing_age_calBP"),
            "upper_bracketing_age_calBP": row.get("upper_bracketing_age_calBP"),
            "source_file": row.get("source_file"),
            "source_doi": row.get("source_doi"),
        })
    standardized.sort(key=lambda item: item["year_ce"])
    uncertainty_counts: dict[str, int] = defaultdict(int)
    for row in rows:
        uncertainty_counts[str(row.get("age_uncertainty_status") or "NOT_REPORTED")] += 1
    return {
        "site_id": key[0],
        "core_id": key[1],
        "proxy_id": key[2],
        "measurement_unit": rows[0].get("measurement_unit"),
        "n": len(rows),
        "mean": round(mean, 8),
        "population_sd": round(sd, 8),
        "minimum": min(values),
        "maximum": max(values),
        "standardization": (
            "selected_period_within_series_population_z_score"
            if sd > 0 and len(rows) >= 2 else "NOT_COMPUTED_INSUFFICIENT_VARIATION_OR_N"
        ),
        "chronology_uncertainty_counts": dict(sorted(uncertainty_counts.items())),
        "records": standardized,
    }


def build_regional_proxy_calculation(
    region_id: str,
    start_ce: int,
    end_ce: int,
    proxy_records: list[dict[str, Any]],
    assignments: list[dict[str, Any]],
    available_region_ids: set[str],
) -> dict[str, Any]:
    """Calculate period-scoped proxy series without inventing regional membership."""
    _valid_period(start_ce, end_ce)
    if not isinstance(region_id, str) or not region_id.strip() or region_id not in available_region_ids:
        raise ValueError("A valid region_id from the geographic registry is required.")
    if not isinstance(proxy_records, list):
        raise ValueError("Proxy observations must be supplied as a list.")

    confirmed = _assignment_index(assignments, region_id)
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    rejected = {"invalid": 0, "outside_period": 0}
    for source in proxy_records:
        if not isinstance(source, dict):
            rejected["invalid"] += 1
            continue
        try:
            age = float(source["age_calBP"])
            value = float(source["measurement_value"])
            if not math.isfinite(age) or not math.isfinite(value):
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            rejected["invalid"] += 1
            continue
        year_ce = 1950.0 - age
        if not start_ce <= year_ce <= end_ce:
            rejected["outside_period"] += 1
            continue
        key = (str(source.get("site_id", "")), str(source.get("core_id", "")), str(source.get("proxy_id", "")))
        if not all(key):
            rejected["invalid"] += 1
            continue
        row = dict(source)
        row["year_ce"] = round(year_ce, 3)
        grouped[key].append(row)

    context_series = [
        _summarize_series(key, sorted(rows, key=lambda row: row["year_ce"]))
        for key, rows in sorted(grouped.items())
    ]
    regional_series = [
        item for item in context_series
        if (item["site_id"], item["core_id"], item["proxy_id"]) in confirmed
    ]
    return {
        "schema_version": "1.0.0",
        "engine": "REGIONAL_PROXY_CALCULATION_ENGINE_V1",
        "status": (
            "REGIONAL_PROXY_CALCULATIONS_AVAILABLE"
            if regional_series else "PROXY_SERIES_CALCULATED_BUT_REGIONAL_ASSIGNMENT_UNRESOLVED"
        ),
        "region_id": region_id,
        "requested_period_ce": {"start": start_ce, "end": end_ce},
        "regional_assignment_status": (
            "CONFIRMED_ASSIGNMENTS_USED" if regional_series else "NO_CONFIRMED_PROXY_TO_REGION_ASSIGNMENTS"
        ),
        "regional_series": regional_series,
        "unassigned_comparison_series": context_series,
        "counts": {
            "source_observations_in_period": sum(len(rows) for rows in grouped.values()),
            "independent_series_in_period": len(context_series),
            "region_assigned_series": len(regional_series),
            "invalid_records_excluded": rejected["invalid"],
            "out_of_period_records_excluded": rejected["outside_period"],
        },
        "method": {
            "period_filter": "inclusive CE; year_ce = 1950 - age_calBP",
            "anomaly": "measurement minus selected-period mean within the same site/core/proxy series",
            "standardization": "population z-score within the selected period and the same independent series; only n>=2 and nonzero SD",
            "chronology": "source-reported uncertainty fields retained per observation; no posterior draws or Monte Carlo propagation are inferred",
            "interpolation": "NONE",
            "cross_archive_averaging": "NONE",
            "regional_assignment": "Only explicit CONFIRMED registry assignments enter regional_series; all other archives remain comparison context",
            "climate_conversion": "NONE; proxy units are preserved",
        },
        "scientific_status": "DESCRIPTIVE_PROXY_CALCULATION_NOT_CLIMATE_RECONSTRUCTION",
        "temperature_precipitation": {
            "status": "BLOCKED_NO_SCIENTIFICALLY_VALIDATED_TRANSFER_FUNCTION",
            "temperature_c": None,
            "precipitation_mm": None,
        },
        "limitations": [
            "Unassigned archives are not attributed to the selected region and are not combined into a regional composite.",
            "A selected-period anomaly is relative to that series' own selected-period mean, not an absolute climate anomaly.",
            "Chronology uncertainty is reported where present but not propagated as a complete age-model posterior.",
            "δ18O and δ13C retain their source units and proxy-specific interpretations; neither is a direct temperature or precipitation measurement.",
        ],
        "rejected_records": rejected,
    }
