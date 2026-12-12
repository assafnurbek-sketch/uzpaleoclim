#!/usr/bin/env python3
"""Fetch and parse the fixed NOAA PAGES2k v2.0.0 Kyrgyz tree-ring references."""
from __future__ import annotations

import argparse
import csv
import json
import io
import math
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from .run_phase3_tree_ring_calibration import http_get, sha256_bytes
except ImportError:  # Direct execution from the scripts/ directory.
    from run_phase3_tree_ring_calibration import http_get, sha256_bytes

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = (
    "https://www.ncei.noaa.gov/pub/data/paleo/pages2k/"
    "pages2k-temperature-v2-2017/data-version-2.0.0/"
)
RECORDS = {
    "KYRG002": "Asi-KYRG002.Esper.2007",
    "KYRG003": "Asi-KYRG003.Esper.2007",
    "KYRG004": "Asi-KYRG004.Esper.2007",
    "KYRG005": "Asi-KYRG005.Esper.2007",
    "KYRG007": "Asi-KYRG007.Esper.2007",
    "KYRG008": "Asi-KYRG008.Shiyatov.2013",
    "KYRG009": "Asi-KYRG009.Shiyatov.2013",
    "KYRG010": "Asi-KYRG010.Shiyatov.2013",
    "KYRG011": "Asi-KYRG011.Shiyatov.2013",
    "KYRG012": "Asi-KYRG012.Solomina.2013",
    "KYRG013": "Asi-KYRG013.Solomina.2013",
    "KYRG014": "Asi-KYRG014.Solomina.2013",
    "KYRG015": "Asi-KYRG015.Solomina.2013",
}


def _float_or_none(value: str | None) -> float | None:
    try:
        result = float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def parse_noaa_paleo_text(text: str) -> tuple[dict[str, Any], dict[str, Any], list[tuple[int, float]]]:
    """Parse NOAA/WDS-Paleo text metadata and its first proxy data column."""
    metadata: dict[str, Any] = {}
    variable_definitions: dict[str, dict[str, Any]] = {}
    data: list[tuple[int, float]] = []
    data_started = False

    for line in text.splitlines():
        if line.startswith("##"):
            parts = line[2:].split("\t", 1)
            if len(parts) == 2:
                variable_name, definition = parts
                fields = [item.strip() for item in definition.split(",")]
                variable_definitions[variable_name.strip()] = {
                    "units": fields[3] if len(fields) > 3 else None,
                    "seasonality": fields[4].lower() if len(fields) > 4 else None,
                    "archive": fields[5] if len(fields) > 5 else None,
                    "raw_definition": definition,
                }
            continue

        if line.startswith("#"):
            header = line[1:].strip()
            if header.lower().startswith("data:"):
                data_started = True
                continue
            if ":" in header:
                key, value = header.split(":", 1)
                metadata[key.strip()] = value.strip()
            continue

        if not data_started:
            continue
        tokens = line.replace(",", " ").split()
        if len(tokens) < 2 or tokens[0].lower() in {"year", "age"}:
            continue
        try:
            year_value = float(tokens[0])
            proxy_value = float(tokens[1])
        except ValueError:
            continue
        if not math.isfinite(year_value) or not math.isfinite(proxy_value):
            continue
        if abs(year_value - round(year_value)) > 1e-6 or proxy_value <= -9000:
            continue
        data.append((int(round(year_value)), proxy_value))

    proxy_variables = [
        name for name in variable_definitions if name.lower() not in {"year", "age"}
    ]
    if not proxy_variables:
        raise ValueError("PAGES2k text has no proxy variable definition")
    if not data:
        raise ValueError("PAGES2k text has no parseable proxy observations")

    data.sort(key=lambda item: item[0])
    years = [year for year, _ in data]
    if len(years) != len(set(years)):
        raise ValueError("PAGES2k chronology contains duplicate years")

    metadata["proxy_variable"] = proxy_variables[0]
    return metadata, variable_definitions, data


