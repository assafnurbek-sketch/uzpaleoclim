#!/usr/bin/env python3
"""Compare selected NOAA GHCN-Daily stations with same-day ERA5 site series.

GHCN-Daily is an independent station-observation source; ERA5 is gridded
model reanalysis. This script performs a date-label comparison, not a claim
that local station observation windows are identical to UTC calendar days.
It never interpolates missing observations and never validates ET0 from GHCN-Daily.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

AWS_BASE = "https://noaa-ghcn-pds.s3.amazonaws.com"
STATION_METADATA_URL = f"{AWS_BASE}/ghcnd-stations.txt"
STATIONS = {
    "UZM00038611": {"name": "Namangan", "target_site": "AXSIKENT"},
    "UZM00038583": {"name": "Syr-Dar'ja", "target_site": "QANQA"},
    "UZM00038591": {"name": "Kokaral", "target_site": "QANQA"},
    "UZM00038457": {"name": "Tashkent", "target_site": "QANQA"},
}
ELEMENTS = ("TMAX", "TMIN", "PRCP")
EXCLUDED_MEASUREMENT_FLAGS = {
    "T": "trace_precipitation_amount_unquantified",
    "A": "multi_day_accumulation_not_single_day",
    "P": "missing_presumed_zero_not_observed",
}
DOC_URL = "https://www.ncei.noaa.gov/pub/data/cdo/documentation/GHCND_documentation.pdf"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, destination: Path, retries: int = 3) -> bytes:
    destination.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "UzPaC-independent-station-validation/1.0"}
            )
            with urllib.request.urlopen(request, timeout=120) as response:
                payload = response.read()
            if not payload:
                raise RuntimeError(f"Empty response from {url}")
            if payload.lstrip().startswith(b"<?xml"):
                raise RuntimeError(f"AWS returned XML instead of CSV data: {url}")
            destination.write_bytes(payload)
            return payload
        except (urllib.error.URLError, TimeoutError, OSError, RuntimeError) as exc:
            last_error = exc
            if attempt + 1 < retries:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Could not download {url}: {last_error}") from last_error


def parse_station_metadata(payload: bytes) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for line in payload.decode("ascii", errors="replace").splitlines():
        if len(line) < 37:
            continue
        station_id = line[0:11].strip()
        if station_id not in STATIONS:
            continue
        try:
            latitude = float(line[12:20])
            longitude = float(line[21:30])
            elevation = float(line[31:37]) if line[31:37].strip() else None
            if elevation is not None and elevation <= -900:
                elevation = None
            if abs(latitude) > 90 or abs(longitude) > 180:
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
        except ValueError:
            continue
    missing = sorted(set(STATIONS) - set(result))
    if missing:
        raise RuntimeError(f"Station metadata missing expected GHCN IDs: {missing}")
    return result


def parse_obs_time(value: str) -> tuple[str | None, bool]:
    raw = value.strip()
    if not raw:
        return None, True
    if len(raw) != 4 or not raw.isdigit():
        return raw, False
    hour, minute = int(raw[:2]), int(raw[2:])
    if hour > 23 or minute > 59:
        return raw, False
    return raw, True


def parse_station_csv(
    payload: bytes, expected_station_id: str, start: date, end: date
) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[str, Any]]:
    """Parse headerless NOAA by-station CSV; reject flagged/ambiguous values."""
    text = payload.decode("utf-8-sig", errors="replace")
    accepted: list[dict[str, Any]] = []
    counters: Counter[str] = Counter()
    seen: Counter[tuple[str, str]] = Counter()
    obs_time_counts: dict[str, Counter[str]] = defaultdict(Counter)
    invalid_obs_times: Counter[str] = Counter()
    missing_obs_times: Counter[str] = Counter()

    for row in csv.reader(io.StringIO(text)):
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

        if raw_value == "" or raw_value == "-9999":
            counters[f"{element}_missing_sentinel_or_blank"] += 1
            continue
        try:
            value_raw = int(raw_value)
        except ValueError:
            counters["invalid_numeric_rows"] += 1
            continue
        if q_flag:
            counters[f"{element}_quality_flag_rejected"] += 1
            continue

        obs_time_value, obs_time_valid = parse_obs_time(obs_time)
        if obs_time_value is None:
            missing_obs_times[element] += 1
        elif not obs_time_valid:
            invalid_obs_times[element] += 1
        else:
            obs_time_counts[element][obs_time_value] += 1

        if m_flag in EXCLUDED_MEASUREMENT_FLAGS:
            counters[f"{element}_measurement_{m_flag}_excluded"] += 1
            if m_flag == "T" and element == "PRCP":
                counters["PRCP_trace_days"] += 1
            continue
        if m_flag == "L" and element in {"TMAX", "TMIN", "TAVG"}:
            counters[f"{element}_measurement_L_lagged_excluded"] += 1
            continue

        scale = 10.0  # GHCN-Daily TMAX/TMIN in 0.1 °C; PRCP in 0.1 mm.
        value = value_raw / scale
        accepted.append({
            "station_id": station_id,
            "date": day.isoformat(),
            "element": element,
            "value_raw": value_raw,
            "value": value,
            "m_flag": m_flag,
            "q_flag": q_flag,
            "s_flag": s_flag,
            "obs_time": obs_time_value or "",
            "obs_time_valid": obs_time_valid,
        })

    duplicates = {key for key, count in seen.items() if count > 1}
    if duplicates:
        counters["duplicate_date_element_keys_excluded"] += len(duplicates)
    values: dict[tuple[str, str], dict[str, Any]] = {}
    for item in accepted:
        key = (item["date"], item["element"])
        if key in duplicates:
            continue
        values[key] = item

    counters["accepted_values"] = len(values)
    counters["unique_obs_times"] = sum(len(counts) for counts in obs_time_counts.values())
    audit = {
        "counters": dict(counters),
        "obs_time_counts_by_element": {
            element: dict(sorted(counts.items()))
            for element, counts in obs_time_counts.items()
        },
        "obs_time_missing_by_element": dict(missing_obs_times),
        "obs_time_invalid_by_element": dict(invalid_obs_times),
        "obs_time_interpretation": "local station time HHMM, as reported by NOAA",
        "date_alignment_policy": (
            "Retain the NOAA date label and OBS_TIME; no automatic UTC conversion or "
            "day shift is applied because OBS_TIME alone does not define the complete "
            "24-hour accumulation window for each element."
        ),
    }
    return values, audit


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def read_era5(path: Path, start: date, end: date) -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, Any]]:
    by_site: dict[str, dict[str, dict[str, float]]] = defaultdict(dict)
    elevations: dict[str, set[float]] = defaultdict(set)
    coordinates: dict[str, set[tuple[float, float]]] = defaultdict(set)
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {
            "date", "site_id", "requested_latitude", "requested_longitude",
            "site_elevation_m_api_dem", "tmax_c", "tmin_c", "precipitation_mm_day",
        }
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise RuntimeError(f"ERA5 CSV missing required columns: {sorted(missing)}")
        for row in reader:
            site_id = row["site_id"].strip().upper()
            if site_id not in {"AXSIKENT", "QANQA"}:
                continue
            day = date.fromisoformat(row["date"])
            if day < start or day > end:
                continue
            if day.isoformat() in by_site[site_id]:
                raise RuntimeError(f"Duplicate ERA5 date for {site_id}: {day}")
            record: dict[str, float] = {}
            for key, column in (
                ("TMAX", "tmax_c"), ("TMIN", "tmin_c"),
                ("PRCP", "precipitation_mm_day"),
            ):
                value = row.get(column, "")
                record[key] = float(value) if value not in ("", "None", "nan") else math.nan
            by_site[site_id][day.isoformat()] = record
            if row.get("site_elevation_m_api_dem"):
                elevations[site_id].add(float(row["site_elevation_m_api_dem"]))
            coordinates[site_id].add((float(row["requested_latitude"]), float(row["requested_longitude"])))
    for site_id in ("AXSIKENT", "QANQA"):
        if not by_site.get(site_id):
            raise RuntimeError(f"ERA5 CSV has no rows for required site {site_id}")
        if len(elevations[site_id]) > 1:
            raise RuntimeError(f"ERA5 DEM elevation changes within {site_id} series")
        if len(coordinates[site_id]) != 1:
            raise RuntimeError(f"ERA5 requested coordinates change within {site_id} series")
    return by_site, {
        "site_row_counts": {key: len(value) for key, value in by_site.items()},
        "site_dem_elevation_m": {
            key: next(iter(value)) if value else None for key, value in elevations.items()
        },
        "site_coordinates": {
            key: {"latitude": next(iter(value))[0], "longitude": next(iter(value))[1]}
            for key, value in coordinates.items() if value
        },
    }


def calculate_metrics(pairs: list[tuple[float, float]]) -> dict[str, Any]:
    """Metrics use ERA5 minus station as the signed error convention."""
    n = len(pairs)
    if not n:
        return {"n": 0, "bias": None, "mae": None, "rmse": None, "pearson_r": None}
    errors = [model - observed for model, observed in pairs]
    bias = sum(errors) / n
    mae = sum(abs(value) for value in errors) / n
    rmse = math.sqrt(sum(value * value for value in errors) / n)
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


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_validation(era5_csv: Path, output_dir: Path, start: date, end: date) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = output_dir / "raw"
    era5, era5_audit = read_era5(era5_csv, start, end)

    metadata_path = raw_dir / "ghcnd-stations.txt"
    metadata_payload = download(STATION_METADATA_URL, metadata_path)
    station_metadata = parse_station_metadata(metadata_payload)

    raw_inputs: dict[str, dict[str, Any]] = {
        metadata_path.name: {
            "url": STATION_METADATA_URL,
            "sha256": sha256_bytes(metadata_payload),
            "bytes": len(metadata_payload),
        }
    }
    all_metrics: list[dict[str, Any]] = []
    coverage_rows: list[dict[str, Any]] = []
    matched_rows: list[dict[str, Any]] = []
    obs_audit_rows: list[dict[str, Any]] = []
    download_errors: dict[str, str] = {}
    station_summaries: dict[str, Any] = {}

    for station_id, config in STATIONS.items():
        url = f"{AWS_BASE}/csv/by_station/{station_id}.csv"
        raw_path = raw_dir / f"{station_id}.csv"
        try:
            payload = download(url, raw_path)
            raw_inputs[raw_path.name] = {
                "url": url, "sha256": sha256_bytes(payload), "bytes": len(payload)
            }
            observations, audit = parse_station_csv(payload, station_id, start, end)
        except Exception as exc:
            download_errors[station_id] = str(exc)
            observations = {}
            audit = {
                "counters": {},
                "obs_time_counts_by_element": {},
                "obs_time_missing_by_element": {},
                "obs_time_invalid_by_element": {},
                "obs_time_interpretation": "not available",
                "date_alignment_policy": "not available because station file was not acquired",
            }

        metadata = station_metadata[station_id]
        site_id = config["target_site"]
        site_rows = era5[site_id]
        site_days = set(site_rows)
        station_days_by_element = {
            element: {day for day, obs_element in observations if obs_element == element}
            for element in ELEMENTS
        }
        site_coordinates = era5_audit["site_coordinates"][site_id]
        station_distance = haversine_km(
            site_coordinates["latitude"], site_coordinates["longitude"],
            metadata["latitude"], metadata["longitude"],
        )
        site_elevation = era5_audit["site_dem_elevation_m"].get(site_id)
        elevation_difference = (
            metadata["elevation_m"] - site_elevation
            if metadata["elevation_m"] is not None and site_elevation is not None else None
        )

        for element in ELEMENTS:
            valid_pairs: list[tuple[float, float]] = []
            station_dates = station_days_by_element[element]
            for day in sorted(site_days & station_dates):
                station_record = observations[(day, element)]
                station_value = station_record["value"]
                era5_value = site_rows[day][element]
                if not math.isfinite(era5_value):
                    continue
                valid_pairs.append((era5_value, station_value))
                matched_rows.append({
                    "station_id": station_id,
                    "station_name": config["name"],
                    "target_site": site_id,
                    "date": day,
                    "element": element,
                    "era5_value": era5_value,
                    "station_value": station_value,
                    "error_era5_minus_station": era5_value - station_value,
                    "station_m_flag": station_record["m_flag"],
                    "station_q_flag": station_record["q_flag"],
                    "station_s_flag": station_record["s_flag"],
                    "obs_time_local_hhmm": station_record["obs_time"],
                })
            metrics = calculate_metrics(valid_pairs)
            denominator = sum(1 for day in site_days if math.isfinite(site_rows[day][element]))
            coverage_pct = (metrics["n"] / denominator * 100.0) if denominator else None
            metric_row = {
                "station_id": station_id,
                "station_name": config["name"],
                "target_site": site_id,
                "element": element,
                "unit": "degC" if element in {"TMAX", "TMIN"} else "mm",
                "n_pairs": metrics["n"],
                "era5_days_with_value": denominator,
                "distance_to_target_site_km": round(station_distance, 3),
                "station_minus_era5_dem_elevation_m": elevation_difference,
                "coverage_pct_of_era5_days": coverage_pct,
                "bias_era5_minus_station": metrics["bias"],
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "pearson_r": metrics["pearson_r"],
            }
            all_metrics.append(metric_row)
            counters = audit["counters"]
            coverage_rows.append({
                "station_id": station_id,
                "station_name": config["name"],
                "target_site": site_id,
                "element": element,
                "era5_days_with_value": denominator,
                "distance_to_target_site_km": round(station_distance, 3),
                "station_minus_era5_dem_elevation_m": elevation_difference,
                "station_valid_days_in_period": len(station_dates),
                "matched_valid_pairs": metrics["n"],
                "coverage_pct_of_era5_days": coverage_pct,
                "q_flag_rejected": counters.get(f"{element}_quality_flag_rejected", 0),
                "missing_or_minus9999": counters.get(f"{element}_missing_sentinel_or_blank", 0),
                "trace_precip_days": counters.get("PRCP_trace_days", 0) if element == "PRCP" else 0,
                "multi_day_accumulations_excluded": counters.get(f"{element}_measurement_A_excluded", 0),
                "other_measurement_flag_exclusions": sum(
                    value for key, value in counters.items()
                    if key.startswith(f"{element}_measurement_") and key.endswith("_excluded")
                    and not key.endswith("_A_excluded")
                ),
                "duplicate_date_element_keys_excluded": counters.get("duplicate_date_element_keys_excluded", 0),
            })

        for element in ELEMENTS:
            obs_audit_rows.append({
                "station_id": station_id,
                "station_name": config["name"],
                "element": element,
                "obs_time_counts_json": json.dumps(
                    audit["obs_time_counts_by_element"].get(element, {}), sort_keys=True
                ),
                "obs_time_missing_rows": audit["obs_time_missing_by_element"].get(element, 0),
                "obs_time_invalid_rows": audit["obs_time_invalid_by_element"].get(element, 0),
                "obs_time_interpretation": audit["obs_time_interpretation"],
                "date_alignment_policy": audit["date_alignment_policy"],
            })

        station_summaries[station_id] = {
            "name": config["name"],
            "target_site": site_id,
            "station_metadata": metadata,
            "distance_to_target_site_km": round(station_distance, 3),
            "station_minus_era5_dem_elevation_m": elevation_difference,
            "download_status": "DOWNLOADED" if station_id not in download_errors else "FAILED",
            "download_error": download_errors.get(station_id),
            "observation_audit": audit,
        }

    metrics_path = output_dir / "station_era5_metrics.csv"
    coverage_path = output_dir / "station_coverage.csv"
    matched_path = output_dir / "station_era5_matched_daily.csv"
    obs_path = output_dir / "station_obs_time_audit.csv"
    write_csv(metrics_path, all_metrics, [
        "station_id", "station_name", "target_site", "element", "unit", "n_pairs",
        "era5_days_with_value", "distance_to_target_site_km",
        "station_minus_era5_dem_elevation_m", "coverage_pct_of_era5_days", "bias_era5_minus_station",
        "mae", "rmse", "pearson_r",
    ])
    write_csv(coverage_path, coverage_rows, [
        "station_id", "station_name", "target_site", "element", "era5_days_with_value", "distance_to_target_site_km",
        "station_minus_era5_dem_elevation_m", "station_valid_days_in_period",
        "matched_valid_pairs", "coverage_pct_of_era5_days",
        "q_flag_rejected", "missing_or_minus9999", "trace_precip_days",
        "multi_day_accumulations_excluded", "other_measurement_flag_exclusions",
        "duplicate_date_element_keys_excluded",
    ])
    write_csv(matched_path, matched_rows, [
        "station_id", "station_name", "target_site", "date", "element", "era5_value",
        "station_value", "error_era5_minus_station", "station_m_flag", "station_q_flag",
        "station_s_flag", "obs_time_local_hhmm",
    ])
    write_csv(obs_path, obs_audit_rows, [
        "station_id", "station_name", "element", "obs_time_counts_json",
        "obs_time_missing_rows", "obs_time_invalid_rows", "obs_time_interpretation",
        "date_alignment_policy",
    ])

    et0_status = {
        "status": "NOT_VALIDATED",
        "reason": (
            "GHCN-Daily station comparisons of TMAX, TMIN and PRCP do not validate "
            "FAO-56 reference ET0. Independent ET0 validation requires suitable station "
            "humidity/dewpoint, wind, radiation or sunshine-duration observations, plus "
            "compatible temporal aggregation and station metadata."
        ),
        "era5_et0_column_used": False,
        "station_et0_observed": False,
    }
    et0_path = output_dir / "eto_validation_status.json"
    et0_path.write_text(json.dumps(et0_status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    output_files = [metrics_path, coverage_path, matched_path, obs_path, et0_path]
    manifest = {
        "schema_version": "1.0.0",
        "dataset_id": "UZPAC-GHCND-ERA5-STATION-COMPARISON",
        "provenance": {
            "station_data": "OBSERVED_NOAA_GHCN_DAILY",
            "era5_data": "MODELLED_ERA5_REANALYSIS",
            "comparison_type": "same_labelled_calendar_date_not_synoptic_window_aligned",
        },
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "retrieved_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "station_sources": raw_inputs,
        "era5_input": {
            "path": str(era5_csv),
            "sha256": sha256_file(era5_csv),
            "bytes": era5_csv.stat().st_size,
            "audit": era5_audit,
        },
        "stations": station_summaries,
        "metric_convention": {
            "bias": "mean(ERA5 - station)",
            "mae": "mean(abs(ERA5 - station))",
            "rmse": "sqrt(mean((ERA5 - station)^2))",
            "pearson_r": "Pearson product-moment correlation on paired daily values",
            "missing_values": "No interpolation, infilling or synthetic replacement",
        },
        "quality_rules": {
            "Q_FLAG": "Only blank Q_FLAG accepted; nonblank quality-flagged values excluded",
            "-9999": "Missing sentinel excluded",
            "M_FLAG=T": "Trace precipitation retained in audit counts but excluded from numeric PRCP metrics",
            "M_FLAG=A": "Multi-day accumulation excluded from single-day PRCP metrics",
            "M_FLAG=P": "Missing-presumed-zero excluded as not a measured zero",
            "M_FLAG=L": "Lagged TMAX/TMIN excluded",
            "OBS_TIME": "Parsed and retained as local station HHMM; no automatic day shift or UTC conversion",
            "duplicates": "All duplicate station-date-element keys excluded",
        },
        "et0_validation": et0_status,
        "output_files": {
            path.name: {"sha256": sha256_file(path), "bytes": path.stat().st_size}
            for path in output_files
        },
        "download_errors": download_errors,
        "limitations": [
            "ERA5 is gridded reanalysis, not a station observation; station-to-grid elevation and distance mismatch remain.",
            "Daily values are paired by nominal date label. OBS_TIME is local station time and does not by itself define the full 24-hour observation window.",
            "Same-date comparison can contain a day-boundary mismatch for TMAX/TMIN and precipitation; results are a first-pass station/grid consistency check.",
            "GHCN-Daily is a composite archive; station history, relocation, instrument changes and source flags require separate homogeneity review.",
            "Daily precipitation is highly skewed and intermittent; correlation and aggregate error metrics should be supplemented by wet-day and seasonal diagnostics.",
            "No station value is transferred to an archaeological site as if it were a site observation.",
            "GHCN-Daily TMAX/TMIN/PRCP comparison does not validate FAO-56 ET0.",
        ],
        "references": [
            DOC_URL,
            "https://noaa-ghcn-pds.s3.amazonaws.com/",
        ],
    }
    manifest_path = output_dir / "station_validation_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")

    report_lines = [
        "# UzPaC — GHCN-Daily / ERA5 station comparison",
        "",
        f"- Period: {start.isoformat()} to {end.isoformat()}",
        "- Station source: NOAA GHCN-Daily per-station CSV on AWS Open Data",
        "- Model comparison: ERA5 gridded daily reanalysis",
        "- Bias sign: ERA5 minus station",
        "- No interpolation or missing-value substitution.",
        "",
        "## Daily metrics",
        "",
        "| Station | Target | Element | N | Coverage (%) | Bias | MAE | RMSE | Pearson r |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in all_metrics:
        def fmt(value: Any) -> str:
            return "NA" if value is None else f"{value:.4f}"
        report_lines.append(
            f"| {row['station_name']} ({row['station_id']}) | {row['target_site']} | "
            f"{row['element']} | {row['n_pairs']} | {fmt(row['coverage_pct_of_era5_days'])} | "
            f"{fmt(row['bias_era5_minus_station'])} | {fmt(row['mae'])} | "
            f"{fmt(row['rmse'])} | {fmt(row['pearson_r'])} |"
        )
    report_lines.extend([
        "",
        "## ET0 validation",
        "",
        "**NOT VALIDATED.** GHCN-Daily TMAX/TMIN/PRCP metrics are not ET0 validation. "
        "Independent FAO-56 ET0 validation requires station humidity/dewpoint, wind and "
        "radiation/sunshine inputs with compatible daily observation windows.",
        "",
        "## OBS_TIME and date alignment",
        "",
        "NOAA documents OBS_TIME as local station time. The value is retained and audited. "
        "No automatic UTC conversion or ±1-day shift is applied: OBS_TIME alone does not "
        "identify the exact accumulation window for every daily element. Consequently, "
        "metrics are nominal-date comparisons and must not be interpreted as perfectly "
        "synoptic-day-aligned validation.",
        "",
        "## Quality controls",
        "",
        "- Nonblank Q_FLAG values are excluded.",
        "- Blank values and -9999 are excluded.",
        "- Trace precipitation (M_FLAG=T), multi-day accumulations (M_FLAG=A), "
        "and missing-presumed-zero values (M_FLAG=P) are excluded from numeric PRCP metrics.",
        "- Lagged temperature observations (M_FLAG=L) are excluded from TMAX/TMIN metrics.",
        "- Duplicate station-date-element records are all excluded.",
        "- No missing values are interpolated or filled.",
        "",
        "## Limitations",
        "",
    ])
    report_lines.extend(f"- {item}" for item in manifest["limitations"])
    report_path = output_dir / "station_validation_report.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    # Add report itself to the manifest output inventory after writing it.
    manifest["output_files"][report_path.name] = {
        "sha256": sha256_file(report_path), "bytes": report_path.stat().st_size
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")

    return {
        "metrics_rows": len(all_metrics),
        "matched_daily_rows": len(matched_rows),
        "coverage_rows": len(coverage_rows),
        "download_errors": download_errors,
        "manifest": str(manifest_path),
        "report": str(report_path),
        "status": "COMPLETE" if not download_errors else "PARTIAL",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--era5-csv", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start", type=date.fromisoformat, default=date(1950, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2025, 12, 31))
    args = parser.parse_args()
    if args.start > args.end:
        parser.error("--start must not be after --end")
    result = run_validation(args.era5_csv, args.output_dir, args.start, args.end)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["status"] == "COMPLETE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
