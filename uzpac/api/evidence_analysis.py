"""Read-only evidence inventory endpoints for UzPaC analysis modes.

These reports summarize registered datasets and comparison evidence. They never
run proxy-to-climate transfer functions or infer historical regional membership.
"""
from __future__ import annotations

from uzpac.science.ton_screen import screen
import json
import math
from pathlib import Path
from typing import Any

from uzpac.api.calculation_readiness import assess_calculation_readiness
from uzpac.science.exploratory_execution import EXPLORATORY_ALLOWLIST, IMPLEMENTED_FORMULAS
from uzpac.api.calibration_validation import build_calibration_validation_report
from uzpac.api.result_synthesis import synthesize_data_analysis
from uzpac.science.regional_proxy_calculation import build_regional_proxy_calculation
from scripts.build_speleothem_proxy_evidence import build_proxy_records

ROOT = Path(__file__).resolve().parents[2]


def calendar_year_fields(year_astronomical: float) -> dict[str, Any]:
    """Describe an astronomical year-axis value using historical BCE/CE notation.

    Astronomical year 0 is 1 BCE; year 1 is 1 CE. Historical calendar notation
    has no year zero. The numeric astronomical axis is retained explicitly.
    """
    value = float(year_astronomical)
    if not math.isfinite(value):
        raise ValueError("Calendar year must be finite.")
    rounded_axis = round(value, 3)
    nearest_calendar_axis_year = math.floor(rounded_axis + 0.5)
    era = "BCE" if nearest_calendar_axis_year <= 0 else "CE"
    calendar_year = 1 - nearest_calendar_axis_year if nearest_calendar_axis_year <= 0 else nearest_calendar_axis_year
    return {
        "year_astronomical": rounded_axis,
        "calendar_year": calendar_year,
        "calendar_era": era,
        "calendar_year_label": f"{calendar_year} {era}",
    }


def _load_json(relative_path: str) -> dict[str, Any]:
    path = (ROOT / relative_path).resolve()
    if ROOT not in path.parents or not path.is_file():
        raise ValueError(f"Required evidence registry is unavailable: {relative_path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Evidence registry must be a JSON object: {relative_path}")
    return value