def parse_lipd_bundle(path: Path) -> tuple[dict[str, Any], list[tuple[int, float]]]:
    """Read LiPD JSON-LD/CSV and return its proxy series plus interpretation metadata."""
    if not zipfile.is_zipfile(path):
        raise ValueError(f"LiPD bundle is not a ZIP archive: {path.name}")
    with zipfile.ZipFile(path) as archive:
        jsonld_files = [name for name in archive.namelist() if name.lower().endswith(".jsonld")]
        csv_files = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if not jsonld_files or not csv_files:
            raise ValueError(f"LiPD bundle lacks JSON-LD or CSV table: {path.name}")
        payload = json.loads(archive.read(jsonld_files[0]).decode("utf-8"))
        paleo_data = payload.get("paleoData") or []
        if not paleo_data:
            raise ValueError(f"LiPD bundle has no paleoData: {path.name}")
        tables = paleo_data[0].get("paleoMeasurementTable") or []
        if not tables:
            raise ValueError(f"LiPD bundle has no paleoMeasurementTable: {path.name}")
        columns = tables[0].get("columns") or []
        variable_names = [str(column.get("variableName", "")).lower() for column in columns]
        year_index = next((i for i, name in enumerate(variable_names) if name in {"year", "age"}), None)
        proxy_index = next((i for i, name in enumerate(variable_names) if name not in {"year", "age"}), None)
        if year_index is None or proxy_index is None:
            raise ValueError(f"LiPD bundle lacks year/proxy column metadata: {path.name}")
        csv_text = archive.read(csv_files[0]).decode("utf-8-sig", errors="replace")
        rows = csv.reader(io.StringIO(csv_text))
        data: list[tuple[int, float]] = []
        for row in rows:
            if len(row) <= max(year_index, proxy_index):
                continue
            year_value = _float_or_none(row[year_index])
            proxy_value = _float_or_none(row[proxy_index])
            if year_value is None or proxy_value is None:
                continue
            if abs(year_value - round(year_value)) > 1e-6 or proxy_value <= -9000:
                continue
            data.append((int(round(year_value)), proxy_value))
        data.sort(key=lambda item: item[0])
        if not data or len({year for year, _ in data}) != len(data):
            raise ValueError(f"LiPD chronology is empty or has duplicate years: {path.name}")

        proxy_column = columns[proxy_index]
        coordinates = (
            payload.get("geo", {}).get("geometry", {}).get("coordinates")
        )
        metadata = {
            "jsonld_file": jsonld_files[0],
            "csv_file": csv_files[0],
            "proxy_variable": proxy_column.get("variableName"),
            "climate_interpretation": proxy_column.get("climateInterpretation"),
            "proxy_observation": proxy_column.get("proxyObservation"),
            "proxy": proxy_column.get("proxy"),
            "qc_notes": proxy_column.get("QCnotes"),
            "coordinates_lon_lat_elevation": coordinates,
            "data_processing_metadata_present": bool(
                payload.get("dataProcessing") or paleo_data[0].get("dataProcessing")
            ),
        }
    return metadata, data


def read_raw_rwl_metadata(site_id: str) -> dict[str, Any]:
    """Read, but do not merge, the separate NOAA raw-RWL metadata record."""
    path = ROOT / "data" / "treerings" / f"{site_id.lower()}-rwl-noaa.txt"
    result: dict[str, Any] = {"path": str(path.relative_to(ROOT)), "available": path.is_file()}
    if not path.is_file():
        return result
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("#") or ":" not in line:
            continue
        key, value = line[1:].strip().split(":", 1)
        key = key.strip()
        if key in {
            "Site_Name", "Northernmost_Latitude", "Easternmost_Longitude",
            "Elevation_m", "Investigators", "DOI", "First_Year", "Last_Year",
        }:
            result[key] = value.strip()
    result["elevation_m"] = _float_or_none(result.get("Elevation_m"))
    result["latitude"] = _float_or_none(result.get("Northernmost_Latitude"))
    result["longitude"] = _float_or_none(result.get("Easternmost_Longitude"))
    return result


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius_km * math.asin(math.sqrt(a))


