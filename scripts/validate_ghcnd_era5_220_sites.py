#!/usr/bin/env python3
"""Batch NOAA GHCN-Daily / ERA5 comparison for the 220-site UzPaC registry.

Downloads each selected GHCN station CSV once, reuses it across site-element
assignments, fetches ERA5 daily max/min temperature and precipitation for each
registry coordinate, and reports nominal-date comparison metrics. This is an
instrumental station/grid consistency screen, not ancient-climate calibration.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from scripts.audit_ghcnd_220_site_inventory import (
    ELEMENTS,
    MAX_RADIUS_KM,
    PERIOD_END,
    PERIOD_START,
    haversine_km,
    parse_inventory,
    parse_sites,
)

NOAA_BASE = "https://noaa-ghcn-pds.s3.amazonaws.com"
STATION_METADATA_URL = f"{NOAA_BASE}/ghcnd-stations.txt"
ERA5_API = "https://archive-api.open-meteo.com/v1/archive"
ERA5_DAILY_VARIABLES = (
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
)
CHUNK_YEARS = 25
SITE_BATCH_SIZE = 5
REQUEST_PAUSE_SECONDS = 1.0
DOC_URL = "https://www.ncei.noaa.gov/pub/data/cdo/documentation/GHCND_documentation.pdf"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def finite_number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def download_bytes(url: str, destination: Path, retries: int = 4) -> bytes:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and destination.stat().st_size:
        return destination.read_bytes()
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "UzPaC-GHCND-ERA5-220-validation/1.0"}
            )
            with urllib.request.urlopen(request, timeout=180) as response:
                payload = response.read()
            if not payload or payload.lstrip().startswith(b"<?xml"):
                raise RuntimeError(f"Empty or non-data response from {url}")
            destination.write_bytes(payload)
            return payload
        except (urllib.error.URLError, TimeoutError, OSError, RuntimeError) as exc:
            last_error = exc
            if attempt + 1 < retries:
                time.sleep(min(30, 2 ** attempt))
    raise RuntimeError(f"Could not download {url}: {last_error}") from last_error


def parse_station_metadata(payload: bytes, station_ids: set[str]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for line in payload.decode("ascii", errors="replace").splitlines():
        if len(line) < 37:
            continue
        station_id = line[0:11].strip()
        if station_id not in station_ids:
            continue
        try:
            latitude = float(line[12:20])
            longitude = float(line[21:30])
            elevation = finite_number(line[31:37].strip())
            if elevation is not None and elevation <= -900:
                elevation = None
            if abs(latitude) > 90 or abs(longitude) > 180:
                continue
        except ValueError:
            continue
        result[station_id] = {
            "station_id": station_id,
            "name": line[41:71].strip() if len(line) >= 71 else "",
            "latitude": latitude,
            "longitude": longitude,
            "elevation_m": elevation,
            "state": line[38:40].strip() if len(line) >= 40 else "",
            "gsn_flag": line[72:75].strip() if len(line) >= 75 else "",
            "hcn_flag": line[76:79].strip() if len(line) >= 79 else "",
            "wmo_id": line[80:85].strip() if len(line) >= 85 else "",
        }
    return result


def parse_station_csv(
    payload: bytes, expected_station_id: str, start: date, end: date
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Parse NOAA's eight-column by-station CSV without imputing observations."""
    import io

    counters: Counter[str] = Counter()
    seen: Counter[tuple[str, str]] = Counter()
    accepted: list[dict[str, Any]] = []
    obs_time_counts: Counter[tuple[str, str]] = Counter()
    missing_obs_time: Counter[str] = Counter()
    invalid_obs_time: Counter[str] = Counter()
    measurement_flag_counts: Counter[tuple[str, str]] = Counter()

    for row in csv.reader(io.StringIO(payload.decode("utf-8-sig", errors="replace"))):
        if not row or all(not item.strip() for item in row):
            continue
        if row[0].strip().upper() in {"ID", "STATION"}:
            continue
        if len(row) != 8:
            counters["malformed_rows"] += 1
            continue
        station_id, date_text, element, raw_value, m_flag, q_flag, s_flag, obs_time = [
            item.strip() for item in row
        ]
        if station_id != expected_station_id:
            counters["unexpected_station_id_rows"] += 1
            continue
        if element not in ELEMENTS:
            counters["other_element_rows"] += 1
            continue
        try:
            day = datetime.strptime(date_text, "%Y%m%d").date()
        except ValueError:
            counters["invalid_date_rows"] += 1
            continue
        if day < start or day > end:
            continue

        counters[f"{element}_source_rows"] += 1
        key = (day.isoformat(), element)
        seen[key] += 1
        measurement_flag_counts[(element, m_flag or "BLANK")] += 1

        if raw_value in {"", "-9999"}:
            counters[f"{element}_missing_sentinel_or_blank"] += 1
            continue
        try:
            raw_number = int(raw_value)
        except ValueError:
            counters["invalid_numeric_rows"] += 1
            continue
        if element == "PRCP" and raw_number < 0:
            counters["PRCP_negative_value_rejected"] += 1
            continue
        if q_flag:
            counters[f"{element}_quality_flag_rejected"] += 1
            continue

        # NOAA M_FLAG is element-specific, not a generic validity flag.
        # A/P/T apply to precipitation; L applies to lagged temperature.
        exclusion_reason = None
        if element == "PRCP" and m_flag == "A":
            exclusion_reason = "multi_day_accumulation"
        elif element == "PRCP" and m_flag == "P":
            exclusion_reason = "missing_presumed_zero"
        elif element == "PRCP" and m_flag == "T":
            exclusion_reason = "trace_amount_unquantified"
        elif element in {"TMAX", "TMIN"} and m_flag == "L":
            exclusion_reason = "lagged_temperature"
        if exclusion_reason:
            counters[f"{element}_measurement_{m_flag}_excluded"] += 1
            continue

        if not obs_time:
            missing_obs_time[element] += 1
        elif len(obs_time) == 4 and obs_time.isdigit() and int(obs_time[:2]) <= 23 and int(obs_time[2:]) <= 59:
            obs_time_counts[(element, obs_time)] += 1
        else:
            invalid_obs_time[element] += 1

        accepted.append({
            "station_id": station_id,
            "date": day.isoformat(),
            "element": element,
            "value": raw_number / 10.0,
            "m_flag": m_flag,
            "q_flag": q_flag,
            "s_flag": s_flag,
            "obs_time": obs_time,
        })

    duplicates = {key for key, count in seen.items() if count > 1}
    if duplicates:
        counters["duplicate_date_element_keys_excluded"] += len(duplicates)
    accepted = [
        item for item in accepted
        if (item["date"], item["element"]) not in duplicates
    ]
    counters["accepted_values"] = len(accepted)
    counters["unique_obs_time_bins"] = len(obs_time_counts)

    audit = {
        "counters": dict(counters),
        "measurement_flag_counts": {
            f"{element}:{flag}": count
            for (element, flag), count in sorted(measurement_flag_counts.items())
        },
        "obs_time_counts_by_element": {
            element: dict(sorted(
                (time_value, count)
                for (element_key, time_value), count in obs_time_counts.items()
                if element_key == element
            ))
            for element in ELEMENTS
        },
        "obs_time_missing_by_element": dict(missing_obs_time),
        "obs_time_invalid_by_element": dict(invalid_obs_time),
        "obs_time_interpretation": "NOAA OBS_TIME is local station HHMM",
        "date_alignment_policy": (
            "Join by published date label only; no automatic UTC conversion or day shift. "
            "OBS_TIME alone does not establish each element's full 24-hour observation window."
        ),
    }
    return accepted, audit


