#!/usr/bin/env python3
"""Compare the published 2021 and 2024 NOAA F11 U-Th chronology tables.

This is a source-version reconciliation only. It does not construct an age-depth
model, interpolate ages, or assign dated-horizon uncertainty to proxy samples.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

SOURCES = {
    "2021": {
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/talisman2021f11iso-noaa.txt",
        "doi": "10.25921/madb-xf09",
        "collection": "Talisman2021F11isotope",
    },
    "2024": {
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_iso.txt",
        "doi": "10.25921/wasd-k028",
        "collection": "F11_iso",
    },
}
EXCLUDED_VERSION_FIELDS = {"meas_yr", "date_used"}


class ChronologyReconciliationError(ValueError):
    """Raised when an NOAA chronology table is missing or malformed."""


def fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "UzPaC-F11-chronology-reconciliation/1.0"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"NOAA returned HTTP {response.status}: {url}")
        return response.read()


def parse_chronology(text: str) -> tuple[list[str], list[dict[str, str]]]:
    lines = text.splitlines()
    header: list[str] | None = None
    rows: list[dict[str, str]] = []
    in_table = False

    for raw_line in lines:
        line = raw_line.strip()
        if not line.startswith("#"):
            if in_table and line:
                break
            continue
        tokens = line.lstrip("# ").split()
        if tokens and tokens[0] == "samp_id":
            header = tokens
            in_table = True
            continue
        if in_table and tokens and re.fullmatch(r"F11-[A-Za-z0-9]+", tokens[0]):
            if len(tokens) != len(header or []):
                raise ChronologyReconciliationError(
                    f"Malformed chronology row {tokens[0]}: "
                    f"{len(tokens)} fields, expected {len(header or [])}"
                )
            rows.append(dict(zip(header or [], tokens)))
            continue
        if in_table and tokens and tokens[0] != "F11-":
            # NOAA starts the next section with a separator or section heading.
            if tokens[0].startswith("---") or tokens[0] == "Variables":
                break

    if not header:
        raise ChronologyReconciliationError("NOAA chronology header not found")
    if len(rows) != 33:
        raise ChronologyReconciliationError(
            f"Expected 33 F11 dated horizons, found {len(rows)}"
        )
    required = {
        "samp_id", "depth_top_mm", "age_corr_BP1950", "age_corr_2s_yr"
    }
    missing = required.difference(header)
    if missing:
        raise ChronologyReconciliationError(
            f"Chronology header missing required fields: {sorted(missing)}"
        )
    return header, rows


def compare_versions(text_2021: str, text_2024: str) -> dict[str, Any]:
    header_2021, rows_2021 = parse_chronology(text_2021)
    header_2024, rows_2024 = parse_chronology(text_2024)

    common_fields = [
        field for field in header_2021
        if field in header_2024 and field not in EXCLUDED_VERSION_FIELDS
    ]
    if not {"samp_id", "depth_top_mm", "age_corr_BP1950", "age_corr_2s_yr"}.issubset(common_fields):
        raise ChronologyReconciliationError("Required shared chronology fields unavailable")

    indexed_2021 = {row["samp_id"]: row for row in rows_2021}
    indexed_2024 = {row["samp_id"]: row for row in rows_2024}
    if set(indexed_2021) != set(indexed_2024):
        raise ChronologyReconciliationError("Dated-horizon sample IDs differ between versions")

    mismatches = []
    for sample_id in sorted(indexed_2021):
        for field in common_fields:
            left, right = indexed_2021[sample_id][field], indexed_2024[sample_id][field]
            try:
                equal = Decimal(left) == Decimal(right)
            except InvalidOperation:
                equal = left == right
            if not equal:
                mismatches.append({
                    "sample_id": sample_id,
                    "field": field,
                    "2021": left,
                    "2024": right,
                })

    return {
        "comparison_id": "UZPAC-TALISMAN-F11-CHRONOLOGY-VERSION-CHECK-001",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sources": SOURCES,
        "dated_horizon_count_2021": len(rows_2021),
        "dated_horizon_count_2024": len(rows_2024),
        "shared_fields_compared": common_fields,
        "version_specific_fields_excluded": {
            "2021": [field for field in header_2021 if field not in header_2024],
            "2024": [field for field in header_2024 if field not in header_2021],
        },
        "matched_horizon_count": len(rows_2021) if not mismatches else None,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "interpretation": (
            "Shared dated-horizon fields match exactly after numeric normalization."
            if not mismatches else
            "Source versions differ in shared chronology fields; no automatic reconciliation."
        ),
        "limits": [
            "This compares dated-horizon metadata only, not the full proxy observations.",
            "Marginal 2σ values are not per-observation age uncertainties.",
            "No COPRA posterior, cross-depth covariance, or age-depth ensemble is reconstructed.",
            "No age interpolation, resampling, or proxy-to-climate conversion is performed.",
        ],
    }


def write_outputs(result: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "f11_chronology_version_reconciliation.json"
    json_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    csv_path = output_dir / "f11_chronology_version_mismatches.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["sample_id", "field", "2021", "2024"]
        )
        writer.writeheader()
        writer.writerows(result["mismatches"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("reports/case22"))
    args = parser.parse_args()
    try:
        source_texts = {
            version: fetch(source["url"]).decode("utf-8-sig")
            for version, source in SOURCES.items()
        }
        result = compare_versions(source_texts["2021"], source_texts["2024"])
        write_outputs(result, args.output_dir)
    except (
        OSError, UnicodeError, urllib.error.URLError,
        ChronologyReconciliationError, RuntimeError,
    ) as exc:
        print(f"F11 chronology reconciliation stopped safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"Compared {result['dated_horizon_count_2021']} dated horizons; "
        f"shared-field mismatches: {result['mismatch_count']}."
    )
    return 0 if result["mismatch_count"] == 0 else 3


if __name__ == "__main__":
    raise SystemExit(main())
