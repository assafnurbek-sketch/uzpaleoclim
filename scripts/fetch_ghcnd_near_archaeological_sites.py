#!/usr/bin/env python3
"""Acquire NOAA GHCN-Daily station metadata and nearby observed daily records.

This is a station-inventory and source-data acquisition step, not an automatic
proxy calibration. Station distance, period, elements, and quality flags remain explicit.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE = "https://www.ncei.noaa.gov/pub/data/ghcn/daily"
SITES = (
    {"site_id": "uzpac_site_001", "name": "Axsikent", "latitude": 40.88, "longitude": 71.45},
    {"site_id": "uzpac_site_002", "name": "Qanqa", "latitude": 40.87, "longitude": 69.00},
)
RADIUS_KM = 300.0
MAX_STATIONS_PER_SITE = 5
START_YEAR, END_YEAR = 1950, 2025
ELEMENTS = {"TMAX", "TMIN", "TAVG", "PRCP", "SNOW", "SNWD", "AWND"}


def download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "UzPaC-research/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = response.read()
    destination.write_bytes(payload)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi, dlambda = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def parse_station_file(path: Path) -> dict[str, dict[str, Any]]:
    stations = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if len(line) < 71:
            continue
        station_id = line[0:11].strip()
        try:
            stations[station_id] = {
                "station_id": station_id,
                "latitude": float(line[12:20]),
                "longitude": float(line[21:30]),
                "elevation_m": float(line[31:37]) if line[31:37].strip() else None,
                "state": line[38:40].strip(),
                "name": line[41:71].strip(),
                "gsn_flag": line[72:75].strip() if len(line) >= 75 else "",
                "hcn_flag": line[76:79].strip() if len(line) >= 79 else "",
                "wmo_id": line[80:85].strip() if len(line) >= 85 else "",
            }
        except ValueError:
            continue
    return stations


def parse_inventory(path: Path) -> dict[str, list[dict[str, Any]]]:
    inventory: dict[str, list[dict[str, Any]]] = {}
    for line in path.read_text(encoding="ascii", errors="replace").splitlines():
        if len(line) < 45:
            continue
        station_id = line[0:11].strip()
        element = line[31:35].strip()
        try:
            first, last = int(line[36:40]), int(line[41:45])
        except ValueError:
            continue
        if element not in ELEMENTS:
            continue
        inventory.setdefault(station_id, []).append({
            "element": element, "first_year": first, "last_year": last,
        })
    return inventory


def parse_dly(path: Path, station_id: str) -> list[dict[str, Any]]:
    rows = []
    for line in path.read_text(encoding="ascii", errors="replace").splitlines():
        if len(line) < 269:
            continue
        year, month, element = int(line[11:15]), int(line[15:17]), line[17:21].strip()
        if not START_YEAR <= year <= END_YEAR or element not in ELEMENTS:
            continue
        for day in range(1, 32):
            offset = 21 + (day - 1) * 8
            if offset + 8 > len(line):
                break
            block = line[offset:offset + 8]
            try:
                value = int(block[0:5])
            except ValueError:
                continue
            if value == -9999:
                continue
            rows.append({
                "station_id": station_id,
                "date": f"{year:04d}-{month:02d}-{day:02d}",
                "element": element,
                "value_raw": value,
                "unit_scale": "tenths_C" if element in {"TMAX", "TMIN", "TAVG"}
                              else "tenths_mm" if element == "PRCP"
                              else "mm" if element in {"SNOW", "SNWD"}
                              else "tenths_m_s",
                "measurement_flag": block[5:6].strip(),
                "quality_flag": block[6:7].strip(),
                "source_flag": block[7:8].strip(),
                "quality_pass": not block[6:7].strip(),
            })
    return rows


def acquire(output: Path) -> dict[str, Any]:
    raw = output / "raw"
    station_file = raw / "ghcnd-stations.txt"
    inventory_file = raw / "ghcnd-inventory.txt"
    if not station_file.is_file():
        download(f"{BASE}/ghcnd-stations.txt", station_file)
    if not inventory_file.is_file():
        download(f"{BASE}/ghcnd-inventory.txt", inventory_file)

    stations = parse_station_file(station_file)
    inventory = parse_inventory(inventory_file)
    candidates: dict[str, list[dict[str, Any]]] = {}
    for site in SITES:
        nearby = []
        for station_id, elements in inventory.items():
            station = stations.get(station_id)
            if station is None:
                continue
            distance = haversine_km(
                site["latitude"], site["longitude"],
                station["latitude"], station["longitude"],
            )
            if distance > RADIUS_KM:
                continue
            relevant = [
                item for item in elements
                if item["last_year"] >= START_YEAR and item["first_year"] <= END_YEAR
            ]
            if not relevant:
                continue
            nearby.append({
                **station,
                "distance_km": round(distance, 3),
                "available_elements": sorted({item["element"] for item in relevant}),
                "element_periods": relevant,
            })
        nearby.sort(key=lambda item: item["distance_km"])
        candidates[site["site_id"]] = nearby

    selected_by_id = {}
    for site in SITES:
        for station in candidates[site["site_id"]][:MAX_STATIONS_PER_SITE]:
            selected_by_id[station["station_id"]] = station

    all_rows = []
    download_status = {}
    station_data_dir = raw / "stations"
    for station_id, metadata in sorted(selected_by_id.items()):
        station_path = station_data_dir / f"{station_id}.dly"
        try:
            if not station_path.is_file():
                download(f"{BASE}/all/{station_id}.dly", station_path)
            rows = parse_dly(station_path, station_id)
            all_rows.extend(rows)
            download_status[station_id] = {
                "status": "DOWNLOADED",
                "sha256": sha256(station_path),
                "bytes": station_path.stat().st_size,
                "observation_rows": len(rows),
            }
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            download_status[station_id] = {"status": "DOWNLOAD_FAILED", "error": str(exc)}

    output.mkdir(parents=True, exist_ok=True)
    csv_path = output / "ghcnd_daily_observations.csv"
    fieldnames = [
        "station_id", "date", "element", "value_raw", "unit_scale",
        "measurement_flag", "quality_flag", "source_flag", "quality_pass",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(sorted(all_rows, key=lambda row: (row["station_id"], row["date"], row["element"])))

    manifest = {
        "dataset": "NOAA GHCN-Daily",
        "provider": "NOAA National Centers for Environmental Information",
        "source_url": "https://www.ncei.noaa.gov/pub/data/ghcn/daily/",
        "dataset_doi": "10.7289/V5D21VHZ",
        "retrieved_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "period_requested": [START_YEAR, END_YEAR],
        "target_sites": list(SITES),
        "search_radius_km": RADIUS_KM,
        "max_stations_per_site": MAX_STATIONS_PER_SITE,
        "candidate_station_counts": {key: len(value) for key, value in candidates.items()},
        "candidates_by_site": candidates,
        "station_downloads": download_status,
        "observation_rows": len(all_rows),
        "quality_pass_rows": sum(1 for row in all_rows if row["quality_pass"]),
        "observations_csv": {
            "file": csv_path.name, "sha256": sha256(csv_path), "bytes": csv_path.stat().st_size,
        },
        "metadata_files": {
            station_file.name: {"sha256": sha256(station_file), "bytes": station_file.stat().st_size},
            inventory_file.name: {"sha256": sha256(inventory_file), "bytes": inventory_file.stat().st_size},
        },
        "limitations": [
            "Station observations are local only to the station; distance/elevation mismatch must be evaluated before site transfer.",
            "Raw values retain GHCN element-specific scale and all measurement/quality/source flags.",
            "A station inventory entry is not evidence that every year or element has complete observations.",
            "No missing observations are imputed by this acquisition step.",
        ],
    }
    (output / "ghcnd_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest = acquire(args.output_dir)
    print(json.dumps({
        "observation_rows": manifest["observation_rows"],
        "quality_pass_rows": manifest["quality_pass_rows"],
        "candidate_station_counts": manifest["candidate_station_counts"],
        "station_downloads": manifest["station_downloads"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
