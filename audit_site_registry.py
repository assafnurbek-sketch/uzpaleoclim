#!/usr/bin/env python3
"""Validate the 220-site registry without inventing missing archaeological metadata."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from uzpac.site_registry import validate_crosswalk


REGISTRY = Path("data/master_220_sites.json")


def audit_registry(path: Path = REGISTRY) -> dict:
    document = json.loads(path.read_text(encoding="utf-8"))
    sites = document.get("sites")
    if not isinstance(sites, list):
        raise ValueError("Registry must contain a 'sites' array.")

    ids = [site.get("site_id") for site in sites]
    if any(not isinstance(value, int) for value in ids):
        raise ValueError("Every site must have an integer site_id.")
    duplicate_ids = sorted(site_id for site_id, count in Counter(ids).items() if count > 1)

    invalid_coordinates = []
    missing_geo_unit = []
    missing_region = []
    missing_period = []
    duplicate_names = {}
    normalized_names = {}
    for site in sites:
        site_id = site["site_id"]
        lat, lon = site.get("lat"), site.get("lon")
        if not isinstance(lat, (int, float)) or not -90 <= lat <= 90:
            invalid_coordinates.append(site_id)
        if not isinstance(lon, (int, float)) or not -180 <= lon <= 180:
            invalid_coordinates.append(site_id)
        if not str(site.get("geo_unit", "")).strip():
            missing_geo_unit.append(site_id)
        if not str(site.get("region", "")).strip():
            missing_region.append(site_id)
        if site.get("period_start_ce") in (None, "") or site.get("period_end_ce") in (None, ""):
            missing_period.append(site_id)
        key = " ".join(str(site.get("name", "")).casefold().split())
        normalized_names.setdefault(key, []).append(site_id)

    duplicate_names = {
        name: site_ids for name, site_ids in normalized_names.items()
        if name and len(site_ids) > 1
    }
    expected_count = document.get("count")
    structural_errors = []
    crosswalk_errors = []
    if path.resolve() == REGISTRY.resolve():
        crosswalk_errors = validate_crosswalk()
        if crosswalk_errors:
            structural_errors.append("canonical-to-legacy site crosswalk is invalid")
    if expected_count != len(sites):
        structural_errors.append("declared count does not match site list length")
    if duplicate_ids:
        structural_errors.append("duplicate site_id values")
    if invalid_coordinates:
        structural_errors.append("invalid or missing coordinates")

    return {
        "declared_count": expected_count,
        "actual_count": len(sites),
        "unique_site_ids": len(set(ids)),
        "structural_errors": structural_errors,
        "invalid_coordinate_site_ids": sorted(set(invalid_coordinates)),
        "missing_geo_unit_site_ids": missing_geo_unit,
        "missing_region_site_ids": missing_region,
        "missing_period_site_ids": missing_period,
        "duplicate_name_groups": duplicate_names,
        "crosswalk_errors": crosswalk_errors,
        "crosswalk_pairs_validated": 220 if not crosswalk_errors and path.resolve() == REGISTRY.resolve() else 0,
        "policy": "Missing region, geo-unit, chronology and duplicate-name values are not inferred or auto-filled.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict-metadata", action="store_true")
    parser.add_argument("--output", default="results/site_registry_audit.json")
    args = parser.parse_args()
    report = audit_registry()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["structural_errors"]:
        return 1
    if args.strict_metadata and (report["missing_geo_unit_site_ids"] or report["missing_region_site_ids"] or report["missing_period_site_ids"]):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
