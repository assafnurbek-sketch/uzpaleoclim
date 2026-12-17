#!/usr/bin/env python3
"""Download, verify and archive the published NOAA Talisman Cave F11 series.

Original NOAA bytes are preserved losslessly inside deterministic gzip files.
The 2021 series is used only as a version-comparison reference and is not mixed
into the 2024 series. No climate-variable conversion or chronology interpolation
is performed.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any


if __package__:
    from .talisman_http import read_with_retry
else:
    from talisman_http import read_with_retry

SOURCES = (
    {
        "source_id": "TALISMAN_F11_ISO_2024",
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_iso.txt",
        "filename": "tan2024-f11_iso.txt",
        "kind": "MEASURED_SPELEOTHEM_ISOTOPES",
        "expected_sha256": "58ca6b814e094be9d7d7cc649950440366b8146ced633a5d252196c632726530",
        "expected_rows": 2001,
        "expected_columns": ["depth", "age", "d18O", "d13C"],
    },
    {
        "source_id": "TALISMAN_F11_TRACE_2024",
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_trace.txt",
        "filename": "tan2024-f11_trace.txt",
        "kind": "MEASURED_SPELEOTHEM_TRACE_ELEMENT",
        "expected_sha256": "d7f9efa23ef2ab32a5effbe96c326d79be33d090da4aa0b3d9ca640a660e1b15",
        "expected_rows": 1984,
        "expected_columns": ["depth", "age", "Sr/Ca"],
    },
    {
        "source_id": "TALISMAN_F11_DROUGHT_2024",
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_drought.txt",
        "filename": "tan2024-f11_drought.txt",
        "kind": "PUBLISHED_DERIVED_PCA_INDEX",
        "expected_sha256": "76b929eb16aeadef59defd80253a107061c8ce7105a3f83254c0a55f78d84560",
        "expected_rows": 1762,
        "expected_columns": ["age", "drought_index", "detrended_drought_index"],
    },
)

LEGACY_2021 = {
    "source_id": "TALISMAN_F11_ISO_2021_LEGACY",
    "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/talisman2021f11iso-noaa.txt",
    "expected_sha256": "c9b94367f780b995febc71b8d42c52a3b637d6dae27f8f904a2a11643c7cc353",
    "expected_rows": 1458,
    "dataset_doi": "10.25921/madb-xf09",
    "publication_doi": "10.1016/j.scib.2020.10.011",
}

def download(url: str) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "UzPaC-source-import/1.0"}
    )
    payload, status, _ = read_with_retry(request, timeout=60)
    if status != 200:
        raise RuntimeError(f"Unexpected HTTP status {status}: {url}")
    return payload

def parse_noaa_text(payload: bytes) -> tuple[list[str], list[dict[str, Any]], list[dict[str, Any]]]:
    text = payload.decode("utf-8-sig")
    lines = text.splitlines()
    definitions: list[dict[str, str]] = []
    definition_indexes: list[int] = []
    for i, line in enumerate(lines):
        if line.startswith("## "):
            parts = line[3:].split("\t", 1)
            definitions.append({
                "name": parts[0].strip(),
                "definition": parts[1].strip() if len(parts) > 1 else "",
            })
            definition_indexes.append(i)
    columns = [item["name"] for item in definitions]
    if not columns:
        raise ValueError("NOAA variable declarations (##) are missing.")
    rows: list[dict[str, Any]] = []
    data_start = max(definition_indexes) + 1
    for line in lines[data_start:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        values = [value.strip() for value in stripped.split("\t")]
        if values == columns:
            continue
        if len(values) != len(columns):
            continue
        row: dict[str, Any] = {}
        for name, value in zip(columns, values):
            try:
                row[name] = float(value)
            except ValueError:
                row[name] = value
        rows.append(row)
    horizons = parse_chronology_horizons(lines)
    return columns, rows, horizons

def parse_chronology_horizons(lines: list[str]) -> list[dict[str, Any]]:
    horizons = []
    for line in lines:
        match = re.match(r"^#\s+(F11-\S+)\s+(.*)$", line)
        if not match:
            continue
        values = match.group(2).split()
        if len(values) != 20:
            raise ValueError(
                f"Unexpected F11 chronology row width for {match.group(1)}: {len(values)}"
            )
        # NOAA 2024 removed the measurement-year column and adds date_used;
        # the 2021 legacy file retains measurement year and has no date_used.
        if values[-1].lower() in {"yes", "no"}:
            age_index, sigma_index = 17, 18
            date_used = values[-1].lower() == "yes"
        else:
            age_index, sigma_index = 18, 19
            date_used = None
        horizons.append({
            "sample_id": match.group(1),
            "depth_top_mm": float(values[0]),
            "age_corr_BP1950": float(values[age_index]),
            "age_corr_2s_yr": float(values[sigma_index]),
            "date_used": date_used,
        })
    return horizons

def numeric_range(rows: list[dict[str, Any]], column: str) -> dict[str, float] | None:
    values = [row[column] for row in rows if isinstance(row.get(column), (int, float))]
    return {"min": min(values), "max": max(values)} if values else None

def exact_horizon_depth_count(rows: list[dict[str, Any]], horizons: list[dict[str, Any]]) -> int:
    depths = {round(float(row["depth"]), 6) for row in rows if isinstance(row.get("depth"), (int, float))}
    return sum(round(item["depth_top_mm"], 6) in depths for item in horizons)

def compare_legacy_rows(
    current_rows: list[dict[str, Any]], legacy_rows: list[dict[str, Any]]
) -> dict[str, Any]:
    current_by_age = {
        round(float(row["age"]), 6): row
        for row in current_rows
        if isinstance(row.get("age"), (int, float))
    }
    age_matches = 0
    d18o_exact = 0
    d13c_exact = 0
    both_exact = 0
    d18o_abs = []
    d13c_abs = []
    for row in legacy_rows:
        age = round(float(row["Age"]), 6)
        current = current_by_age.get(age)
        if current is None:
            continue
        age_matches += 1
        d18o_diff = float(row["d18O"]) - float(current["d18O"])
        d13c_diff = float(row["d13C"]) - float(current["d13C"])
        d18o_abs.append(abs(d18o_diff))
        d13c_abs.append(abs(d13c_diff))
        is18 = abs(d18o_diff) < 1e-8
        is13 = abs(d13c_diff) < 1e-8
        d18o_exact += is18
        d13c_exact += is13
        both_exact += is18 and is13
    return {
        "legacy_observations": len(legacy_rows),
        "matching_age_points": age_matches,
        "d18O_exact_value_matches": d18o_exact,
        "d13C_exact_value_matches": d13c_exact,
        "both_isotopes_exact_matches": both_exact,
        "at_least_one_isotope_value_differs": age_matches - both_exact,
        "mean_absolute_difference_d18O_permil": (
            sum(d18o_abs) / len(d18o_abs) if d18o_abs else None
        ),
        "max_absolute_difference_d18O_permil": max(d18o_abs) if d18o_abs else None,
        "mean_absolute_difference_d13C_permil": (
            sum(d13c_abs) / len(d13c_abs) if d13c_abs else None
        ),
        "max_absolute_difference_d13C_permil": max(d13c_abs) if d13c_abs else None,
        "policy": "VERSIONS_RETAINED_SEPARATELY_NO_VALUE_MERGING",
    }

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source_results = []
    parsed_by_id: dict[str, tuple[list[str], list[dict[str, Any]], list[dict[str, Any]]]] = {}
    for spec in SOURCES:
        payload = download(spec["url"])
        raw_sha = hashlib.sha256(payload).hexdigest()
        if raw_sha != spec["expected_sha256"]:
            raise ValueError(
                f"Source hash changed for {spec['source_id']}: expected "
                f"{spec['expected_sha256']}, received {raw_sha}"
            )
        columns, rows, horizons = parse_noaa_text(payload)
        if columns != spec["expected_columns"]:
            raise ValueError(f"Unexpected columns for {spec['source_id']}: {columns}")
        if len(rows) != spec["expected_rows"]:
            raise ValueError(
                f"Unexpected row count for {spec['source_id']}: {len(rows)}"
            )
        compressed = gzip.compress(payload, compresslevel=9, mtime=0)
        compressed_name = spec["filename"] + ".gz"
        compressed_path = output_dir / compressed_name
        compressed_path.write_bytes(compressed)
        parsed_by_id[spec["source_id"]] = (columns, rows, horizons)
        record = {
            "source_id": spec["source_id"],
            "source_url": spec["url"],
            "source_doi": "10.25921/wasd-k028",
            "publication_doi": "10.1073/pnas.2321645121",
            "source_kind": spec["kind"],
            "license": "CC0-1.0",
            "raw_sha256": raw_sha,
            "raw_byte_count": len(payload),
            "repository_path": f"data/external_sources/talisman2024/{compressed_name}",
            "repository_compression": "gzip; decompression reproduces original NOAA bytes",
            "repository_sha256": hashlib.sha256(compressed).hexdigest(),
            "repository_byte_count": len(compressed),
            "columns": columns,
            "variable_definitions": [
                {
                    "name": line[3:].split("\t", 1)[0].strip(),
                    "definition": line[3:].split("\t", 1)[1].strip() if "\t" in line[3:] else "",
                }
                for line in payload.decode("utf-8-sig").splitlines()
                if line.startswith("## ")
            ],
            "observation_count": len(rows),
            "age_range_cal_yr_BP": numeric_range(rows, "age"),
            "depth_range_mm": numeric_range(rows, "depth"),
            "exact_depth_matches_to_reported_u_th_horizons": (
                exact_horizon_depth_count(rows, horizons) if "depth" in columns else None
            ),
        }
        source_results.append(record)

    legacy_payload = download(LEGACY_2021["url"])
    legacy_sha = hashlib.sha256(legacy_payload).hexdigest()
    if legacy_sha != LEGACY_2021["expected_sha256"]:
        raise ValueError("Legacy 2021 NOAA source hash changed; version comparison stopped.")
    legacy_columns, legacy_rows, legacy_horizons = parse_noaa_text(legacy_payload)
    if len(legacy_rows) != LEGACY_2021["expected_rows"]:
        raise ValueError(f"Unexpected 2021 legacy row count: {len(legacy_rows)}")
    legacy_comparison = compare_legacy_rows(
        parsed_by_id["TALISMAN_F11_ISO_2024"][1], legacy_rows
    )
    if (
        legacy_comparison["matching_age_points"] != 1458
        or legacy_comparison["both_isotopes_exact_matches"] != 1352
        or legacy_comparison["at_least_one_isotope_value_differs"] != 106
    ):
        raise ValueError("Unexpected 2021/2024 source-version comparison; manual review required.")

    iso_horizons = parsed_by_id["TALISMAN_F11_ISO_2024"][2]
    if len(iso_horizons) != 33:
        raise ValueError(f"Expected 33 F11 U-Th horizons, found {len(iso_horizons)}")
    if not all(item["date_used"] is True for item in iso_horizons):
        raise ValueError("The NOAA 2024 F11 chronology table does not mark all 33 dates as used.")
    horizon_path = output_dir / "talisman_f11_u_th_horizons.csv"
    with horizon_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["sample_id", "depth_top_mm", "age_corr_BP1950", "age_corr_2s_yr", "date_used"],
        )
        writer.writeheader()
        writer.writerows(iso_horizons)

    manifest = {
        "schema_version": "1.0.0",
        "dataset_id": "UZPAC-TALISMAN-F11-TAN-2024",
        "status": "RAW_SOURCE_FILES_VERIFIED_AND_ARCHIVED",
        "site": {
            "name": "Talisman Cave",
            "country": "Kyrgyzstan",
            "region": "southeastern Fergana Valley",
            "latitude": 40.39,
            "longitude": 72.35,
            "elevation_m": 1486,
        },
        "archive": "SPELEOTHEM",
        "age_convention": "cal yr BP; present = 1950 CE",
        "publication": {
            "citation": "Tan et al. (2024), PNAS 121, e2321645121",
            "doi": "10.1073/pnas.2321645121",
            "dataset_doi": "10.25921/wasd-k028",
        },
        "source_files": source_results,
        "chronology": {
            "method_reported_in_publication": "COPRA age modelling with 5000 Monte Carlo simulations",
            "noaa_Age_Model_Method_field": "EMPTY",
            "u_th_horizon_count": len(iso_horizons),
            "horizon_uncertainty": "Source-reported marginal 2σ age_corr_2s_yr at dated horizons only",
            "horizon_table_path": horizon_path.name,
            "full_copra_age_model_posterior": "NOT_IMPORTED",
            "supplementary_posterior_file_access": "HTTP_403_NOT_RETRIEVED",
            "per_observation_uncertainty_policy": "2σ is linked only to an exact depth match; no age or uncertainty is interpolated to other samples.",
            "isotope_observations_with_exact_horizon_depth": exact_horizon_depth_count(
                parsed_by_id["TALISMAN_F11_ISO_2024"][1], iso_horizons
            ),
            "isotope_observations_without_exact_horizon_depth": (
                len(parsed_by_id["TALISMAN_F11_ISO_2024"][1])
                - exact_horizon_depth_count(parsed_by_id["TALISMAN_F11_ISO_2024"][1], iso_horizons)
            ),
        },
        "legacy_version_comparison": {
            "source_id": LEGACY_2021["source_id"],
            "source_url": LEGACY_2021["url"],
            "dataset_doi": LEGACY_2021["dataset_doi"],
            "publication_doi": LEGACY_2021["publication_doi"],
            "raw_sha256": legacy_sha,
            **legacy_comparison,
        },
        "interpretation_limits": [
            "δ18O and δ13C are measured isotope ratios in per mil VPDB, not direct temperature or precipitation measurements.",
            "Sr/Ca is retained as a trace-element ratio; it is not converted to rainfall or temperature.",
            "The published drought index is a derived PCA index and is not an independent raw proxy or precipitation in mm.",
            "Talisman Cave is a regional comparator in Kyrgyzstan, not an Axsikent or Qanqa archaeological-site measurement.",
            "The 2021 and 2024 F11 source versions are kept separate because values differ at some identical age points.",
            "The published COPRA posterior is not present in the imported NOAA files; the 33 marginal horizon uncertainties do not supply cross-depth covariance.",
        ],
        "synthetic_values_created": False,
        "interpolation_performed": False,
        "climate_variable_conversion_performed": False,
    }
    (output_dir / "source_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "status": manifest["status"],
        "stored_files": [item["repository_path"] for item in source_results],
        "horizon_count": len(iso_horizons),
        "legacy_comparison": legacy_comparison,
    }, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