def _classify_regional_evidence_period(
    records: list[dict[str, Any]], start_ce: int, end_ce: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Separate period-matched, out-of-period, and undated regional evidence.

    Only explicit CE bounds or machine-readable reported years are used.
    Free-text period descriptions are not guessed or converted.
    """
    matched: list[dict[str, Any]] = []
    outside: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    for source in records:
        if not isinstance(source, dict):
            continue
        record = dict(source)
        lower = record.get("period_start_ce")
        upper = record.get("period_end_ce")
        if type(lower) is int and type(upper) is int:
            if lower <= end_ce and upper >= start_ce:
                record["selected_period_status"] = "OVERLAPS_REQUESTED_CE_PERIOD"
                matched.append(record)
            else:
                record["selected_period_status"] = "OUTSIDE_REQUESTED_CE_PERIOD"
                outside.append(record)
            continue

        reported = record.get("reported_values")
        year_values = [
            value for value in reported
            if isinstance(value, dict) and type(value.get("year")) is int
        ] if isinstance(reported, list) else []
        if year_values:
            selected_values = [
                value for value in year_values
                if start_ce <= value["year"] <= end_ce
            ]
            if selected_values:
                record["reported_values"] = selected_values
                record["selected_period_status"] = "REPORTED_YEAR_WITHIN_REQUESTED_CE_PERIOD"
                matched.append(record)
            else:
                record["selected_period_status"] = "REPORTED_YEARS_OUTSIDE_REQUESTED_CE_PERIOD"
                outside.append(record)
            continue

        record["selected_period_status"] = "PERIOD_NOT_MACHINE_READABLE"
        unresolved.append(record)
    return matched, outside, unresolved


def _build_tonnelnaya_interpretation_directions(records: list[dict[str, Any]], paired=None) -> dict[str, Any]:
    """Describe the four supported interpretation directions for TON-1/TON-2.

    This is a readiness/interpretation contract, not an event detector or a
    calibrated transfer function. Missing proxy families remain explicitly missing.
    """
    ton_records = [
        row for row in records
        if row.get("site_id") == "TONNELNAYA"
        and row.get("core_id") in {"TON-1", "TON-2"}
    ]
    proxy_counts: dict[str, dict[str, int]] = {}
    chronology_counts: dict[str, dict[str, int]] = {}
    for row in ton_records:
        core_id = str(row["core_id"])
        proxy_id = str(row["proxy_id"])
        proxy_counts.setdefault(proxy_id, {})
        proxy_counts[proxy_id][core_id] = proxy_counts[proxy_id].get(core_id, 0) + 1
        chronology_status = str(row.get("age_uncertainty_status") or "NOT_REPORTED")
        chronology_counts.setdefault(chronology_status, {})
        chronology_counts[chronology_status][core_id] = chronology_counts[chronology_status].get(core_id, 0) + 1

    if paired:
        for proxy in ("SPELEOTHEM_SR_CA", "SPELEOTHEM_S_CA"):
            proxy_counts[proxy] = {core: item["n"] for core, item in paired.items()}
    available = sorted(proxy_counts)
    chronology_summary = {
        status: {
            "total": sum(per_core.values()),
            "by_core": dict(sorted(per_core.items())),
        }
        for status, per_core in sorted(chronology_counts.items())
    }
    return {
        "source_id": "TONNELNAYA_TON1_TON2",
        "evidence_label": "REGIONAL_PALEOCLIMATE_EVIDENCE",
        "status": "INTERPRETATION_FRAMEWORK_AVAILABLE_WITH_DATA_LIMITS",
        "quantitative_temperature_c": "DISABLED_PENDING_ARCHIVE_SPECIFIC_CALIBRATION_AND_INDEPENDENT_VALIDATION",
        "quantitative_precipitation_mm": "DISABLED_PENDING_ARCHIVE_SPECIFIC_CALIBRATION_AND_INDEPENDENT_VALIDATION",
        "directions": [
            {
                "id": "MOISTURE_SOURCE_AND_ATMOSPHERIC_CIRCULATION",
                "title_uz": "Namlik manbai va atmosfera sirkulyatsiyasi",
                "status": "AVAILABLE_FOR_PROXY_INTERPRETATION" if proxy_counts.get("SPELEOTHEM_DELTA18O") else "NO_REGISTERED_PROXY_DATA",
                "proxy_ids": ["SPELEOTHEM_DELTA18O"],
                "observation_counts_by_core": proxy_counts.get("SPELEOTHEM_DELTA18O", {}),
                "interpretation": "Calcite δ18O reflects precipitation-water isotope composition, moisture source and trajectory, and large-scale atmospheric circulation, with seasonality, local hydrology and cave-fractionation effects.",
                "constraints": [
                    "Not a direct local rainfall-amount gauge or air thermometer.",
                    "Interpret as regional circulation/moisture-source evidence, not a direct Axsikent or Qanqa climate measurement.",
                ],
            },
            {
                "id": "EFFECTIVE_MOISTURE_CONDITIONS",
                "title_uz": "Samarali namlik sharoitlari",
                "status": "AVAILABLE_FOR_PROXY_INTERPRETATION" if proxy_counts.get("SPELEOTHEM_DELTA13C") else "NO_REGISTERED_PROXY_DATA",
                "proxy_ids": ["SPELEOTHEM_DELTA13C"],
                "observation_counts_by_core": proxy_counts.get("SPELEOTHEM_DELTA13C", {}),
                "interpretation": "Calcite δ13C is a local hydroecological signal influenced by effective infiltration, soil and vegetation productivity, drip rate, CO2 degassing and prior calcite precipitation (PCP).",
                "constraints": [
                    "No universal positive/negative wet-dry sign is assumed.",
                    "Not a direct precipitation amount, air temperature or unique vegetation-type measurement.",
                ],
            },
            {
                "id": "HYDROLOGICAL_VARIABILITY",
                "title_uz": "Gidrologik o‘zgaruvchanlik",
                "status": (
                    "READY_FOR_MULTIPROXY_INTERPRETATION"
                    if all(proxy_id in proxy_counts for proxy_id in ("SPELEOTHEM_DELTA13C", "SPELEOTHEM_SR_CA", "SPELEOTHEM_S_CA"))
                    else "PARTIAL_TRACE_ELEMENT_DATA_NOT_REGISTERED_FOR_TONNELNAYA"
                ),
                "required_proxy_ids": ["SPELEOTHEM_DELTA13C", "SPELEOTHEM_SR_CA", "SPELEOTHEM_S_CA"],
                "available_proxy_ids": [
                    proxy_id for proxy_id in ("SPELEOTHEM_DELTA13C", "SPELEOTHEM_SR_CA", "SPELEOTHEM_S_CA")
                    if proxy_id in proxy_counts
                ],
                "missing_proxy_ids": [
                    proxy_id for proxy_id in ("SPELEOTHEM_DELTA13C", "SPELEOTHEM_SR_CA", "SPELEOTHEM_S_CA")
                    if proxy_id not in proxy_counts
                ],
                "observation_counts_by_proxy": {
                    proxy_id: proxy_counts[proxy_id]
                    for proxy_id in ("SPELEOTHEM_DELTA13C", "SPELEOTHEM_SR_CA", "SPELEOTHEM_S_CA")
                    if proxy_id in proxy_counts
                },
                "interpretation": "Joint δ13C, Sr/Ca and S/Ca evidence can help assess cave-water chemistry, PCP and hydrological-state variability.",
                "constraints": [
                    "For screened joint measurements use ton_paired_evidence. Standalone series counts exclude paired trace measurements.",
                    "δ13C alone is not a substitute for the missing trace-element series.",
                ],
            },
            {
                "id": "CLIMATE_EVENTS_AND_CHRONOLOGY",
                "title_uz": "Iqlim hodisalari va xronologiyasi",
                "status": "CHRONOLOGY_AVAILABLE_WITH_HIATUS_AND_UNCERTAINTY_LIMITS",
                "proxy_ids": available,
                "chronology_status_counts": chronology_summary,
                "interpretation": "Identify candidate excursions, trends and stable intervals in each core/proxy series, then assess whether they are chronologically robust and consistent with independent archives.",
                "constraints": [
                    "Propagate reported age uncertainty before assigning event timing or duration.",
                    "Do not interpolate across hiatuses or extrapolate beyond dated-horizon coverage.",
                    "Bracketed samples without propagated uncertainty must remain explicitly lower-confidence.",
                    "A proxy excursion is not automatically a named or region-wide climate event.",
                ],
            },
        ],
        "available_proxy_ids": available,
        "observation_counts_by_proxy_and_core": proxy_counts,
        "chronology_status_counts": chronology_summary,
        "analysis_scope": "REGIONAL_ARCHIVE_EVIDENCE_NOT_SITE_SPECIFIC_CLIMATE_RECONSTRUCTION",
    }


def build_speleothem_proxy_evidence(
    start_ce: int | None = None,
    end_ce: int | None = None,
) -> dict[str, Any]:
    """Return descriptive proxy evidence for an optional inclusive astronomical-year window.

    With no period supplied, all published observations are included. Each
    core/proxy series (isotopes and trace elements) remains independent; this
    is not a climate reconstruction or a proxy-to-climate transfer function.
    """
    if (start_ce is None) != (end_ce is None):
        raise ValueError("Provide both calendar-year bounds, or leave both empty for the full archive.")
    if start_ce is not None and (
        type(start_ce) is not int or type(end_ce) is not int or start_ce > end_ce
    ):
        raise ValueError("A valid inclusive calendar-year interval is required (astronomical year numbering).")

    records, manifest = build_proxy_records(ROOT)
    selected = []
    counts: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for source_record in records:
        year_astronomical = 1950.0 - float(source_record["age_calBP"])
        if start_ce is None or start_ce <= year_astronomical <= end_ce:
            row = dict(source_record)
            row.update(calendar_year_fields(year_astronomical))
            # Compatibility alias: this signed value is astronomical numbering, not CE-only.
            row["year_CE"] = row["year_astronomical"]
            selected.append(row)
            key = (row["site_id"], row["core_id"], row["proxy_id"])
            counts.setdefault(key, []).append(row)

    # Stable chronological ordering makes exports and API responses reproducible.
    selected.sort(key=lambda row: (
        row["year_astronomical"], row["site_id"], row["core_id"], row["proxy_id"],
        str(row.get("sample_id", "")),
    ))

    series = []
    for source_series in manifest["series"]:
        key = (
            source_series["site_id"],
            source_series["core_id"],
            source_series["proxy_id"],
        )
        rows = counts.get(key, [])
        values = [float(row["measurement_value"]) for row in rows]
        if values:
            mean_value = sum(values) / len(values)
            population_sd = (
                sum((value - mean_value) ** 2 for value in values) / len(values)
            ) ** 0.5
            year_values = [float(row["year_astronomical"]) for row in rows]
            selected_period = {
                "start": round(min(year_values), 3),
                "end": round(max(year_values), 3),
            }
        else:
            mean_value = population_sd = None
            selected_period = None
        available_start = 1950.0 - float(source_series["age_max_calBP"])
        available_end = 1950.0 - float(source_series["age_min_calBP"])
        series.append({
            "site_id": source_series["site_id"],
            "core_id": source_series["core_id"],
            "proxy_id": source_series["proxy_id"],
            "measurement_unit": source_series["measurement_unit"],
            "available_observations": source_series["n"],
            "available_period_ce": {
                "start": round(available_start, 3),
                "end": round(available_end, 3),
            },
            "selected_observations": len(rows),
            "selected_period_ce": selected_period,
            "mean_value": round(mean_value, 8) if mean_value is not None else None,
            "population_sd": round(population_sd, 8) if population_sd is not None else None,
            "minimum_value": min(values) if values else None,
            "maximum_value": max(values) if values else None,
        })

    series.sort(key=lambda item: (
        item["site_id"], item["core_id"], item["proxy_id"]
    ))
    all_starts = [item["available_period_ce"]["start"] for item in series]
    all_ends = [item["available_period_ce"]["end"] for item in series]
    paired = screen(ROOT, selected)
    return {
        "analysis_kind": "DESCRIPTIVE_SPELEOTHEM_PROXY_INVENTORY",
        "status": "AVAILABLE_FOR_PALEO_PROXY_INTERPRETATION",
        "requested_period_ce": (
            {"start": start_ce, "end": end_ce} if start_ce is not None else None
        ),
        "archive_coverage_ce_envelope": {
            "start": min(all_starts),
            "end": max(all_ends),
            "note": "Union envelope across independent series; it does not imply continuous coverage.",
        },
        "proxy_use_status": "ALLOWED_WITH_EXPLICIT_PROXY_INTERPRETATION_AND_CHRONOLOGY_LIMITS",
        "instrumental_transfer_calibration": "PENDING_TARGET_SITE_MODERN_MONITORING_AND_INDEPENDENT_VALIDATION",
        "source_specific_quantitative_transfer": {
            "source_id": "TONNELNAYA_TON1_TON2",
            "temperature_c": "DISABLED_PENDING_ARCHIVE_SPECIFIC_CALIBRATION_AND_INDEPENDENT_VALIDATION",
            "precipitation_mm": "DISABLED_PENDING_ARCHIVE_SPECIFIC_CALIBRATION_AND_INDEPENDENT_VALIDATION",
            "blocked_formula_ids": ["ISO-001", "ISO-002"],
            "proxy_evidence_use": "ALLOWED_WITH_EXPLICIT_INTERPRETATION_AND_CHRONOLOGY_LIMITS",
            "reason": "TON δ18O is not a direct thermometer or rain gauge; TON δ13C and trace elements are not universal direct precipitation-amount transfers.",
        },
        "scientifically_calibrated_transfer_functions": 0,
        "total_source_observations": manifest["observation_count"],
        "total_core_proxy_series": len(manifest["series"]),
        "total_core_isotope_series": sum(
            1 for item in manifest["series"]
            if item["proxy_id"] in {"SPELEOTHEM_DELTA18O", "SPELEOTHEM_DELTA13C"}
        ),
        "requested_period_observations": len(selected),
        "calendar_convention": {
            "year_axis": "astronomical_year_numbering",
            "mapping": "1 BCE = 0; 1 CE = 1; no historical year zero; calendar labels round to the nearest whole year",
            "legacy_field": "year_CE is retained in JSON records as a deprecated signed astronomical-year alias; CSV exports use year_astronomical and calendar_year_label.",
        },
        "series": series,
        "records": selected,
        "manifest": manifest,
        "interpretation_directions": _build_tonnelnaya_interpretation_directions(selected, paired["cores"]),
        "ton_paired_evidence": paired,
        "interpretation_note": (
            "δ18O is precipitation-isotope/moisture-source and circulation evidence; "
            "δ13C is local hydroecological evidence; Sr/Ca is a trace-element ratio "
            "affected by cave-water chemistry and PCP. Descriptive statistics retain "
            "each core/proxy separately and are not direct °C or mm values."
        ),
    }

def build_regional_proxy_analysis(region_id: str, start_ce: int, end_ce: int) -> dict[str, Any]:
    """Run period-scoped independent proxy calculations for a selected region."""
    geography = _load_json("data/oasis_geography_registry.json")
    regions = geography.get("regions", [])
    region_ids = {
        item.get("id") for item in regions
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    assignment_registry = _load_json("data/regional_proxy_assignments.json")
    assignments = assignment_registry.get("assignments")
    if not isinstance(assignments, list):
        raise ValueError("Regional proxy assignment registry is invalid.")
    evidence = build_speleothem_proxy_evidence(start_ce, end_ce)
    result = build_regional_proxy_calculation(
        region_id=region_id,
        start_ce=start_ce,
        end_ce=end_ce,
        proxy_records=evidence["records"],
        assignments=assignments,
        available_region_ids=region_ids,
    )
    result["source_manifest"] = {
        "product_id": evidence["manifest"]["product_id"],
        "source_publication": evidence["manifest"]["source_publication"],
        "source_publications": evidence["manifest"]["source_publications"],
        "total_source_observations": evidence["total_source_observations"],
        "series_count": evidence["total_core_proxy_series"],
        "isotope_series_count": evidence["total_core_isotope_series"],
        "source_files": sorted({
            row.get("source_file") for row in evidence["records"] if row.get("source_file")
        }),
    }
    result["assignment_registry_status"] = (
        "NO_CONFIRMED_ASSIGNMENTS_REGISTERED"
        if not assignments else "ASSIGNMENTS_REQUIRE_STATUS_AND_REGION_VALIDATION"
    )
    return result


def build_data_analysis(start_ce: int, end_ce: int) -> dict[str, Any]:
    """Return descriptive dataset statistics and formula diagnostics only."""
    if type(start_ce) is not int or type(end_ce) is not int or start_ce > end_ce:
        raise ValueError("A valid inclusive calendar-year interval is required (astronomical year numbering).")
    query = {
        "mode": ["data_analysis"],
        "start": [str(start_ce)],
        "end": [str(end_ce)],
        "explicit_opt_in": ["false"],
        "inputs_verified": ["false"],
    }
    result = assess_calculation_readiness(query)
    result["analysis_kind"] = "DESCRIPTIVE_DATA_INVENTORY"
    result["scientific_reconstruction"] = False
    result["calculation_executed"] = False
    result["legacy_reconstruction_used"] = False
    inventory = result.get("data_analysis", {})
    if isinstance(inventory.get("datasets"), list):
        inventory["datasets"].sort(
            key=lambda item: str(item.get("dataset_id", ""))
        )
    result["ml_readiness"] = build_ml_readiness()
    result["calibration_validation"] = build_calibration_validation_report()
    # Speleothem evidence is an independent archive inventory. Its period
    # filter belongs to the dedicated speleothem panel, not the site-analysis
    # window supplied to this endpoint.
    proxy_evidence = build_speleothem_proxy_evidence(start_ce, end_ce)
    result["speleothem_proxy_evidence"] = {
        key: value for key, value in proxy_evidence.items() if key not in {"records", "manifest"}
    }
    formula_summary = result.get("data_analysis", {}).get("formula_registry", {})
    formula_summary["exploratory_allowlisted_count"] = len(EXPLORATORY_ALLOWLIST)
    formula_summary["runtime_implemented_count"] = len(IMPLEMENTED_FORMULAS)
    formula_summary["runtime_unimplemented_count"] = len(EXPLORATORY_ALLOWLIST - IMPLEMENTED_FORMULAS)
    formula_summary["exploratory_allowlisted_ids"] = sorted(EXPLORATORY_ALLOWLIST)
    formula_summary["runtime_implemented_ids"] = sorted(IMPLEMENTED_FORMULAS)
    result["analysis_conclusion"] = synthesize_data_analysis(result)
    return result


def build_oasis_comparison(start_ce: int, end_ce: int) -> dict[str, Any]:
    """Compare evidence availability across registered Central Asian regions.

    This is an evidence/readiness comparison, not a numerical climate ranking.
    """
    if type(start_ce) is not int or type(end_ce) is not int or start_ce > end_ce:
        raise ValueError("A valid inclusive calendar-year interval is required (astronomical year numbering).")

    registry = _load_json("data/oasis_comparison_registry.json")
    geography_registry = _load_json("data/oasis_geography_registry.json")
    map_catalog = _load_json("data/oasis_historical_map_catalog.json")
    regional_evidence = _load_json("data/oasis_regional_evidence_register.json")
    sites_path = (ROOT / "data/uzb_archaeological_sites.json").resolve()
    if ROOT not in sites_path.parents or not sites_path.is_file():
        raise ValueError("Archaeological site registry is unavailable.")
    site_records = json.loads(sites_path.read_text(encoding="utf-8"))
    geography_by_id = {
        item.get("id"): item for item in geography_registry.get("regions", [])
        if isinstance(item, dict) and item.get("id")
    }
    groups = registry.get("evidence_groups")
    configured_units = registry.get("comparison_units")
    geography_units = geography_registry.get("regions")
    if not isinstance(groups, list) or not isinstance(configured_units, list) or not isinstance(geography_units, list):
        raise ValueError("Oasis comparison registry is missing comparison units or evidence groups.")
    # The geography registry is the open-ended national inventory. The older
    # comparison registry only contains two initial case studies; do not let
    # that pilot list hard-code the platform's available regions.
    configured_by_id = {item.get("id"): item for item in configured_units if isinstance(item, dict) and item.get("id")}
    units = []
    for geography_unit in geography_units:
        if not isinstance(geography_unit, dict) or not geography_unit.get("id"):
            continue
        configured = configured_by_id.get(geography_unit["id"], {})
        units.append({
            **geography_unit,
            **configured,
            "id": geography_unit["id"],
            "name": configured.get("name") or {
                "uz": geography_unit.get("name_uz", geography_unit["id"]),
                "en": geography_unit.get("name_en", geography_unit["id"]),
            },
            "unit_type": configured.get("unit_type") or geography_unit.get("unit_type", "historical_region"),
            "current_region_geometry_status": configured.get("current_region_geometry_status") or geography_unit.get("geometry_status", "not_documented"),
            "site_membership_status": configured.get("site_membership_status") or geography_unit.get("site_membership_status", "unresolved"),
            "hydrology_summary": configured.get("hydrology_summary") or geography_unit.get("hydro_systems", []),
            "notes": configured.get("notes", []),
        })

    analysis_payload = build_data_analysis(start_ce, end_ce)
    inventory = analysis_payload["data_analysis"]
    datasets = inventory.get("datasets", [])
    formula_registry = _load_json("data/formula_registry.json")
    formulas = formula_registry.get("formulas", [])
    exploratory_ids = [
        item.get("id") for item in formulas
        if isinstance(item, dict)
        and item.get("mode_permissions", {}).get("exploratory_reconstruction") == "ALLOW_LABELLED"
    ]

    evidence_by_id = {
        item.get("id"): item for item in groups if isinstance(item, dict) and item.get("id")
    }
    comparison_units = []
    for unit in units:
        if not isinstance(unit, dict):
            continue
        unit_id = unit.get("id")
        notes = unit.get("notes", [])
        candidate_sites = [
            {
                "site_id": site.get("site_id"),
                "name": site.get("name"),
                "latitude": site.get("lat"),
                "longitude": site.get("lon"),
                "site_type": site.get("type"),
                "candidate_region_ids": site.get("candidate_region_ids", []),
                "membership_status": "UNRESOLVED_CANDIDATE_ONLY",
                "source_reference": site.get("classification_source", {}).get("reference"),
                "citation_status": site.get("classification_source", {}).get("citation_status"),
                "classification_note": site.get("classification_note"),
            }
            for site in site_records
            if isinstance(site, dict)
            and unit_id in (site.get("candidate_region_ids") or [])
        ]
        candidate_sites.sort(key=lambda item: str(item.get("site_id", "")))
        geographic_record = geography_by_id.get(unit_id, {})
        comparison_units.append({
            "id": unit_id,
            "name": unit.get("name"),
            "unit_type": unit.get("unit_type"),
            "site_membership_status": unit.get("site_membership_status", "unresolved"),
            "historical_period_scope": unit.get("historical_period_scope", "not_yet_fixed"),
            "geometry_status": unit.get("current_region_geometry_status", "not_documented"),
            "confirmed_polygon_available": bool(unit.get("confirmed_polygon")),
            "hydrology_summary": unit.get("hydrology_summary"),
            "geographic_context": {
                "hydro_systems": geographic_record.get("hydro_systems", []),
                "geographic_parameters": geographic_record.get("geographic_parameters", {}),
                "source_ids": geographic_record.get("source_ids", []),
            },
            "site_candidates": candidate_sites,
            "notes": notes,
            "evidence_groups": [
                {
                    "id": group_id,
                    "status": evidence_by_id.get(group_id, {}).get("status", "NOT_REGISTERED"),
                    "acceptance_rule": evidence_by_id.get(group_id, {}).get("acceptance_rule"),
                }
                for group_id in (
                    "historical_geography", "gis_geometry", "site_membership",
                    "climate_hydrology_soil", "proxy_and_chronology", "common_time_window"
                )
            ],
            "numeric_regional_comparison": "BLOCKED_UNTIL_REGIONALLY_ASSIGNED_EVIDENCE_EXISTS",
        })

    # Dataset records remain unassigned unless the source registry explicitly
    # supplies a region identifier. Coordinate-box candidates are not promoted.
    dataset_evidence = []
    for item in datasets:
        if not isinstance(item, dict):
            continue
        dataset_evidence.append({
            "dataset_id": item.get("dataset_id"),
            "path": item.get("path"),
            "provenance_class": item.get("provenance_class"),
            "status": item.get("status"),
            "coverage_for_requested_period": item.get("coverage_for_requested_period"),
            "nominal_coverage": item.get("nominal_coverage"),
            "region_assignment": (
                item.get("region_id") if item.get("region_id") else "NOT_ESTABLISHED"
            ),
            "known_issues": item.get("known_issues", []),
        })

    dataset_evidence.sort(key=lambda item: str(item.get("dataset_id", "")))
    relevant_regional_records = [
        item for item in regional_evidence.get("records", [])
        if isinstance(item, dict)
        and set(item.get("region_ids", [])) & {unit.get("id") for unit in comparison_units}
    ]
    regional_records, regional_outside_period, regional_period_unresolved = (
        _classify_regional_evidence_period(relevant_regional_records, start_ce, end_ce)
    )
    for collection in (regional_records, regional_outside_period, regional_period_unresolved):
        collection.sort(key=lambda item: str(item.get("id", "")))

    oasis_result = {
        "analysis_kind": "CROSS_OASIS_EVIDENCE_COMPARISON",
        "status": "EVIDENCE_INVENTORY_ONLY",
        "scientific_status": "NOT_SCIENTIFICALLY_VALIDATED",
        "requested_period_ce": {"start": start_ce, "end": end_ce},
        "comparison_registry": {
            "id": registry.get("registry_id"),
            "status": registry.get("status"),
            "updated_at": registry.get("updated_at"),
            "purpose": registry.get("purpose"),
        },
        "comparison_units": comparison_units,
        "source_catalog": registry.get("source_catalog", []),
        "regional_evidence_records": regional_records,
        "regional_evidence_outside_requested_period": regional_outside_period,
        "regional_evidence_period_unresolved": regional_period_unresolved,
        "regional_evidence_period_counts": {
            "matched": len(regional_records),
            "outside": len(regional_outside_period),
            "period_unresolved": len(regional_period_unresolved),
        },
        "historical_map_catalog": map_catalog.get("records", []),
        "historical_map_catalog_status": map_catalog.get("status"),
        "evidence_groups": [
            {
                "id": item.get("id"),
                "status": item.get("status"),
                "acceptance_rule": item.get("acceptance_rule"),
            }
            for item in groups if isinstance(item, dict)
        ],
        "dataset_evidence": dataset_evidence,
        "formula_registry": {
            "formula_count": formula_registry.get("formula_count"),
            "exploratory_allowlisted_ids": exploratory_ids,
            "scientifically_verified_count": sum(
                1 for item in formulas
                if isinstance(item, dict) and item.get("status") == "SCIENTIFICALLY_VERIFIED"
            ),
        },
        "comparison_allowed": False,
        "reason": (
            "The registry does not establish authoritative period-specific oasis polygons, "
            "cited site membership, regionally assigned proxy series, or a verified common "
            "time window. A numerical climate ranking would therefore be unsupported."
        ),
        "dataset_interpretation": inventory.get("interpretation"),
        "legacy_model_outputs_used": False,
    }
    oasis_result["analysis_conclusion"] = synthesize_data_analysis({
        **analysis_payload,
        "oasis_comparison": oasis_result,
    })
    return oasis_result


def build_ml_readiness() -> dict[str, Any]:
    """Report the current real-data ML gate without fabricating a training matrix."""
    datasets = _load_json("data/dataset_registry.json").get("datasets", [])
    calibration = _load_json("data/calibration_registry.json")
    calibration_policy = calibration.get("policy", {})
    candidates = [
        item for item in datasets
        if isinstance(item, dict) and item.get("dataset_id") == "UZPAC-ERA5-DAILY-SITES-1950-2025"
    ]
    blockers = [
        "No verified, complete target-plus-feature training matrix is registered in the repository.",
        "The site ERA5 daily acquisition artifact is recorded as pending, not as a verified repository input.",
        "Legacy ERA5 daily/annual/seasonal caches are explicitly marked NOT_VERIFIED and are not eligible for ML training.",
        "Published cave proxy series are available for proxy-based paleo interpretation with chronology limits, but they cannot be treated as direct instrumental targets or converted to absolute climate values without site-specific transfer calibration.",
    ]
    return {
        "status": "BLOCKED_NO_VERIFIED_TRAINING_MATRIX",
        "models_available_in_pipeline": ["RandomForestRegressor", "GradientBoostingRegressor", "GaussianProcessRegressor"],
        "benchmark_pipeline": "uzpac.science.ml_benchmark.benchmark_exploratory_models",
        "training_matrix_available": False,
        "scientifically_calibrated_models": calibration_policy.get("scientifically_calibrated_models", 0),
        "scientific_approval": False,
        "candidate_acquisition_records": candidates,
        "blockers": blockers,
        "claim_level": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        "note": (
            "The leakage-aware benchmark code and readiness checks exist, but no repository-verified "
            "training matrix is available. The API does not substitute synthetic test data."
        ),
    }
