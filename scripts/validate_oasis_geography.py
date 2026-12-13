#!/usr/bin/env python3
"""Validate the national oasis geography registry and its scientific guardrails."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "oasis_geography_registry.json"
RADAR = ROOT / "data" / "oasis_source_radar.json"

REQUIRED_DIMENSIONS = {
    "elevation_relief", "hydrology", "continentality_aridity",
    "soil_properties", "vegetation_landcover", "human_water_management",
}
ALLOWED_GEOMETRY_STATUS = {
    "coarse_candidate_screening_only",
    "candidate_landscape_not_historical_oasis",
    "candidate_micro_oasis_requires_historical_sources",
    "source_derived_under_review",
    "reviewed_period_specific",
}


def validate(registry: dict, radar: dict) -> list[str]:
    errors: list[str] = []
    regions = registry.get("regions", [])
    ids = [region.get("id") for region in regions]
    if not regions or len(ids) != len(set(ids)) or any(not item for item in ids):
        errors.append("regions must have unique, non-empty stable ids")
    scope = registry.get("scope", {})
    if scope.get("country_code") != "UZ":
        errors.append("scope.country_code must be UZ")
    geometry_contract = registry.get("geometry_record_contract", {})
    required_geometry_fields = set(geometry_contract.get("required_fields", []))
    if not required_geometry_fields:
        errors.append("geometry_record_contract.required_fields must be declared")
    for region in regions:
        if region.get("geometry_status") not in ALLOWED_GEOMETRY_STATUS:
            errors.append(f"{region.get('id')}: invalid geometry_status")
        if region.get("geometry") is not None:
            metadata = region.get("geometry_metadata", {})
            missing_geometry_fields = required_geometry_fields - set(metadata)
            if missing_geometry_fields:
                errors.append(f"{region.get('id')}: geometry metadata missing {', '.join(sorted(missing_geometry_fields))}")
            if region.get("geometry_status") != "reviewed_period_specific":
                errors.append(f"{region.get('id')}: geometry cannot be populated before period-specific review")
            if metadata.get("review_status") != "reviewed_period_specific":
                errors.append(f"{region.get('id')}: geometry metadata is not reviewed")
        if not region.get("hydro_systems"):
            errors.append(f"{region.get('id')}: hydro_systems must be explicit or marked unknown")
        for key in ("elevation_m", "relief", "climate_zone", "soil", "vegetation"):
            if key not in region.get("geographic_parameters", {}):
                errors.append(f"{region.get('id')}: missing geographic parameter {key}")
    contract = registry.get("background_model_contract", {})
    dims = {item.get("id") for item in contract.get("dimensions", [])}
    if dims != REQUIRED_DIMENSIONS:
        errors.append("background_model_contract dimensions are incomplete")
    injection = contract.get("injection_policy", {})
    if injection.get("default_role") != "contextual_covariates_and_stratification":
        errors.append("background default role must remain contextual only")
    if injection.get("forbidden_default_role") != "direct_proxy_adjustment_or_unvalidated_climate_correction":
        errors.append("unvalidated proxy/climate correction must remain forbidden")
    if injection.get("missing_value_policy") != "unknown_not_zero":
        errors.append("missing values must remain unknown, not zero")
    if injection.get("coefficient_policy", "").startswith("No regional correction coefficients"):
        pass
    else:
        errors.append("regional correction coefficients require independent calibration and validation")
    topics = radar.get("search_topics", [])
    if len(topics) < 10:
        errors.append("source radar must cover a broad national and cross-disciplinary query set")
    providers = {item.get("id") for item in radar.get("providers", []) if item.get("enabled")}
    if not {"crossref", "openalex", "datacite"}.issubset(providers):
        errors.append("source radar must enable Crossref, OpenAlex and DataCite")
    if radar.get("promotion_policy", "").find("human-reviewed") < 0:
        errors.append("source promotion must require human review")
    return errors


def main() -> int:
    with REGISTRY.open(encoding="utf-8") as stream:
        registry = json.load(stream)
    with RADAR.open(encoding="utf-8") as stream:
        radar = json.load(stream)
    errors = validate(registry, radar)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(
        f"National oasis geography registry valid: {len(registry['regions'])} candidate units; "
        "historical borders and scientific model claims remain evidence-gated."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