def select_assignments(
    sites: list[dict[str, Any]],
    stations: dict[str, dict[str, Any]],
    start: date,
    end: date,
    radius_km: float = MAX_RADIUS_KM,
) -> list[dict[str, Any]]:
    """Choose nearest inventory-overlapping station independently per site/element."""
    assignments: list[dict[str, Any]] = []
    for site in sites:
        site_lat, site_lon = float(site["lat"]), float(site["lon"])
        for element in ELEMENTS:
            candidates = []
            for station in stations.values():
                period = station["elements"].get(element)
                if not period:
                    continue
                overlap_start = max(start.year, period["first_year"])
                overlap_end = min(end.year, period["last_year"])
                if overlap_start > overlap_end:
                    continue
                distance = haversine_km(
                    site_lat, site_lon, station["latitude"], station["longitude"]
                )
                if distance <= radius_km:
                    candidates.append((distance, station["station_id"], station, overlap_start, overlap_end))
            candidates.sort(key=lambda item: (item[0], item[1]))
            if candidates:
                distance, station_id, station, overlap_start, overlap_end = candidates[0]
                assignments.append({
                    "site_id": site["site_id"],
                    "site_name": site.get("name", ""),
                    "site_latitude": site_lat,
                    "site_longitude": site_lon,
                    "site_region_id": site.get("region_id") or "",
                    "site_classification_status": site.get("classification_status", "unresolved"),
                    "site_coordinate_provenance": "Registry coordinate; not independently re-verified by this workflow",
                    "element": element,
                    "station_id": station_id,
                    "station_inventory_latitude": station["latitude"],
                    "station_inventory_longitude": station["longitude"],
                    "station_distance_km": distance,
                    "inventory_overlap_start_year": overlap_start,
                    "inventory_overlap_end_year": overlap_end,
                    "inventory_overlap_years": overlap_end - overlap_start + 1,
                    "assignment_status": "INVENTORY_CANDIDATE",
                })
            else:
                assignments.append({
                    "site_id": site["site_id"],
                    "site_name": site.get("name", ""),
                    "site_latitude": site_lat,
                    "site_longitude": site_lon,
                    "site_region_id": site.get("region_id") or "",
                    "site_classification_status": site.get("classification_status", "unresolved"),
                    "site_coordinate_provenance": "Registry coordinate; not independently re-verified by this workflow",
                    "element": element,
                    "station_id": "",
                    "station_inventory_latitude": None,
                    "station_inventory_longitude": None,
                    "station_distance_km": None,
                    "inventory_overlap_start_year": None,
                    "inventory_overlap_end_year": None,
                    "inventory_overlap_years": 0,
                    "assignment_status": "NO_STATION_CANDIDATE_WITHIN_RADIUS_AND_PERIOD",
                })
    return assignments


def date_chunks(start: date, end: date):
    year = start.year
    while year <= end.year:
        left = start if year == start.year else date(year, 1, 1)
        right_year = min(year + CHUNK_YEARS - 1, end.year)
        right = end if right_year == end.year else date(right_year, 12, 31)
        yield left, right
        year = right_year + 1


