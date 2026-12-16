"""Four-axis qualitative interpretation of Tonnel'naya TON-1 / TON-2 evidence.

This module deliberately does not convert speleothem proxies into temperature
or precipitation amounts. It summarizes source measurements, preserves core
identity and chronology flags, and distinguishes observed excursions from
identified climate events.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median, pstdev
from typing import Any

TONNELNAYA_QUANTITATIVE_TRANSFER = {
    "status": "DISABLED_PENDING_TARGET_SITE_CALIBRATION_AND_INDEPENDENT_VALIDATION",
    "temperature_c": False,
    "precipitation_mm": False,
    "blocked_formula_ids": ["ISO-001", "ISO-002"],
}


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    values = [float(row["measurement_value"]) for row in rows
              if row.get("measurement_value") is not None]
    ages = [float(row["age_calBP"]) for row in rows if row.get("age_calBP") is not None]
    if not values:
        return {
            "observation_count": 0, "mean": None, "median": None,
            "population_sd": None, "minimum": None, "maximum": None,
            "age_range_calBP": None,
        }
    return {
        "observation_count": len(values),
        "mean": round(sum(values) / len(values), 6),
        "median": round(median(values), 6),
        "population_sd": round(pstdev(values), 6),
        "minimum": round(min(values), 6),
        "maximum": round(max(values), 6),
        "age_range_calBP": {
            "oldest": round(max(ages), 3) if ages else None,
            "youngest": round(min(ages), 3) if ages else None,
        },
    }


def build_tonnelnaya_four_directions(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Build four evidence axes for TON-1 and TON-2 without climate-unit transfer."""
    if not isinstance(records, list):
        raise TypeError("records must be a list of proxy observations")

    ton = [
        dict(row) for row in records
        if isinstance(row, dict)
        and row.get("site_id") == "TONNELNAYA"
        and row.get("core_id") in {"TON-1", "TON-2"}
    ]
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in ton:
        grouped[(str(row["core_id"]), str(row.get("proxy_id", "UNKNOWN")))].append(row)

    series = []
    for (core_id, proxy_id), rows in sorted(grouped.items()):
        chronology = Counter(str(row.get("age_uncertainty_status", "UNKNOWN")) for row in rows)
        excursions = []
        for row in rows:
            z = row.get("within_core_z")
            if z is not None and abs(float(z)) >= 2.0:
                excursions.append({
                    "age_calBP": row.get("age_calBP"),
                    "depth_mm": row.get("depth_mm"),
                    "measurement_value": row.get("measurement_value"),
                    "within_core_z": z,
                    "age_uncertainty_status": row.get("age_uncertainty_status"),
                    "age_uncertainty_2sigma_years": row.get("age_uncertainty_2sigma_years"),
                    "source_file": row.get("source_file"),
                    "source_doi": row.get("source_doi"),
                })
        series.append({
            "core_id": core_id,
            "proxy_id": proxy_id,
            "measurement_unit": rows[0].get("measurement_unit"),
            "summary": _summary(rows),
            "chronology_status_counts": dict(sorted(chronology.items())),
            "large_standardized_excursions_abs_z_ge_2": excursions,
            "excursion_interpretation": (
                "Descriptive within-core excursions only; not independently identified climate events."
            ),
            "source_files": sorted({str(row.get("source_file")) for row in rows if row.get("source_file")}),
            "source_dois": sorted({str(row.get("source_doi")) for row in rows if row.get("source_doi")}),
        })

    by_proxy = {proxy_id: [item for item in series if item["proxy_id"] == proxy_id]
                for proxy_id in sorted({item["proxy_id"] for item in series})}
    d18o = by_proxy.get("SPELEOTHEM_DELTA18O", [])
    d13c = by_proxy.get("SPELEOTHEM_DELTA13C", [])
    sr_ca = by_proxy.get("SPELEOTHEM_SR_CA", [])
    s_ca = by_proxy.get("SPELEOTHEM_S_CA", [])

    chronology_counts: dict[str, dict[str, int]] = {}
    for core in ("TON-1", "TON-2"):
        core_rows = [row for row in ton if row.get("core_id") == core]
        chronology_counts[core] = dict(sorted(Counter(
            str(row.get("age_uncertainty_status", "UNKNOWN")) for row in core_rows
        ).items()))

    return {
        "schema_version": "1.0.0",
        "site_id": "TONNELNAYA",
        "source_cores": ["TON-1", "TON-2"],
        "analysis_kind": "QUALITATIVE_PROXY_EVIDENCE_INTERPRETATION",
        "quantitative_temperature_precipitation": dict(TONNELNAYA_QUANTITATIVE_TRANSFER),
        "directions": [
            {
                "id": "MOISTURE_SOURCE_AND_CIRCULATION",
                "title_uz": "Namlik manbasi va atmosfera sirkulyatsiyasi",
                "status": "AVAILABLE" if d18o else "NO_DATA",
                "proxy_series": d18o,
                "interpretation": (
                    "δ18Ocalcite is treated as evidence related to precipitation-water isotope composition, "
                    "moisture source/trajectory and large-scale circulation, with seasonal weighting, "
                    "local hydrology and cave-fractionation caveats. It is not a direct thermometer or rain gauge."
                ),
            },
            {
                "id": "EFFECTIVE_MOISTURE",
                "title_uz": "Samarali namlik sharoitlari",
                "status": "AVAILABLE" if d13c else "NO_DATA",
                "proxy_series": d13c,
                "interpretation": (
                    "δ13C is treated as a local hydroecological indicator affected by soil/vegetation, "
                    "effective infiltration, drip rate, CO2 degassing and prior calcite precipitation. "
                    "No universal wet/dry sign or rainfall amount is assigned."
                ),
            },
            {
                "id": "HYDROLOGICAL_VARIABILITY",
                "title_uz": "Gidrologik o‘zgaruvchanlik",
                "status": "AVAILABLE" if (d13c and sr_ca and s_ca) else "PARTIAL" if (d13c or sr_ca or s_ca) else "NO_DATA",
                "available_proxy_series": {
                    "delta13C": d13c,
                    "Sr_Ca": sr_ca,
                    "S_Ca": s_ca,
                },
                "missing_or_unintegrated_proxies": [
                    proxy for proxy, present in (
                        ("Sr/Ca", bool(sr_ca)), ("S/Ca", bool(s_ca))
                    ) if not present
                ],
                "interpretation": (
                    "Use δ13C together with Sr/Ca and S/Ca to investigate cave-water chemistry, "
                    "prior calcite precipitation and hydrological state. At present, TON Sr/Ca and S/Ca "
                    "are not integrated; δ13C-only interpretation is partial. No universal proxy sign is assumed."
                ),
            },
            {
                "id": "CLIMATE_EVENTS_AND_CHRONOLOGY",
                "title_uz": "Iqlim hodisalari va xronologiyasi",
                "status": "AVAILABLE" if ton else "NO_DATA",
                "chronology_status_counts_by_core": chronology_counts,
                "candidate_excursions_by_series": [
                    {
                        "core_id": item["core_id"],
                        "proxy_id": item["proxy_id"],
                        "observations": item["large_standardized_excursions_abs_z_ge_2"],
                    }
                    for item in series if item["large_standardized_excursions_abs_z_ge_2"]
                ],
                "known_chronology_warnings": [
                    "NOAA TON files contain 27 TON-1 and 46 TON-2 active U-Th horizons (73 total); reconcile the earlier 72-date count.",
                    "TON-2 at 1.5 mm: U-Th corrected age 691 cal yr BP (2σ 92 yr) conflicts with isotope-table age 950 cal yr BP; investigate before chronology modelling.",
                    "Hiatus boundaries must remain explicit; do not interpolate across hiatuses or extrapolate beyond dated-horizon coverage.",
                    "Source-reported marginal 2σ values are not a full age-depth posterior or cross-depth covariance model.",
                ],
                "interpretation": (
                    "Large within-core standardized excursions are reported as candidates for further comparison, "
                    "not as established climate events. Event attribution requires age-uncertainty propagation, "
                    "hiatus-aware chronology and comparison with independent archives."
                ),
            },
        ],
        "series": series,
        "method_limits": [
            "No conversion to air temperature in °C or precipitation in mm.",
            "Within-core z-scores describe relative variation and are not absolute climate units.",
            "TON-1 and TON-2 remain separate; no cross-core averaging or synthetic interpolation is performed.",
            "Observations crossing hiatuses or outside dated-horizon ranges retain their chronology status.",
        ],
        "source_provenance": {
            "publication_doi": "10.1038/srep36975",
            "dataset_doi": "10.25921/73x9-kn53",
            "noaa_study_id": "21350",
        },
    }
