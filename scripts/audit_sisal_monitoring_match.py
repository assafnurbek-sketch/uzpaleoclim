#!/usr/bin/env python3
"""Check whether SISAL_monv1 monitoring sites match UzPaC cave proxy archives.

The site list is metadata only. A geographic nearest neighbour is never promoted
to a monitoring match without an exact cave alias or a documented close coordinate.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SISAL_SITES = ROOT / "data/external_sources/sisal_monv1_sites_v8.2_2026-11-04.csv"
CAVES = (
    {
        "proxy_site_id": "KESANG_CAVE",
        "name": "Kesang Cave",
        "latitude": 42.8667,
        "longitude": 81.75,
        "aliases": {"kesang cave", "kesang"},
    },
    {
        "proxy_site_id": "TONNELNAYA_CAVE",
        "name": "Tonnel'naya Cave",
        "latitude": 38.4,
        "longitude": 67.23,
        "aliases": {"tonnelnaya cave", "tonnel'naya cave", "tonnelnaya"},
    },
)
COORDINATE_MATCH_TOLERANCE_KM = 5.0


def normalize_name(value: str) -> str:
    return " ".join(
        "".join(character.lower() if character.isalnum() else " " for character in value).split()
    )


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def audit(path: Path = SISAL_SITES) -> dict[str, Any]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 75:
        raise ValueError(f"Expected 75 SISAL_monv1 site metadata rows; found {len(rows)}")

    sites = []
    for row in rows:
        try:
            sites.append({
                **row,
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
            })
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Invalid SISAL site row: {row}") from exc

    results = []
    for cave in CAVES:
        aliases = {normalize_name(alias) for alias in cave["aliases"]}
        exact = [
            site for site in sites
            if normalize_name(site["site_name"]) in aliases
        ]
        distances = [
            (
                haversine_km(
                    cave["latitude"], cave["longitude"],
                    site["latitude"], site["longitude"],
                ),
                site,
            )
            for site in sites
        ]
        distances.sort(key=lambda item: item[0])
        coordinate_matches = [
            site for distance, site in distances
            if distance <= COORDINATE_MATCH_TOLERANCE_KM
        ]
        matched_ids = sorted({
            str(site["site_id"]) for site in exact + coordinate_matches
        })
        results.append({
            "proxy_site_id": cave["proxy_site_id"],
            "proxy_site_name": cave["name"],
            "exact_name_match_site_ids": sorted(str(site["site_id"]) for site in exact),
            "coordinate_match_tolerance_km": COORDINATE_MATCH_TOLERANCE_KM,
            "coordinate_match_site_ids": sorted(str(site["site_id"]) for site in coordinate_matches),
            "nearest_sisal_site": {
                "site_id": distances[0][1]["site_id"],
                "site_name": distances[0][1]["site_name"],
                "distance_km": round(distances[0][0], 3),
            },
            "status": "MATCH_CANDIDATE_REQUIRES_ORIGINAL_REFERENCE_REVIEW" if matched_ids
                      else "NO_EXACT_MONITORING_SITE_MATCH",
            "matched_site_ids": matched_ids,
        })

    return {
        "audit": "SISAL_monv1 site identity and coordinate cross-match",
        "database_doi": "10.5158/ARP/29W5J3",
        "publication_doi": "10.5194/essd-18-8667-2026",
        "site_metadata_rows": len(sites),
        "coordinate_match_tolerance_km": COORDINATE_MATCH_TOLERANCE_KM,
        "matching_rule": "Exact cave alias OR <=5 km coordinate match; nearest site alone is not a match.",
        "results": results,
        "scientific_limit": (
            "The site list is metadata only and contains no underlying drip-water or modern-carbonate "
            "measurements. A candidate match still requires original entity/reference and measurement data."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SISAL_SITES)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