def fetch_era5_batch(
    sites: list[dict[str, Any]],
    start: date,
    end: date,
    raw_dir: Path,
    batch_number: int,
) -> tuple[dict[str, dict[str, dict[str, float | None]]], dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Fetch multi-coordinate ERA5 responses in bounded batches; retain raw JSON."""
    by_site: dict[str, dict[str, dict[str, float | None]]] = {
        site["site_id"]: {} for site in sites
    }
    metadata: dict[str, dict[str, Any]] = {}
    raw_records: list[dict[str, Any]] = []
    raw_dir.mkdir(parents=True, exist_ok=True)

    for left, right in date_chunks(start, end):
        coord_payload = [
            {"site_id": site["site_id"], "lat": site["lat"], "lon": site["lon"]}
            for site in sites
        ]
        coord_hash = sha256_bytes(json.dumps(coord_payload, sort_keys=True).encode())[:12]
        raw_path = raw_dir / (
            f"batch_{batch_number:03d}_{coord_hash}_{left.year}_{right.year}.json"
        )
        if raw_path.is_file() and raw_path.stat().st_size:
            payload_bytes = raw_path.read_bytes()
        else:
            params = {
                "latitude": ",".join(str(site["lat"]) for site in sites),
                "longitude": ",".join(str(site["lon"]) for site in sites),
                "start_date": left.isoformat(),
                "end_date": right.isoformat(),
                "daily": ",".join(ERA5_DAILY_VARIABLES),
                "models": "era5",
                "timezone": "UTC",
            }
            url = ERA5_API + "?" + urllib.parse.urlencode(params)
            payload_bytes = download_bytes(url, raw_path)
            time.sleep(REQUEST_PAUSE_SECONDS)
        digest = sha256_bytes(payload_bytes)
        raw_records.append({
            "file": raw_path.name,
            "sha256": digest,
            "bytes": len(payload_bytes),
            "period": {"start": left.isoformat(), "end": right.isoformat()},
            "site_ids": [site["site_id"] for site in sites],
            "request_model": "ERA5",
            "timezone": "UTC",
        })
        try:
            payload = json.loads(payload_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Invalid ERA5 JSON in {raw_path.name}: {exc}") from exc
        responses = payload if isinstance(payload, list) else [payload]
        if len(responses) != len(sites):
            raise RuntimeError(
                f"ERA5 response count {len(responses)} != requested site count {len(sites)} "
                f"for batch {batch_number}, {left.year}-{right.year}"
            )

        for site, response in zip(sites, responses):
            if response.get("error"):
                raise RuntimeError(
                    f"ERA5 API error for {site['site_id']}: {response.get('reason')}"
                )
            if response.get("utc_offset_seconds") not in (0, None):
                raise RuntimeError(
                    f"ERA5 response is not UTC for {site['site_id']}: "
                    f"{response.get('utc_offset_seconds')}"
                )
            daily = response.get("daily") or {}
            dates = daily.get("time") or []
            if not dates:
                raise RuntimeError(
                    f"ERA5 returned no daily dates for {site['site_id']} {left}:{right}"
                )
            for variable in ERA5_DAILY_VARIABLES:
                if len(daily.get(variable) or []) != len(dates):
                    raise RuntimeError(
                        f"ERA5 daily length mismatch for {site['site_id']} {variable}"
                    )
            elevation = finite_number(response.get("elevation"))
            grid_lat = finite_number(response.get("latitude"))
            grid_lon = finite_number(response.get("longitude"))
            if elevation is None or grid_lat is None or grid_lon is None:
                raise RuntimeError(
                    f"ERA5 omitted grid coordinates/elevation for {site['site_id']}"
                )
            current_meta = {
                "requested_latitude": float(site["lat"]),
                "requested_longitude": float(site["lon"]),
                "era5_grid_latitude": grid_lat,
                "era5_grid_longitude": grid_lon,
                "era5_dem_elevation_m": elevation,
                "timezone": response.get("timezone", "UTC"),
                "utc_offset_seconds": response.get("utc_offset_seconds", 0),
            }
            if site["site_id"] in metadata:
                previous = metadata[site["site_id"]]
                if (
                    abs(previous["era5_dem_elevation_m"] - elevation) > 1.0
                    or abs(previous["era5_grid_latitude"] - grid_lat) > 1e-6
                    or abs(previous["era5_grid_longitude"] - grid_lon) > 1e-6
                ):
                    raise RuntimeError(
                        f"ERA5 grid/elevation changed between chunks for {site['site_id']}"
                    )
            else:
                metadata[site["site_id"]] = current_meta

            for index, day_text in enumerate(dates):
                day = date.fromisoformat(day_text)
                if day < left or day > right:
                    continue
                if day_text in by_site[site["site_id"]]:
                    raise RuntimeError(
                        f"Duplicate ERA5 date for {site['site_id']}: {day_text}"
                    )
                by_site[site["site_id"]][day_text] = {
                    "TMAX": finite_number(daily["temperature_2m_max"][index]),
                    "TMIN": finite_number(daily["temperature_2m_min"][index]),
                    "PRCP": finite_number(daily["precipitation_sum"][index]),
                }
    return by_site, metadata, raw_records


def calculate_metrics(pairs: list[tuple[float, float]]) -> dict[str, Any]:
    """Bias convention: ERA5 minus GHCN-Daily station observation."""
    n = len(pairs)
    if not n:
        return {"n": 0, "bias": None, "mae": None, "rmse": None, "pearson_r": None}
    errors = [model - observed for model, observed in pairs]
    bias = sum(errors) / n
    mae = sum(abs(error) for error in errors) / n
    rmse = math.sqrt(sum(error * error for error in errors) / n)
    if n < 2:
        correlation = None
    else:
        xs = [pair[0] for pair in pairs]
        ys = [pair[1] for pair in pairs]
        x_mean, y_mean = sum(xs) / n, sum(ys) / n
        numerator = sum((x - x_mean) * (y - y_mean) for x, y in pairs)
        x_ss = sum((x - x_mean) ** 2 for x in xs)
        y_ss = sum((y - y_mean) ** 2 for y in ys)
        correlation = numerator / math.sqrt(x_ss * y_ss) if x_ss > 0 and y_ss > 0 else None
    return {
        "n": n,
        "bias": bias,
        "mae": mae,
        "rmse": rmse,
        "pearson_r": correlation,
    }


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_batch_validation(
    registry_path: Path,
    inventory_path: Path,
    output_dir: Path,
    start: date,
    end: date,
    radius_km: float = MAX_RADIUS_KM,
    batch_size: int = SITE_BATCH_SIZE,
) -> dict[str, Any]:
    if start > end:
        raise ValueError("start date must not be after end date")
    sites = parse_sites(registry_path)
    stations = parse_inventory(inventory_path)
    assignments = select_assignments(sites, stations, start, end, radius_km)
    assigned_station_ids = sorted({
        row["station_id"] for row in assignments if row["station_id"]
    })
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = output_dir / "raw"
    station_raw_dir = raw_dir / "ghcnd_by_station"
    era5_raw_dir = raw_dir / "era5_batches"

    metadata_path = raw_dir / "ghcnd-stations.txt"
    metadata_error = None
    try:
        metadata_payload = download_bytes(STATION_METADATA_URL, metadata_path)
        station_metadata = parse_station_metadata(metadata_payload, set(assigned_station_ids))
    except Exception as exc:
        metadata_error = str(exc)
        station_metadata = {}

    station_file_hashes: dict[str, dict[str, Any]] = {}
    station_errors: dict[str, str] = {}
    station_audits: dict[str, dict[str, Any]] = {}
    db_path = output_dir / ".station_observations.sqlite"
    if db_path.exists():
        db_path.unlink()
    connection = sqlite3.connect(db_path)
    connection.execute("""
        CREATE TABLE observations (
            station_id TEXT NOT NULL,
            date TEXT NOT NULL,
            element TEXT NOT NULL,
            value REAL NOT NULL,
            m_flag TEXT NOT NULL,
            q_flag TEXT NOT NULL,
            s_flag TEXT NOT NULL,
            obs_time TEXT NOT NULL,
            PRIMARY KEY (station_id, date, element)
        )
    """)
    connection.execute("CREATE INDEX observations_station_element_date ON observations(station_id, element, date)")

    for station_id in assigned_station_ids:
        raw_path = station_raw_dir / f"{station_id}.csv"
        url = f"{NOAA_BASE}/csv/by_station/{station_id}.csv"
        try:
            payload = download_bytes(url, raw_path)
            station_file_hashes[station_id] = {
                "url": url,
                "file": raw_path.name,
                "sha256": sha256_bytes(payload),
                "bytes": len(payload),
            }
            accepted, audit = parse_station_csv(payload, station_id, start, end)
            station_audits[station_id] = audit
            connection.executemany(
                "INSERT INTO observations VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        item["station_id"], item["date"], item["element"], item["value"],
                        item["m_flag"], item["q_flag"], item["s_flag"], item["obs_time"],
                    )
                    for item in accepted
                ],
            )
            connection.commit()
        except Exception as exc:
            station_errors[station_id] = str(exc)
            station_audits[station_id] = {"counters": {}, "measurement_flag_counts": {},
                                           "obs_time_counts_by_element": {},
                                           "obs_time_missing_by_element": {},
                                           "obs_time_invalid_by_element": {}}

    assignment_rows: list[dict[str, Any]] = []
    metric_rows: list[dict[str, Any]] = []
    coverage_rows: list[dict[str, Any]] = []
    obs_time_rows: list[dict[str, Any]] = []
    matched_path = output_dir / "station_era5_matched_daily_220_sites.csv"
    matched_fields = [
        "site_id", "site_name", "station_id", "element", "date",
        "era5_value", "station_value", "error_era5_minus_station",
        "station_m_flag", "station_q_flag", "station_s_flag", "obs_time_local_hhmm",
    ]
    matched_handle = matched_path.open("w", newline="", encoding="utf-8")
    matched_writer = csv.DictWriter(matched_handle, fieldnames=matched_fields)
    matched_writer.writeheader()

    calendar_days = (end - start).days + 1
    era5_raw_manifest: list[dict[str, Any]] = []
    era5_errors: dict[str, str] = {}
    site_era5_meta: dict[str, dict[str, Any]] = {}

    try:
        for batch_number, offset in enumerate(range(0, len(sites), batch_size), start=1):
            site_batch = sites[offset:offset + batch_size]
            try:
                era5_by_site, batch_meta, batch_raw = fetch_era5_batch(
                    site_batch, start, end, era5_raw_dir, batch_number
                )
                site_era5_meta.update(batch_meta)
                era5_raw_manifest.extend(batch_raw)
            except Exception as exc:
                message = str(exc)
                for site in site_batch:
                    era5_errors[site["site_id"]] = message
                era5_by_site = {site["site_id"]: {} for site in site_batch}

            for site in site_batch:
                site_id = site["site_id"]
                site_era5 = era5_by_site.get(site_id, {})
                site_meta = site_era5_meta.get(site_id, {})
                site_assignments = [
                    row for row in assignments if row["site_id"] == site_id
                ]
                for assignment in site_assignments:
                    station_id = assignment["station_id"]
                    element = assignment["element"]
                    station_meta = station_metadata.get(station_id, {})
                    station_lat = station_meta.get("latitude", assignment["station_inventory_latitude"])
                    station_lon = station_meta.get("longitude", assignment["station_inventory_longitude"])
                    distance = (
                        haversine_km(float(site["lat"]), float(site["lon"]), station_lat, station_lon)
                        if station_lat is not None and station_lon is not None else None
                    )
                    station_elevation = station_meta.get("elevation_m")
                    site_elevation = site_meta.get("era5_dem_elevation_m")
                    delta_z = (
                        station_elevation - site_elevation
                        if station_elevation is not None and site_elevation is not None else None
                    )
                    era5_values = {
                        day: values.get(element)
                        for day, values in site_era5.items()
                        if values.get(element) is not None
                    }
                    era5_denominator = len(era5_values)
                    station_values: list[tuple[str, float, str, str, str, str]] = []
                    station_period_start = None
                    station_period_end = None
                    station_valid_days = 0
                    if station_id and station_id not in station_errors:
                        station_values = connection.execute(
                            "SELECT date, value, m_flag, q_flag, s_flag, obs_time "
                            "FROM observations WHERE station_id=? AND element=? "
                            "AND date BETWEEN ? AND ? ORDER BY date",
                            (station_id, element, start.isoformat(), end.isoformat()),
                        ).fetchall()
                        station_valid_days = len(station_values)
                        if station_values:
                            station_period_start = station_values[0][0]
                            station_period_end = station_values[-1][0]

                    pairs: list[tuple[float, float]] = []
                    for day_text, station_value, m_flag, q_flag, s_flag, obs_time in station_values:
                        era5_value = era5_values.get(day_text)
                        if era5_value is None:
                            continue
                        pairs.append((era5_value, station_value))
                        matched_writer.writerow({
                            "site_id": site_id,
                            "site_name": site.get("name", ""),
                            "station_id": station_id,
                            "element": element,
                            "date": day_text,
                            "era5_value": era5_value,
                            "station_value": station_value,
                            "error_era5_minus_station": era5_value - station_value,
                            "station_m_flag": m_flag,
                            "station_q_flag": q_flag,
                            "station_s_flag": s_flag,
                            "obs_time_local_hhmm": obs_time,
                        })
                    metrics = calculate_metrics(pairs)
                    coverage_era5 = (
                        metrics["n"] / era5_denominator * 100.0
                        if era5_denominator else None
                    )
                    coverage_calendar = metrics["n"] / calendar_days * 100.0 if calendar_days else None

                    if not station_id:
                        status = "NO_STATION_CANDIDATE"
                    elif station_id in station_errors:
                        status = "STATION_DOWNLOAD_OR_PARSE_FAILED"
                    elif site_id in era5_errors:
                        status = "ERA5_FETCH_FAILED"
                    elif metrics["n"] == 0:
                        status = "NO_VALID_PAIRED_DAYS"
                    else:
                        status = "METRICS_COMPUTED"

                    station_audit = station_audits.get(station_id, {})
                    counters = station_audit.get("counters", {})
                    row = {
                        **assignment,
                        "station_name": station_meta.get("name", ""),
                        "station_latitude": station_lat,
                        "station_longitude": station_lon,
                        "station_elevation_m": station_elevation,
                        "era5_grid_latitude": site_meta.get("era5_grid_latitude"),
                        "era5_grid_longitude": site_meta.get("era5_grid_longitude"),
                        "era5_dem_elevation_m": site_elevation,
                        "delta_z_station_minus_era5_dem_m": delta_z,
                        "station_distance_km": round(distance, 3) if distance is not None else None,
                        "station_observation_start_date": station_period_start,
                        "station_observation_end_date": station_period_end,
                        "station_valid_days_in_period": station_valid_days,
                        "era5_days_with_value": era5_denominator,
                        "calendar_days_in_period": calendar_days,
                        "paired_valid_days": metrics["n"],
                        "coverage_pct_of_era5_available_days": coverage_era5,
                        "coverage_pct_of_calendar_days": coverage_calendar,
                        "bias_era5_minus_station": metrics["bias"],
                        "mae": metrics["mae"],
                        "rmse": metrics["rmse"],
                        "pearson_r": metrics["pearson_r"],
                        "station_csv_sha256": station_file_hashes.get(station_id, {}).get("sha256"),
                        "station_source_rows": counters.get(f"{element}_source_rows", 0),
                        "station_missing_or_blank_values": counters.get(f"{element}_missing_sentinel_or_blank", 0),
                        "station_q_flag_rejected": counters.get(f"{element}_quality_flag_rejected", 0),
                        "station_invalid_numeric_rows": counters.get("invalid_numeric_rows", 0),
                        "station_duplicate_date_element_keys_excluded": counters.get("duplicate_date_element_keys_excluded", 0),
                        "measurement_a_excluded": counters.get(f"{element}_measurement_A_excluded", 0),
                        "measurement_p_excluded": counters.get(f"{element}_measurement_P_excluded", 0),
                        "measurement_t_excluded": counters.get(f"{element}_measurement_T_excluded", 0),
                        "measurement_l_excluded": counters.get(f"{element}_measurement_L_excluded", 0),
                        "status": status,
                    }
                    metric_rows.append(row)
                    coverage_rows.append({
                        key: row.get(key) for key in (
                            "site_id", "site_name", "element", "station_id", "station_name",
                            "station_distance_km", "station_elevation_m", "era5_dem_elevation_m",
                            "delta_z_station_minus_era5_dem_m", "station_observation_start_date",
                            "station_observation_end_date", "station_valid_days_in_period",
                            "era5_days_with_value", "calendar_days_in_period", "paired_valid_days",
                            "coverage_pct_of_era5_available_days", "coverage_pct_of_calendar_days",
                            "station_source_rows", "station_missing_or_blank_values",
                            "station_q_flag_rejected", "station_invalid_numeric_rows",
                            "station_duplicate_date_element_keys_excluded",
                            "measurement_a_excluded", "measurement_p_excluded",
                            "measurement_t_excluded", "measurement_l_excluded", "status",
                        )
                    })
                    assignment_rows.append({
                        **assignment,
                        "station_name": station_meta.get("name", ""),
                        "station_elevation_m": station_elevation,
                        "era5_dem_elevation_m": site_elevation,
                        "delta_z_station_minus_era5_dem_m": delta_z,
                        "station_distance_km": round(distance, 3) if distance is not None else None,
                        "station_metadata_status": "FOUND" if station_meta else "NOT_FOUND; inventory coordinates used",
                        "station_csv_status": "FAILED" if station_id in station_errors else ("DOWNLOADED" if station_id else "NOT_APPLICABLE"),
                        "validation_status": status,
                    })

            print(
                f"Processed ERA5 batch {batch_number}/{math.ceil(len(sites) / batch_size)} "
                f"({len(site_batch)} sites)",
                flush=True,
            )
    finally:
        matched_handle.close()
        connection.close()
        if db_path.exists():
            db_path.unlink()

    for station_id in assigned_station_ids:
        audit = station_audits.get(station_id, {})
        for element in ELEMENTS:
            obs_time_counts = audit.get("obs_time_counts_by_element", {}).get(element, {})
            if not obs_time_counts:
                obs_time_rows.append({
                    "station_id": station_id, "element": element,
                    "obs_time_local_hhmm": "", "count": 0,
                    "obs_time_missing": audit.get("obs_time_missing_by_element", {}).get(element, 0),
                    "obs_time_invalid": audit.get("obs_time_invalid_by_element", {}).get(element, 0),
                })
            for time_value, count in sorted(obs_time_counts.items()):
                obs_time_rows.append({
                    "station_id": station_id,
                    "element": element,
                    "obs_time_local_hhmm": time_value,
                    "count": count,
                    "obs_time_missing": audit.get("obs_time_missing_by_element", {}).get(element, 0),
                    "obs_time_invalid": audit.get("obs_time_invalid_by_element", {}).get(element, 0),
                })

    write_csv(output_dir / "station_assignment_220_sites.csv", assignment_rows)
    write_csv(output_dir / "station_era5_metrics_220_sites.csv", metric_rows)
    write_csv(output_dir / "station_coverage_220_sites.csv", coverage_rows)
    write_csv(output_dir / "station_obs_time_audit_220_sites.csv", obs_time_rows)

    status_counts = dict(Counter(row["status"] for row in metric_rows))
    no_station_count = sum(not row["station_id"] for row in assignments)
    manifest_sources = {
        "ghcnd_inventory": {
            "file": inventory_path.name,
            "sha256": sha256_file(inventory_path),
            "bytes": inventory_path.stat().st_size,
        },
        "ghcnd_station_metadata": {
            "url": STATION_METADATA_URL,
            "file": metadata_path.name if metadata_path.exists() else None,
            "sha256": sha256_file(metadata_path) if metadata_path.exists() else None,
            "bytes": metadata_path.stat().st_size if metadata_path.exists() else None,
            "error": metadata_error,
        },
        "ghcnd_station_csvs": station_file_hashes,
        "era5_raw_responses": era5_raw_manifest,
    }
    outputs = [
        output_dir / "station_assignment_220_sites.csv",
        output_dir / "station_era5_metrics_220_sites.csv",
        output_dir / "station_coverage_220_sites.csv",
        output_dir / "station_era5_matched_daily_220_sites.csv",
        output_dir / "station_obs_time_audit_220_sites.csv",
    ]
    eto_status = {
        "status": "NOT_VALIDATED",
        "reason": (
            "This workflow compares only GHCN-Daily TMAX/TMIN/PRCP. It does not acquire "
            "independent station humidity/dewpoint, wind and radiation/sunshine observations "
            "needed for independent FAO-56 Penman-Monteith ET0 validation."
        ),
    }
    eto_path = output_dir / "eto_validation_status.json"
    eto_path.write_text(json.dumps(eto_status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    outputs.append(eto_path)

    report_lines = [
        "# UzPaC — GHCN-Daily / ERA5 batch validation: 220 archaeological sites",
        "",
        f"- Registry sites: {len(sites)}",
        f"- Site-element assignments: {len(assignments)}",
        f"- Unique GHCN-Daily station CSVs selected: {len(assigned_station_ids)}",
        f"- Expected station candidates from the preceding inventory screen: 46 (current inventory may change)",
        f"- Period: {start.isoformat()} to {end.isoformat()} ({calendar_days:,} calendar days)",
        f"- Station search radius: {radius_km:g} km",
        "- ERA5 model: ERA5; Open-Meteo Historical Weather API; daily UTC values",
        "- Bias convention: ERA5 minus GHCN-Daily station",
        "- Date matching: nominal published date label only; no automatic day shift",
        "- Missing observations: never interpolated, filled or synthesized",
        "",
        "## Execution summary",
        "",
        f"- Status counts: {json.dumps(status_counts, ensure_ascii=False, sort_keys=True)}",
        f"- Site-element assignments without an inventory candidate: {no_station_count}",
        f"- Station CSV download/parse failures: {len(station_errors)}",
        f"- ERA5 site batches with errors: {len(era5_errors)}",
        "",
        "## Quality-control rules",
        "",
        "- Nonblank Q_FLAG values are excluded; blank Q_FLAG values pass the NOAA quality-flag screen.",
        "- Blank DATA_VALUE and -9999 are treated as missing.",
        "- M_FLAG=A is excluded only for PRCP because it denotes multi-day precipitation accumulation.",
        "- M_FLAG=P and M_FLAG=T are excluded only for PRCP (missing-presumed-zero and trace amount without an exact numeric total).",
        "- M_FLAG=L is excluded for TMAX/TMIN because it denotes lagged temperature.",
        "- Other measurement flags (including PRCP B/D and temperature H) are retained and preserved; they are not blanket-rejected.",
        "- All duplicate station-date-element keys are excluded. S_FLAG is retained, not used as a quality rejection.",
        "- GHCN TMAX/TMIN are converted from 0.1 °C to °C; PRCP from 0.1 mm to mm.",
        "",
        "## Metric definitions and coverage",
        "",
        "- Bias = mean(ERA5 − station); MAE = mean(abs(ERA5 − station)); RMSE = sqrt(mean((ERA5 − station)^2)); Pearson r is calculated on paired daily values.",
        "- Coverage is reported both against finite ERA5 days and against all calendar days in the selected period.",
        "- A metric is null when no valid pairs exist; Pearson r is null for fewer than two pairs or a constant series.",
        "- Each site-element receives its own nearest station with nominal inventory overlap; the selected station can differ between TMAX, TMIN and PRCP.",
        "",
        "## Elevation and coordinate interpretation",
        "",
        "- Δz = NOAA station elevation minus Open-Meteo ERA5 API DEM elevation. It is not a measured archaeological-site elevation difference.",
        "- Station distance is calculated from registry site coordinates to NOAA station metadata coordinates; inventory coordinates are used only if station metadata is unavailable.",
        "- All site coordinates are inherited from data/uzb_archaeological_sites.json and are not independently re-verified by this workflow. Region classification status is reported separately and is not treated as coordinate verification.",
        "- ERA5 is gridded model reanalysis with a grid-cell coordinate and API DEM elevation; it is not an in-situ observation at the archaeological site.",
        "",
        "## OBS_TIME and date alignment",
        "",
        "NOAA OBS_TIME is local station HHMM. It is audited and retained. The comparison joins GHCN date labels to ERA5 UTC calendar dates without shifting. OBS_TIME alone does not define the complete 24-hour observation window for every element; therefore the metrics are nominal-date comparisons, not fully synoptic-window-aligned validation.",
        "",
        "## ET0",
        "",
        "**NOT VALIDATED.** TMAX/TMIN/PRCP agreement does not independently validate FAO-56 ET0. Independent humidity/dewpoint, wind and radiation/sunshine observations are not part of this GHCN batch.",
        "",
        "## Scientific limitations",
        "",
        "- Station distance and elevation mismatch do not establish climatic representativeness; terrain, exposure, land cover, relocation and instrument history remain to be reviewed.",
        "- Inventory first/last years are nominal station-element periods, not daily completeness. Actual accepted and paired day counts are reported separately.",
        "- The same-date comparison may contain daily boundary mismatch due to local station observation windows versus ERA5 UTC daily aggregation.",
        "- Precipitation is intermittent and skewed; daily scores should later be supplemented with wet-day, seasonal and monthly diagnostics.",
        "- This is instrumental station/grid consistency testing only. It does not calibrate ancient proxy transfer functions or validate palaeoclimate reconstructions.",
        "- No production formula, source registry record, archaeological identity, or existing scientific result is modified.",
        "",
        "## Outputs",
        "",
        "- station_assignment_220_sites.csv — selected station, distance, elevation and inventory period per site-element.",
        "- station_era5_metrics_220_sites.csv — Bias, MAE, RMSE, Pearson r and valid-day coverage.",
        "- station_coverage_220_sites.csv — denominators, paired days and excluded QC/measurement flags.",
        "- station_era5_matched_daily_220_sites.csv — paired daily values and retained flags.",
        "- station_obs_time_audit_220_sites.csv — OBS_TIME distributions.",
        "- station_validation_manifest_220_sites.json — source and output SHA-256 provenance.",
        "- eto_validation_status.json — explicit ET0 status.",
        "",
        "## Download errors",
        "",
    ]
    report_lines.extend([f"- Station {key}: {value}" for key, value in sorted(station_errors.items())] or ["- None"])
    report_lines.extend(["", "## ERA5 errors", ""])
    report_lines.extend([f"- Site {key}: {value}" for key, value in sorted(era5_errors.items())] or ["- None"])
    report_path = output_dir / "station_validation_report_220_sites.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    outputs.append(report_path)

    manifest = {
        "schema_version": "1.0.0",
        "dataset_id": "UZPAC-GHCND-ERA5-220-SITE-BATCH-VALIDATION",
        "execution_status": "COMPLETED",
        "data_status": (
            "PARTIAL"
            if station_errors or era5_errors or metadata_error or no_station_count
            or any(status != "METRICS_COMPUTED" for status in status_counts)
            else "PROCESSED_WITH_SITE_ELEMENT_RESULTS"
        ),
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "period": {"start": start.isoformat(), "end": end.isoformat(), "calendar_days": calendar_days},
        "site_count": len(sites),
        "site_element_assignment_count": len(assignments),
        "unique_station_count": len(assigned_station_ids),
        "unique_station_ids": assigned_station_ids,
        "expected_unique_station_count_from_inventory_screen": 46,
        "station_search_radius_km": radius_km,
        "era5": {
            "provider": "Open-Meteo Historical Weather API",
            "api": ERA5_API,
            "source_model": "ERA5",
            "provenance_class": "MODELLED",
            "timezone": "UTC",
            "daily_variables": list(ERA5_DAILY_VARIABLES),
            "site_batch_size": batch_size,
            "chunk_years": CHUNK_YEARS,
            "raw_responses": era5_raw_manifest,
        },
        "station_source": {
            "provider": "NOAA GHCN-Daily",
            "bucket": NOAA_BASE,
            "inventory_sha256": sha256_file(inventory_path),
            "station_metadata_url": STATION_METADATA_URL,
            "station_metadata_file": metadata_path.name if metadata_path.exists() else None,
            "station_metadata_sha256": sha256_file(metadata_path) if metadata_path.exists() else None,
            "station_metadata_bytes": metadata_path.stat().st_size if metadata_path.exists() else None,
            "station_metadata_error": metadata_error,
            "station_csvs": station_file_hashes,
        },
        "quality_rules": {
            "Q_FLAG": "Only blank Q_FLAG accepted; nonblank values excluded.",
            "missing": "Blank and -9999 values excluded.",
            "M_FLAG_A": "Excluded for PRCP only: multi-day accumulation.",
            "M_FLAG_P": "Excluded for PRCP only: missing presumed zero.",
            "M_FLAG_T": "Excluded for PRCP only: trace amount without exact numeric value.",
            "M_FLAG_L": "Excluded for TMAX/TMIN: lagged temperature.",
            "other_M_FLAGS": "Retained and preserved; no blanket M_FLAG != A filter.",
            "S_FLAG": "Preserved; not used as a quality rejection.",
            "duplicates": "All duplicate station-date-element keys excluded.",
        },
        "metrics": {
            "bias": "mean(ERA5 - station)",
            "mae": "mean(abs(ERA5 - station))",
            "rmse": "sqrt(mean((ERA5 - station)^2))",
            "pearson_r": "Pearson product-moment correlation on paired daily values",
            "coverage_denominators": ["finite ERA5 days", "all calendar days in requested period"],
            "missing_values": "No interpolation, infilling or synthetic replacement.",
        },
        "date_alignment": (
            "Nominal NOAA date label joined to ERA5 UTC date; OBS_TIME is retained, "
            "but no automatic UTC conversion or day shift is applied."
        ),
        "elevation_definition": (
            "delta_z = NOAA station elevation minus Open-Meteo API DEM elevation; "
            "not a measured archaeological-site elevation."
        ),
        "site_coordinate_provenance": (
            "Inherited from data/uzb_archaeological_sites.json; not independently re-verified."
        ),
        "station_status_counts": status_counts,
        "station_download_errors": station_errors,
        "station_metadata_error": metadata_error,
        "station_qc_audits": station_audits,
        "era5_site_errors": era5_errors,
        "outputs": {
            path.name: {"sha256": sha256_file(path), "bytes": path.stat().st_size}
            for path in outputs
        },
        "et0_validation": eto_status,
        "references": [
            DOC_URL,
            "https://noaa-ghcn-pds.s3.amazonaws.com/",
            "https://open-meteo.com/en/docs/historical-weather-api",
        ],
    }
    manifest_path = output_dir / "station_validation_manifest_220_sites.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return {
        "execution_status": "COMPLETED",
        "data_status": manifest["data_status"],
        "site_count": len(sites),
        "assignment_count": len(assignments),
        "unique_station_count": len(assigned_station_ids),
        "station_download_errors": len(station_errors),
        "era5_site_errors": len(era5_errors),
        "status_counts": status_counts,
        "metrics_csv": str(output_dir / "station_era5_metrics_220_sites.csv"),
        "report": str(report_path),
        "manifest": str(manifest_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("data/uzb_archaeological_sites.json"))
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start", type=date.fromisoformat, default=date(PERIOD_START, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(PERIOD_END, 12, 31))
    parser.add_argument("--radius-km", type=float, default=MAX_RADIUS_KM)
    parser.add_argument("--batch-size", type=int, default=SITE_BATCH_SIZE)
    args = parser.parse_args()
    if args.batch_size < 1 or args.batch_size > 10:
        parser.error("--batch-size must be between 1 and 10 (Open-Meteo multi-location batch)")
    result = run_batch_validation(
        args.registry, args.inventory, args.output_dir,
        args.start, args.end, args.radius_km, args.batch_size,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
