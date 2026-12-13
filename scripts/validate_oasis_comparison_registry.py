#!/usr/bin/env python3
"""Validate the Case 3 oasis-comparison evidence registry without promoting candidates."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "oasis_comparison_registry.json"
REGION_CATALOG = ROOT / "data" / "archaeological_regions.json"
SITES = ROOT / "data" / "uzb_archaeological_sites.json"

REQUIRED_GROUPS = {
    "historical_geography", "gis_geometry", "site_membership",
    "climate_hydrology_soil", "proxy_and_chronology", "common_time_window",
}
REQUIRED_UNITS = {"fergana_valley", "tashkent_oasis"}


def load_json(path: Path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def validate_registry(registry: dict, regions: dict, sites: list) -> list[str]:
    errors: list[str] = []
    units = {item.get("id"): item for item in registry.get("comparison_units", [])}
    if set(units) != REQUIRED_UNITS:
        errors.append("comparison_units must contain exactly Fergana Valley and Tashkent Oasis")
    groups = {item.get("id"): item for item in registry.get("evidence_groups", [])}
    if set(groups) != REQUIRED_GROUPS:
        errors.append("evidence_groups are incomplete or contain unexpected identifiers")

    catalog = {item.get("id"): item for item in regions.get("regions", [])}
    for unit_id in REQUIRED_UNITS:
        unit = units.get(unit_id)
        if not unit:
            continue
        catalog_entry = catalog.get(unit_id)
        if not catalog_entry:
            errors.append(f"{unit_id}: missing archaeological_regions.json entry")
            continue
        if catalog_entry.get("geometry_status") != "coarse_candidate_screening_only":
            errors.append(f"{unit_id}: expected candidate-only geometry status")
        if unit.get("confirmed_polygon") is not None:
            errors.append(f"{unit_id}: unreviewed confirmed_polygon must remain null")
        if unit.get("current_region_geometry_status") != "coarse_candidate_screening_only":
            errors.append(f"{unit_id}: comparison unit must remain candidate-only")

    ids = [site.get("site_id") for site in sites]
    if len(ids) != len(set(ids)):
        errors.append("site registry contains duplicate immutable site_id values")
    for site in sites:
        if site.get("region_id") and not site.get("classification_source", {}).get("reference"):
            errors.append(f"{site.get('site_id')}: confirmed region lacks a source reference")

    gates = registry.get("decision_gates", {})
    for key in ("oasis_ranking", "climate_superiority_claim", "historical_border_claim"):
        if gates.get(key) != "BLOCKED":
            errors.append(f"decision gate {key} must remain BLOCKED")
    if gates.get("site_region_assignment") != "BLOCKED_UNLESS_CITED":
        errors.append("site_region_assignment gate must require citations")
    return errors


def main() -> int:
    registry = load_json(REGISTRY)
    regions = load_json(REGION_CATALOG)
    sites = load_json(SITES)
    errors = validate_registry(registry, regions, sites)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(
        "Case 3 registry valid: 2 comparison units; "
        f"{len(registry['evidence_groups'])} evidence groups; "
        f"{len(sites)} archaeological sites; scientific claims remain gated."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