def fetch_records(output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    records: dict[str, Any] = {}
    chronology_rows: list[dict[str, Any]] = []

    for site_id, stem in RECORDS.items():
        record_dir = output_dir / site_id
        record_dir.mkdir(parents=True, exist_ok=True)
        record_files: dict[str, Any] = {}
        for suffix in ("txt", "lpd"):
            filename = f"{stem}.{suffix}"
            url = BASE_URL + filename
            raw = http_get(url)
            destination = record_dir / filename
            destination.write_bytes(raw)
            record_info: dict[str, Any] = {
                "filename": filename,
                "url": url,
                "bytes": len(raw),
                "sha256": sha256_bytes(raw),
            }
            if suffix == "lpd":
                record_info["container_format"] = (
                    "zip" if zipfile.is_zipfile(destination) else "text_or_json"
                )
            record_files[suffix] = record_info
            print(f"Fetched PAGES2k {site_id} {suffix}: {len(raw)} bytes", flush=True)

        text = (record_dir / record_files["txt"]["filename"]).read_text(
            encoding="utf-8", errors="replace"
        )
        metadata, variable_definitions, data = parse_noaa_paleo_text(text)
        variable = metadata["proxy_variable"]
        variable_meta = variable_definitions[variable]
        pages_lat = _float_or_none(metadata.get("Northernmost_Latitude"))
        pages_lon = _float_or_none(metadata.get("Easternmost_Longitude"))
        pages_elevation = _float_or_none(metadata.get("Elevation"))
        lpd_path = record_dir / record_files["lpd"]["filename"]
        lipd_metadata, lipd_data = parse_lipd_bundle(lpd_path)
        if len(lipd_data) != len(data) or any(
            year_a != year_b or abs(value_a - value_b) > 1e-8
            for (year_a, value_a), (year_b, value_b) in zip(data, lipd_data)
        ):
            raise ValueError(f"NOAA text and LiPD CSV proxy values differ for {site_id}")
        lipd_climate = lipd_metadata.get("climate_interpretation") or {}
        text_seasonality = variable_meta.get("seasonality")
        lipd_seasonality = lipd_climate.get("seasonality")
        if text_seasonality and lipd_seasonality and text_seasonality != lipd_seasonality:
            raise ValueError(f"NOAA text and LiPD seasonality differ for {site_id}")
        raw_meta = read_raw_rwl_metadata(site_id)
        raw_elevation = raw_meta.get("elevation_m")
        raw_lat = raw_meta.get("latitude")
        raw_lon = raw_meta.get("longitude")
        elevation_difference = (
            pages_elevation - raw_elevation
            if pages_elevation is not None and raw_elevation is not None else None
        )
        coordinate_distance = (
            haversine_km(pages_lat, pages_lon, raw_lat, raw_lon)
            if None not in (pages_lat, pages_lon, raw_lat, raw_lon) else None
        )
        metadata_conflicts = []
        if elevation_difference is not None and abs(elevation_difference) > 300:
            metadata_conflicts.append("PAGES2k and raw-RWL elevation metadata differ by more than 300 m")
        if coordinate_distance is not None and coordinate_distance > 5:
            metadata_conflicts.append("PAGES2k and raw-RWL coordinates differ by more than 5 km")
        pages_doi = metadata.get("DOI")
        raw_doi = raw_meta.get("DOI")
        if pages_doi and raw_doi and pages_doi.lower() != raw_doi.lower():
            source_identity_status = "DISTINCT_SOURCE_PUBLICATIONS; DO NOT MERGE"
        else:
            source_identity_status = "NOT_INDEPENDENTLY_RECONCILED"

        years = [year for year, _ in data]
        records[site_id] = {
            "files": record_files,
            "metadata": metadata,
            "variable_metadata": variable_meta,
            "lipd_metadata": lipd_metadata,
            "lipd_integrity": {
                "status": "MATCH",
                "noaa_text_and_lipd_csv_values_match": True,
                "observation_count": len(data),
                "seasonality_matches": (
                    not text_seasonality or not lipd_seasonality
                    or text_seasonality == lipd_seasonality
                ),
            },
            "actual_year_range": [min(years), max(years)],
            "observation_count": len(data),
            "raw_rwl_comparison": {
                "metadata": raw_meta,
                "elevation_difference_pages2k_minus_raw_m": elevation_difference,
                "coordinate_distance_km": coordinate_distance,
                "source_identity_status": source_identity_status,
                "conflicts": metadata_conflicts,
            },
        }
        for year, value in data:
            chronology_rows.append({
                "proxy_id": site_id,
                "year_ce": year,
                "proxy_value": value,
                "proxy_variable": variable,
                "seasonality": variable_meta.get("seasonality"),
                "latitude": pages_lat,
                "longitude": pages_lon,
                "pages2k_elevation_m_unverified": pages_elevation,
                "source_doi": pages_doi,
                "source_investigators": metadata.get("Investigators"),
                "source_url": record_files["txt"]["url"],
                "source_sha256": record_files["txt"]["sha256"],
                "interp_direction": lipd_climate.get("interpDirection"),
            })
        print(
            f"Parsed PAGES2k {site_id}: {len(data)} values, "
            f"{min(years)}-{max(years)}, seasonality={variable_meta.get('seasonality')}",
            flush=True,
        )

    manifest = {
        "dataset": "PAGES2k temperature database v2.0.0",
        "base_url": BASE_URL,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "records": records,
        "scientific_guardrails": {
            "pages2k_series_parsed": True,
            "series_are_standardized_proxy_indices_not_instrumental_temperature": True,
            "pages2k_elevation_used_for_downscaling": False,
            "raw_rwl_and_pages2k_records_merged": False,
            "elevation_conflicts_require_source_review": True,
        },
        "note": (
            "PAGES2k v2.0.0 proxy series are retained as a distinct source family. "
            "Elevation metadata is not used for site downscaling because several "
            "records conflict with the separate raw-RWL metadata."
        ),
    }
    (output_dir / "pages2k_manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    chronology_path = output_dir / "pages2k_chronologies.csv"
    with chronology_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(chronology_rows[0]))
        writer.writeheader()
        writer.writerows(chronology_rows)

    print(
        f"PAGES2k reference fetch/parse complete: {len(records)} records, "
        f"{len(chronology_rows)} annual proxy values.",
        flush=True,
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    fetch_records(Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
