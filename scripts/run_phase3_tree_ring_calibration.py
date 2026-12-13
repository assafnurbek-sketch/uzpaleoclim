#!/usr/bin/env python3
"""Reproducible Phase-3 calibration experiment for high-elevation Picea tree rings.

The pipeline fetches ERA5/ERA5-Land daily reanalysis and (when available) the
nearby Tien-Shan GHCN-Daily station record. Proxy chronology construction is
unsupervised and uses tree-ring measurements only; all climate-model fitting,
season selection and scaling use the calibration interval only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

API_URL = "https://archive-api.open-meteo.com/v1/archive"
NOAA_STATIONS_URL = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-stations.txt"
NOAA_DAILY_URL = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/{station_id}.dly"
START_YEAR = 1959
CALIBRATION_END = 1980
VALIDATION_END = 2005
STATION_VALIDATION_END = 1995
MIN_TRAIN = 18
MIN_TEST = 12

SITES = [
    {"id": "KYRG012", "name": "Koeliu", "path": "data/treerings/kyrg012-rwl-noaa.txt",
     "lat": 42.2058, "lon": 79.049, "elevation_m": 2827, "last_year": 2005,
     "species": "Picea schrenkiana"},
    {"id": "KYRG013", "name": "Engilchek", "path": "data/treerings/kyrg013-rwl-noaa.txt",
     "lat": 42.152, "lon": 79.463, "elevation_m": 2950, "last_year": 2006,
     "species": "Picea schrenkiana"},
    {"id": "KYRG014", "name": "Kok-Kiya", "path": "data/treerings/kyrg014-rwl-noaa.txt",
     "lat": 42.4139, "lon": 78.9603, "elevation_m": 3010, "last_year": 2005,
     "species": "Picea schrenkiana"},
    {"id": "KYRG015", "name": "Engilchek NAN", "path": "data/treerings/kyrg015-rwl-noaa.txt",
     "lat": 42.15, "lon": 79.45, "elevation_m": 3050, "last_year": 2005,
     "species": "Picea schrenkiana"},
]
STATION = {
    "id": "TIAN-SHAN-WMO-36982",
    "name": "Tien-Shan",
    "wmo_id": "36982",
    "lat": 41.88,
    "lon": 78.23,
    "elevation_m": 3635,
    "relocation_note": "Published studies place the relocation in August 1996 or 1997; validation ends in 1995 to exclude the transition year."
}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def http_get(url: str, timeout: int = 45) -> bytes:
    last_error: Exception | None = None
    for attempt in range(4):
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "UzPaC-Phase3-Calibration/1.0 (reproducible research)",
                "Accept": "application/json,text/plain,*/*",
                "Connection": "close",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            body = exc.read(1000).decode("utf-8", errors="replace")
            last_error = RuntimeError(f"HTTP {exc.code}: {body}")
            if exc.code not in {408, 425, 429, 500, 502, 503, 504}:
                break
            retry_after = exc.headers.get("Retry-After")
            delay = float(retry_after) if retry_after and retry_after.isdigit() else 3 * (attempt + 1)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            delay = 3 * (attempt + 1)
        if attempt < 3:
            print(
                f"Transient source download failure (attempt {attempt + 1}/4); "
                f"retrying in {delay}s: {last_error}",
                flush=True,
            )
            time.sleep(delay)
    raise RuntimeError(f"Download failed after retries: {url}: {last_error}")


def parse_rwl(path: Path) -> tuple[dict[str, dict[int, float]], dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    header_index = next((i for i, line in enumerate(lines) if line.startswith("age_CE\t")), None)
    if header_index is None:
        raise ValueError(f"No age_CE tabular header in {path}")
    metadata: dict[str, str] = {}
    for line in lines:
        if not line.startswith("#"):
            continue
        stripped = line[1:].strip()
        if ":" in stripped:
            key, value = stripped.split(":", 1)
            if key in {
                "Site_Name", "Northernmost_Latitude", "Easternmost_Longitude",
                "Elevation_m", "First_Year", "Last_Year", "Species_Name",
                "Investigators", "NOAA_Landing_Page", "DOI",
            }:
                metadata[key] = value.strip()
    reader = csv.DictReader(lines[header_index:], delimiter="\t")
    series: dict[str, dict[int, float]] = defaultdict(dict)
    for row in reader:
        if not row:
            continue
        try:
            year = int(row["age_CE"])
        except (ValueError, TypeError, KeyError):
            continue
        for key, raw in row.items():
            if key == "age_CE" or raw is None:
                continue
            raw = raw.strip()
            if not raw or raw.upper() == "NA":
                continue
            try:
                value = float(raw)
            except ValueError:
                continue
            # NOAA RWL files may contain missing/end markers; only positive
            # finite measured widths are retained for ratio chronology work.
            if math.isfinite(value) and 0 < value < 900:
                series[key][year] = value
    return dict(series), metadata


def standardize_core(
    values: dict[int, float],
    fit_start: int = START_YEAR,
    fit_end: int = CALIBRATION_END,
) -> dict[int, float]:
    """Fit each core's log-linear detrending curve using calibration years only."""
    ordered = sorted(values.items())
    fit_values = [
        (year, width) for year, width in ordered
        if fit_start <= year <= fit_end and width > 0
    ]
    if len(ordered) < 30 or len(fit_values) < MIN_TRAIN:
        return {}
    xs = [float(year) for year, _ in fit_values]
    ys = [math.log(width) for _, width in fit_values]
    xbar = statistics.mean(xs)
    ybar = statistics.mean(ys)
    denominator = sum((x - xbar) ** 2 for x in xs)
    if denominator <= 0:
        return {}
    slope = sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys)) / denominator
    intercept = ybar - slope * xbar
    residuals = {
        year: width / math.exp(intercept + slope * year)
        for year, width in ordered if width > 0
    }
    fit_residuals = [
        residuals[year] for year, _ in fit_values if year in residuals
    ]
    mean_index = statistics.mean(fit_residuals) if fit_residuals else 0.0
    if not math.isfinite(mean_index) or mean_index <= 0:
        return {}
    return {year: value / mean_index for year, value in residuals.items()}


def pearson(x: list[float], y: list[float]) -> float | None:
    if len(x) != len(y) or len(x) < 3:
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    sx = math.sqrt(sum((v - mx) ** 2 for v in x))
    sy = math.sqrt(sum((v - my) ** 2 for v in y))
    if sx == 0 or sy == 0:
        return None
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def build_chronology(site: dict[str, Any], root: Path) -> dict[str, Any]:
    raw, metadata = parse_rwl(root / site["path"])
    standardized: dict[str, dict[int, float]] = {}
    for core, values in raw.items():
        overlap = sum(START_YEAR <= year <= VALIDATION_END for year in values)
        if len(values) < 30 or overlap < 20:
            continue
        index = standardize_core(values, START_YEAR, CALIBRATION_END)
        if index:
            standardized[core] = index

    years = range(START_YEAR, VALIDATION_END + 1)
    chronology: dict[int, float] = {}
    depth: dict[int, int] = {}
    for year in years:
        values = [series[year] for series in standardized.values() if year in series]
        if values:
            chronology[year] = statistics.median(values)
            depth[year] = len(values)

    train_values = [chronology[y] for y in range(START_YEAR, CALIBRATION_END + 1)
                    if y in chronology and depth.get(y, 0) >= 5]
    if len(train_values) < MIN_TRAIN:
        raise ValueError(f"{site['id']}: insufficient chronology values in calibration interval")
    center = statistics.mean(train_values)
    scale = statistics.stdev(train_values)
    if scale <= 0:
        raise ValueError(f"{site['id']}: zero chronology variance in calibration interval")
    chronology_z = {year: (value - center) / scale for year, value in chronology.items()}

    # Mean inter-series correlation over the calibration interval only.
    core_ids = sorted(standardized)
    pair_correlations: list[float] = []
    for i, first in enumerate(core_ids):
        for second in core_ids[i + 1:]:
            shared = sorted(
                year for year in range(START_YEAR, CALIBRATION_END + 1)
                if year in standardized[first] and year in standardized[second]
            )
            if len(shared) >= 12:
                corr = pearson(
                    [standardized[first][year] for year in shared],
                    [standardized[second][year] for year in shared],
                )
                if corr is not None:
                    pair_correlations.append(corr)
    rbar = statistics.mean(pair_correlations) if pair_correlations else None
    eps: dict[int, float | None] = {}
    for year, n in depth.items():
        if rbar is None or rbar <= 0:
            eps[year] = None
        else:
            eps[year] = (n * rbar) / (n * rbar + (1 - rbar))

    return {
        "chronology": chronology_z,
        "depth": depth,
        "eps": eps,
        "series_count": len(standardized),
        "raw_series_count": len(raw),
        "mean_interseries_correlation_calibration": rbar,
        "mean_sample_depth_calibration": statistics.mean(
            depth[y] for y in range(START_YEAR, CALIBRATION_END + 1) if y in depth
        ),
        "mean_eps_calibration": statistics.mean(
            [eps[y] for y in range(START_YEAR, CALIBRATION_END + 1)
             if eps.get(y) is not None]
        ) if any(eps.get(y) is not None for y in range(START_YEAR, CALIBRATION_END + 1)) else None,
        "fraction_eps_085_calibration": (
            sum(1 for y in range(START_YEAR, CALIBRATION_END + 1)
                if eps.get(y) is not None and eps[y] >= 0.85)
            / max(1, sum(1 for y in range(START_YEAR, CALIBRATION_END + 1) if y in eps))
        ),
        "metadata": metadata,
    }


def chunks(start: int, end: int, width: int = 5) -> list[tuple[int, int]]:
    return [(year, min(year + width - 1, end)) for year in range(start, end + 1, width)]


def fetch_reanalysis(
    locations: list[dict[str, Any]],
    output_dir: Path,
    models_to_fetch: dict[str, str] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    selected_models = models_to_fetch or {
        "era5": "temperature_2m_mean,precipitation_sum",
        "era5_land": "temperature_2m_mean",
    }
    climate: dict[str, dict[str, dict[str, dict[str, float | None]]]] = {
        model: {loc["id"]: {} for loc in locations}
        for model in selected_models
    }
    manifest: dict[str, Any] = {
        "provider": "Open-Meteo Historical Weather API",
        "endpoint": API_URL,
        "license": "CC BY 4.0",
        "timezone": "UTC",
        "cell_selection": "land",
        "elevation": "Proxy sites use native grid elevation because PAGES2k and raw-RWL metadata conflict; station elevation is downscaled only when verified.",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "models": {},
        "locations": {},
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    lats = ",".join(str(loc["lat"]) for loc in locations)
    lons = ",".join(str(loc["lon"]) for loc in locations)
    elevations = ",".join(
        str(loc["elevation_m"]) if loc.get("elevation_m") is not None else "nan"
        for loc in locations
    )

    for model, daily_vars in selected_models.items():
        model_hashes: list[dict[str, Any]] = []
        for first, last in chunks(START_YEAR, VALIDATION_END, 5):
            params = {
                "latitude": lats,
                "longitude": lons,
                "elevation": elevations,
                "start_date": f"{first}-01-01",
                "end_date": f"{last}-12-31",
                "daily": daily_vars,
                "timezone": "UTC",
                "models": model,
                "cell_selection": "land",
            }
            url = API_URL + "?" + urllib.parse.urlencode(params)
            print(f"Downloading {model} daily climate: {first}-{last}", flush=True)
            raw = http_get(url)
            digest = sha256_bytes(raw)
            json_path = output_dir / f"{model}_{first}_{last}.json"
            json_path.write_bytes(raw)
            model_hashes.append({
                "file": json_path.name,
                "sha256": digest,
                "start_date": params["start_date"],
                "end_date": params["end_date"],
                "query": params,
            })
            print(f"Downloaded {model} {first}-{last}: {len(raw)} bytes", flush=True)
            time.sleep(1.0)
            decoded = json.loads(raw.decode("utf-8"))
            responses = decoded if isinstance(decoded, list) else [decoded]
            if len(responses) != len(locations):
                raise ValueError(
                    f"{model} returned {len(responses)} locations; expected {len(locations)}"
                )
            for loc, response in zip(locations, responses):
                daily = response.get("daily") or {}
                times = daily.get("time") or []
                temps = daily.get("temperature_2m_mean") or [None] * len(times)
                precs = daily.get("precipitation_sum") or [None] * len(times)
                if len(times) != len(temps) or len(times) != len(precs):
                    raise ValueError(f"{model} daily arrays have inconsistent lengths")
                if loc["id"] not in manifest["locations"]:
                    manifest["locations"][loc["id"]] = {
                        "requested_latitude": loc["lat"],
                        "requested_longitude": loc["lon"],
                        "requested_elevation_m": loc.get("elevation_m"),
                        "grid_latitude": response.get("latitude"),
                        "grid_longitude": response.get("longitude"),
                        "response_elevation_m": response.get("elevation"),
                        "elevation_parameter_m": loc.get("elevation_m"),
                        "elevation_mode": (
                            "statistical_downscaling_to_verified_elevation"
                            if loc.get("elevation_m") is not None
                            else "native_grid_elevation_no_downscaling"
                        ),
                        "daily_units": response.get("daily_units"),
                        "timezone": response.get("timezone"),
                    }
                for index, date in enumerate(times):
                    climate[model][loc["id"]][date] = {
                        "temperature_2m_mean": temps[index],
                        "precipitation_sum": precs[index],
                    }
        manifest["models"][model] = {
            "daily_variables": daily_vars.split(","),
            "files": model_hashes,
        }
    return climate, manifest


def fetch_tien_shan_station(output_dir: Path) -> dict[str, Any]:
    """Fetch GHCN-Daily station metadata and observations for WMO 36982 if archived."""
    stations_bytes = http_get(NOAA_STATIONS_URL)
    station_sha = sha256_bytes(stations_bytes)
    matches = []
    for line in stations_bytes.decode("utf-8", errors="replace").splitlines():
        if len(line) < 85:
            continue
        wmo = line[80:85].strip()
        name = line[41:71].strip()
        if wmo == STATION["wmo_id"] or "TIAN-SHAN" in name.upper():
            try:
                matches.append({
                    "station_id": line[0:11].strip(),
                    "name": name,
                    "latitude": float(line[12:20]),
                    "longitude": float(line[21:30]),
                    "elevation_m": float(line[31:37]),
                    "wmo_id": wmo,
                })
            except ValueError:
                continue
    if not matches:
        return {
            "status": "NOT_FOUND_IN_GHCN_DAILY",
            "station_list_sha256": station_sha,
            "station_list_url": NOAA_STATIONS_URL,
            "reason": "WMO 36982 / TIAN-SHAN station was not found in the current GHCN-Daily station list.",
        }
    matches.sort(key=lambda item: (
        (item["latitude"] - STATION["lat"]) ** 2 + (item["longitude"] - STATION["lon"]) ** 2
    ))
    station = matches[0]
    daily_url = NOAA_DAILY_URL.format(station_id=station["station_id"])
    try:
        daily_bytes = http_get(daily_url)
    except RuntimeError as exc:
        return {
            "status": "STATION_METADATA_FOUND_BUT_DAILY_FILE_UNAVAILABLE",
            "station": station,
            "station_list_sha256": station_sha,
            "daily_url": daily_url,
            "reason": str(exc),
        }
    output_dir.mkdir(parents=True, exist_ok=True)
    daily_path = output_dir / f"{station['station_id']}.dly"
    daily_path.write_bytes(daily_bytes)
    daily = parse_ghcn_dly(daily_bytes.decode("ascii", errors="replace"))
    return {
        "status": "DOWNLOADED",
        "station": station,
        "station_list_sha256": station_sha,
        "daily_url": daily_url,
        "daily_file": daily_path.name,
        "daily_sha256": sha256_bytes(daily_bytes),
        "daily_values": daily,
        "data_period": [
            min((key[0] for key in daily), default=None),
            max((key[0] for key in daily), default=None),
        ],
    }


def parse_ghcn_dly(text: str) -> dict[tuple[int, int, int], dict[str, float]]:
    """Parse NOAA GHCN-Daily .dly fixed-width records.

    Layout: station(11), year(4), month(2), element(4), then 31 groups
    of value(5), measurement flag(1), quality flag(1), source flag(1).
    """
    values: dict[tuple[int, int, int], dict[str, float]] = defaultdict(dict)
    for line in text.splitlines():
        if len(line) < 21:
            continue
        try:
            year = int(line[11:15])
            month = int(line[15:17])
        except ValueError:
            continue
        element = line[17:21]
        if element not in {"TMAX", "TMIN", "TAVG", "PRCP"}:
            continue
        for day in range(1, 32):
            offset = 21 + (day - 1) * 8
            field = line[offset:offset + 8]
            if len(field) < 8:
                continue
            try:
                raw_value = int(field[0:5])
            except ValueError:
                continue
            if raw_value == -9999 or field[6:7].strip():
                continue
            values[(year, month, day)][element] = raw_value / 10.0
    return dict(values)


def monthly_climate_from_daily(
    daily: dict[tuple[int, int, int], dict[str, float]]
) -> dict[str, dict[str, float | None]]:
    by_month: dict[tuple[int, int], list[dict[str, float]]] = defaultdict(list)
    for (year, month, _day), values in daily.items():
        by_month[(year, month)].append(values)
    result: dict[str, dict[str, float | None]] = {}
    for (year, month), records in by_month.items():
        days_in_month = 31 if month in {1, 3, 5, 7, 8, 10, 12} else 30
        if month == 2:
            days_in_month = 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28
        minimum_days = 0.8 * days_in_month
        temps = [
            record["TAVG"] if "TAVG" in record
            else (record["TMAX"] + record["TMIN"]) / 2
            for record in records
            if "TAVG" in record or ("TMAX" in record and "TMIN" in record)
        ]
        precip = [record["PRCP"] for record in records if "PRCP" in record]
        result[f"{year:04d}-{month:02d}"] = {
            "temperature_mean_c": statistics.mean(temps) if len(temps) >= minimum_days else None,
            "precipitation_sum_mm": sum(precip) if len(precip) >= minimum_days else None,
            "temperature_days": len(temps),
            "precipitation_days": len(precip),
        }
    return result


def monthly_daily_values(
    daily: dict[str, dict[str, float | None]], variable: str
) -> dict[tuple[int, int], list[float]]:
    """Index daily values by (year, month) once; avoid repeated full-series scans."""
    grouped: dict[tuple[int, int], list[float]] = defaultdict(list)
    for date, row in daily.items():
        value = row.get(variable)
        if value is None:
            continue
        grouped[(int(date[:4]), int(date[5:7]))].append(float(value))
    return dict(grouped)


def season_value(
    monthly_values: dict[tuple[int, int], list[float]],
    months: list[tuple[int, int]],
    aggregate: str,
    minimum_coverage: float = 0.8,
) -> float | None:
    selected: list[float] = []
    expected_days = 0
    for year, month in months:
        days_in_month = 31 if month in {1, 3, 5, 7, 8, 10, 12} else 30
        if month == 2:
            days_in_month = 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28
        expected_days += days_in_month
        selected.extend(monthly_values.get((year, month), []))
    if not selected or len(selected) < minimum_coverage * expected_days:
        return None
    return statistics.mean(selected) if aggregate == "mean" else sum(selected)


def seasonal_targets(
    daily: dict[str, dict[str, float | None]], first_year: int, last_year: int
) -> dict[int, dict[str, float | None]]:
    result: dict[int, dict[str, float | None]] = {}
    temperature_by_month = monthly_daily_values(daily, "temperature_2m_mean")
    precipitation_by_month = monthly_daily_values(daily, "precipitation_sum")
    for year in range(first_year, last_year + 1):
        month_groups = {
            "jja": [(year, m) for m in (6, 7, 8)],
            "may_sep": [(year, m) for m in (5, 6, 7, 8, 9)],
            "prev_jul_current_jun": (
                [(year - 1, m) for m in (7, 8, 9, 10, 11, 12)]
                + [(year, m) for m in (1, 2, 3, 4, 5, 6)]
            ),
            "apr_sep": [(year, m) for m in (4, 5, 6, 7, 8, 9)],
            "annual": [(year, m) for m in range(1, 13)],
        }
        row: dict[str, float | None] = {}
        row["temperature_annual_mean_c"] = season_value(
            temperature_by_month, month_groups["annual"], "mean"
        )
        row["precipitation_annual_mm"] = season_value(
            precipitation_by_month, month_groups["annual"], "sum"
        )
        for label in ("jja", "may_sep"):
            row[f"temperature_{label}_c"] = season_value(
                temperature_by_month, month_groups[label], "mean"
            )
        for label in ("jja", "may_sep", "prev_jul_current_jun", "apr_sep"):
            row[f"precipitation_{label}_mm"] = season_value(
                precipitation_by_month, month_groups[label], "sum"
            )
        result[year] = row
    return result


def station_seasonal_targets(
    monthly: dict[str, dict[str, float | None]], first_year: int, last_year: int
) -> dict[int, dict[str, float | None]]:
    result: dict[int, dict[str, float | None]] = {}
    for year in range(first_year, last_year + 1):
        row: dict[str, float | None] = {}
        for label, months in {
            "jja": [(year, m) for m in (6, 7, 8)],
            "may_sep": [(year, m) for m in (5, 6, 7, 8, 9)],
            "prev_jul_current_jun": (
                [(year - 1, m) for m in (7, 8, 9, 10, 11, 12)]
                + [(year, m) for m in (1, 2, 3, 4, 5, 6)]
            ),
        }.items():
            temp_values = [
                monthly.get(f"{y:04d}-{m:02d}", {}).get("temperature_mean_c")
                for y, m in months
            ]
            precip_values = [
                monthly.get(f"{y:04d}-{m:02d}", {}).get("precipitation_sum_mm")
                for y, m in months
            ]
            if all(value is not None for value in temp_values):
                row[f"temperature_{label}_c"] = statistics.mean(temp_values)
            else:
                row[f"temperature_{label}_c"] = None
            if all(value is not None for value in precip_values):
                row[f"precipitation_{label}_mm"] = sum(precip_values)
            else:
                row[f"precipitation_{label}_mm"] = None
        result[year] = row
    return result


def linear_fit(x: list[float], y: list[float]) -> dict[str, float]:
    if len(x) != len(y) or len(x) < 3:
        raise ValueError("At least three paired observations are required.")
    mx, my = statistics.mean(x), statistics.mean(y)
    sxx = sum((value - mx) ** 2 for value in x)
    if sxx <= 0:
        raise ValueError("Proxy predictor has zero variance.")
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    intercept = my - slope * mx
    residuals = [b - (intercept + slope * a) for a, b in zip(x, y)]
    sse = sum(value ** 2 for value in residuals)
    sst = sum((value - my) ** 2 for value in y)
    r2 = 1 - sse / sst if sst > 0 else None
    se = math.sqrt((sse / (len(x) - 2)) / sxx) if len(x) > 2 else None
    return {
        "intercept": intercept,
        "slope": slope,
        "r2_train": r2,
        "slope_se": se,
        "slope_ci95_low": slope - 2.08 * se if se is not None else None,
        "slope_ci95_high": slope + 2.08 * se if se is not None else None,
    }


def score_predictions(observed: list[float], predicted: list[float], train_mean: float,
                      previous: list[float] | None = None) -> dict[str, float | int | None]:
    n = len(observed)
    if n < 3 or len(predicted) != n:
        raise ValueError("At least three validation pairs are required.")
    errors = [p - o for p, o in zip(predicted, observed)]
    rmse = math.sqrt(statistics.mean(error ** 2 for error in errors))
    mae = statistics.mean(abs(error) for error in errors)
    bias = statistics.mean(errors)
    mean_test = statistics.mean(observed)
    sse = sum(error ** 2 for error in errors)
    sst_test = sum((value - mean_test) ** 2 for value in observed)
    sst_train_mean = sum((value - train_mean) ** 2 for value in observed)
    baseline_errors = [train_mean - value for value in observed]
    baseline_rmse = math.sqrt(statistics.mean(error ** 2 for error in baseline_errors))
    result: dict[str, float | int | None] = {
        "n_validation": n,
        "correlation_r": pearson(predicted, observed),
        "rmse": rmse,
        "mae": mae,
        "bias_prediction_minus_observed": bias,
        "ce": 1 - sse / sst_test if sst_test > 0 else None,
        "re": 1 - sse / sst_train_mean if sst_train_mean > 0 else None,
        "rmse_climatology": baseline_rmse,
        "skill_vs_climatology": 1 - rmse / baseline_rmse if baseline_rmse > 0 else None,
    }
    if previous is not None and len(previous) == n:
        persistence_rmse = math.sqrt(
            statistics.mean((p - o) ** 2 for p, o in zip(previous, observed))
        )
        result["rmse_persistence"] = persistence_rmse
        result["skill_vs_persistence"] = (
            1 - rmse / persistence_rmse if persistence_rmse > 0 else None
        )
    return result


def blocked_cv_rmse(
    chronology: dict[int, float],
    target: dict[int, float],
    folds: list[tuple[int, int, int]],
) -> tuple[float | None, float | None]:
    errors: list[float] = []
    baseline_errors: list[float] = []
    for train_end, validation_start, validation_end in folds:
        train_years = [
            year for year in range(START_YEAR, train_end + 1)
            if year in chronology and year in target
        ]
        validation_years = [
            year for year in range(validation_start, validation_end + 1)
            if year in chronology and year in target
        ]
        if len(train_years) < 10 or len(validation_years) < 3:
            continue
        fit = linear_fit(
            [chronology[year] for year in train_years],
            [target[year] for year in train_years],
        )
        mean_train = statistics.mean(target[year] for year in train_years)
        for year in validation_years:
            prediction = fit["intercept"] + fit["slope"] * chronology[year]
            errors.append(prediction - target[year])
            baseline_errors.append(mean_train - target[year])
    if not errors:
        return None, None
    rmse = math.sqrt(statistics.mean(error ** 2 for error in errors))
    baseline = math.sqrt(statistics.mean(error ** 2 for error in baseline_errors))
    skill = 1 - rmse / baseline if baseline > 0 else None
    return rmse, skill


def fit_and_validate(
    site_id: str,
    proxy: dict[int, float],
    targets: dict[int, dict[str, float | None]],
    target_candidates: list[str],
    source_label: str,
    validation_end: int,
) -> dict[str, Any]:
    train_years = [
        year for year in range(START_YEAR, CALIBRATION_END + 1)
        if year in proxy
    ]
    folds = [
        (1968, 1969, 1972),
        (1972, 1973, 1976),
        (1976, 1977, 1980),
    ]
    candidate_results = []
    for candidate in target_candidates:
        target = {
            year: row.get(candidate)
            for year, row in targets.items()
            if row.get(candidate) is not None
        }
        paired_train = [year for year in train_years if year in target]
        if len(paired_train) < MIN_TRAIN:
            candidate_results.append({
                "target": candidate, "status": "INSUFFICIENT_TRAINING_OVERLAP",
                "n_train": len(paired_train),
            })
            continue
        cv_rmse, cv_skill = blocked_cv_rmse(proxy, target, folds)
        candidate_results.append({
            "target": candidate,
            "status": "ASSESSED",
            "n_train": len(paired_train),
            "blocked_cv_rmse": cv_rmse,
            "blocked_cv_skill_vs_climatology": cv_skill,
        })
    eligible = [item for item in candidate_results if item.get("blocked_cv_rmse") is not None]
    if not eligible:
        return {
            "site_id": site_id, "target_source": source_label,
            "status": "INSUFFICIENT_OVERLAP", "candidate_results": candidate_results,
        }
    # Select only from calibration-period blocked CV; validation years are not
    # used for season choice, normalization, or coefficient estimation.
    selected = max(
        eligible,
        key=lambda item: (
            item.get("blocked_cv_skill_vs_climatology")
            if item.get("blocked_cv_skill_vs_climatology") is not None
            else float("-inf")
        ),
    )
    target = {
        year: row.get(selected["target"])
        for year, row in targets.items()
        if row.get(selected["target"]) is not None
    }
    paired_train = [year for year in train_years if year in target]
    validation_years = [
        year for year in range(CALIBRATION_END + 1, validation_end + 1)
        if year in proxy and year in target
    ]
    if len(validation_years) < MIN_TEST:
        return {
            "site_id": site_id, "target_source": source_label,
            "status": "INSUFFICIENT_VALIDATION_OVERLAP",
            "selected_target": selected["target"],
            "n_train": len(paired_train), "n_validation": len(validation_years),
            "candidate_results": candidate_results,
        }
    fit = linear_fit(
        [proxy[year] for year in paired_train],
        [target[year] for year in paired_train],
    )
    train_mean = statistics.mean(target[year] for year in paired_train)
    predictions = [
        fit["intercept"] + fit["slope"] * proxy[year]
        for year in validation_years
    ]
    previous = [
        target[year - 1] if year - 1 in target else train_mean
        for year in validation_years
    ]
    metrics = score_predictions(
        [target[year] for year in validation_years], predictions, train_mean, previous
    )
    cv_skill = selected.get("blocked_cv_skill_vs_climatology")
    holdout_skill = metrics.get("skill_vs_climatology")
    ce = metrics.get("ce")
    slope_low = fit.get("slope_ci95_low")
    slope_high = fit.get("slope_ci95_high")
    slope_ci_excludes_zero = (
        slope_low is not None and slope_high is not None
        and (slope_low > 0 or slope_high < 0)
    )
    robust_skill = (
        cv_skill is not None and cv_skill >= 0.05
        and holdout_skill is not None and holdout_skill >= 0.05
        and ce is not None and ce > 0
        and metrics.get("re") is not None and metrics["re"] > 0
        and slope_ci_excludes_zero
        and len(validation_years) >= 15
    )
    weak_skill = (
        holdout_skill is not None and holdout_skill > 0
        and ce is not None and ce > 0
    )
    status = (
        "PROVISIONAL_HOLDOUT_SKILL" if robust_skill
        else "WEAK_HOLDOUT_SIGNAL_NOT_ROBUST" if weak_skill
        else "NO_HOLDOUT_SKILL"
    )
    return {
        "site_id": site_id,
        "target_source": source_label,
        "status": status,
        "selected_target": selected["target"],
        "calibration_period": [min(paired_train), max(paired_train)],
        "validation_period": [min(validation_years), max(validation_years)],
        "n_train": len(paired_train),
        "n_validation": len(validation_years),
        "coefficients": fit,
        "validation_metrics": metrics,
        "blocked_cv": {
            "rmse": selected.get("blocked_cv_rmse"),
            "skill_vs_climatology": cv_skill,
        },
        "candidate_results": candidate_results,
        "interpretation": (
            "Exploratory regional/high-frequency calibration only; not a validated "
            "millennial transfer function."
        ),
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="results/phase3_instrumental_calibration")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output_dir = Path(args.output_dir).resolve()
    raw_dir = output_dir / "raw"
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    site_chronologies = {}
    for site in SITES:
        print(f"Building proxy chronology: {site['id']}", flush=True)
        site_chronologies[site["id"]] = build_chronology(site, root)
    station_manifest = fetch_tien_shan_station(raw_dir)
    station_location = {
        "id": STATION["id"], "name": STATION["name"], "lat": STATION["lat"],
        "lon": STATION["lon"], "elevation_m": STATION["elevation_m"],
    }
    if station_manifest.get("status") == "DOWNLOADED":
        station_metadata = station_manifest["station"]
        station_location.update({
            "lat": station_metadata["latitude"],
            "lon": station_metadata["longitude"],
            "elevation_m": station_metadata["elevation_m"],
        })
    # Proxy-site elevation metadata conflicts across raw RWL and PAGES2k sources.
    # Use regional grid-cell anomalies, not an unverified altitude correction.
    locations = [
        {**site, "id": site["id"], "elevation_m": None} for site in SITES
    ] + [station_location]
    climate, manifest = fetch_reanalysis(locations, raw_dir)

    # Convert daily model data into pre-defined seasonal targets.
    seasonal: dict[str, dict[str, dict[int, dict[str, float | None]]]] = {
        "era5": {}, "era5_land": {}
    }
    for model in ("era5", "era5_land"):
        for location in locations:
            print(f"Aggregating seasonal targets: {model}/{location['id']}", flush=True)
            seasonal[model][location["id"]] = seasonal_targets(
                climate[model][location["id"]], START_YEAR, VALIDATION_END
            )

    station_targets: dict[int, dict[str, float | None]] = {}
    if station_manifest.get("status") == "DOWNLOADED":
        monthly = monthly_climate_from_daily(station_manifest["daily_values"])
        station_targets = station_seasonal_targets(
            monthly, START_YEAR, STATION_VALIDATION_END
        )
        # Do not place raw daily station values in JSON output.
        station_manifest.pop("daily_values", None)
    manifest["station_observations"] = station_manifest

    results: dict[str, Any] = {
        "schema_version": "1.0.0",
        "experiment": "phase3_high_elevation_schrenk_spruce_instrumental_calibration",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "calibration_period": [START_YEAR, CALIBRATION_END],
        "primary_validation_period": [CALIBRATION_END + 1, VALIDATION_END],
        "station_validation_period": [CALIBRATION_END + 1, STATION_VALIDATION_END],
        "method": {
            "proxy": "NOAA ITRDB raw ring-width measurements from KYRG012-KYRG015",
            "proxy_standardization": (
                "Individual log-linear detrending of each raw core is fitted only on "
                "1959-1980 calibration years, then applied to validation years; annual "
                "median chronology and final scaling use calibration years only. "
                "Validation proxy observations never influence detrending or scaling. "
                "This is a transparent exploratory high-frequency index, "
                "not the published RCS chronology."
            ),
            "climate_targets": {
                "ERA5": "Daily 2-m mean temperature and precipitation; season aggregates.",
                "ERA5-Land": "Daily 2-m mean temperature; season aggregates.",
                "station": "NOAA GHCN-Daily Tien-Shan station WMO 36982 when present; "
                           "station observations truncated at 1995 because literature places relocation in 1996/1997."
            },
            "model": "Single-predictor ordinary least squares: climate = intercept + slope * RWI_z.",
            "season_selection": "Selected using expanding-window blocked CV inside calibration period only.",
            "validation": "Chronological holdout; validation climate is never used in fitting or season selection.",
            "metrics": ["r", "RMSE", "MAE", "bias", "RE", "CE",
                        "skill_vs_climatology", "skill_vs_persistence"],
            "limitations": [
                "Four raw-RWL Picea sites are a sensitivity subset; the separate PAGES2k v2.0.0 series are calibrated independently.",
                "PAGES2k and raw-RWL elevation metadata conflict; proxy-site elevation downscaling is disabled pending source reconciliation.",
                "ERA5 and ERA5-Land are reanalyses, not direct station observations.",
                "Station is spatially separated from proxy sites; station-based results are regional checks.",
                "No modern cave monitoring/calcite series exists in the inspected repository for δ18O/δ13C calibration.",
                "No calibration result alone validates a millennial reconstruction."
            ]
        },
        "source_manifest": manifest,
        "proxy_quality": {},
        "models": [],
        "station_reanalysis_check": {},
    }

    for site in SITES:
        chrono = site_chronologies[site["id"]]
        results["proxy_quality"][site["id"]] = {
            key: value for key, value in chrono.items()
            if key != "chronology" and key != "depth" and key != "eps"
        }
        proxy = chrono["chronology"]
        # Primary ERA5-Land temperature calibration, ERA5 precipitation calibration.
        results["models"].append(fit_and_validate(
            site["id"], proxy, seasonal["era5_land"][site["id"]],
            ["temperature_jja_c", "temperature_may_sep_c"],
            "ERA5-Land 0.1-degree reanalysis temperature", VALIDATION_END
        ))
        results["models"].append(fit_and_validate(
            site["id"], proxy, seasonal["era5"][site["id"]],
            ["temperature_jja_c", "temperature_may_sep_c"],
            "ERA5 0.25-degree reanalysis temperature", VALIDATION_END
        ))
        results["models"].append(fit_and_validate(
            site["id"], proxy, seasonal["era5"][site["id"]],
            ["precipitation_prev_jul_current_jun_mm",
             "precipitation_may_sep_mm", "precipitation_jja_mm",
             "precipitation_apr_sep_mm"],
            "ERA5 0.25-degree reanalysis precipitation", VALIDATION_END
        ))
        if station_targets:
            results["models"].append(fit_and_validate(
                site["id"], proxy, station_targets,
                ["temperature_jja_c", "temperature_may_sep_c"],
                "NOAA GHCN-Daily Tien-Shan station (regional reference; not site-local)",
                STATION_VALIDATION_END
            ))

    # Compare ERA5/ERA5-Land with observed station seasonal temperature.
    if station_targets:
        station_id = STATION["id"]
        for model in ("era5", "era5_land"):
            model_targets = seasonal[model][station_id]
            for variable in ("temperature_jja_c", "temperature_may_sep_c"):
                years = [
                    year for year in range(CALIBRATION_END + 1, STATION_VALIDATION_END + 1)
                    if station_targets.get(year, {}).get(variable) is not None
                    and model_targets.get(year, {}).get(variable) is not None
                ]
                if len(years) < MIN_TEST:
                    continue
                observed = [station_targets[year][variable] for year in years]
                predicted = [model_targets[year][variable] for year in years]
                errors = [p - o for p, o in zip(predicted, observed)]
                results["station_reanalysis_check"][f"{model}_{variable}"] = {
                    "period": [min(years), max(years)],
                    "n_years": len(years),
                    "correlation_r": pearson(predicted, observed),
                    "bias_reanalysis_minus_station": statistics.mean(errors),
                    "rmse": math.sqrt(statistics.mean(error ** 2 for error in errors)),
                    "note": "Station-grid agreement check; not proxy calibration.",
                }

    # Export annual proxy and seasonal climate tables for reproducibility.
    proxy_rows = []
    for site in SITES:
        chrono = site_chronologies[site["id"]]
        for year, value in sorted(chrono["chronology"].items()):
            proxy_rows.append({
                "site_id": site["id"], "year_CE": year,
                "rwi_z_train_scaled": value,
                "sample_depth": chrono["depth"].get(year),
                "eps": chrono["eps"].get(year),
            })
    write_csv(output_dir / "proxy_chronologies.csv", proxy_rows)

    climate_rows = []
    for site in SITES:
        for year in range(START_YEAR, VALIDATION_END + 1):
            row: dict[str, Any] = {"site_id": site["id"], "year_CE": year}
            for model in ("era5", "era5_land"):
                row.update({
                    f"{model}_{key}": value
                    for key, value in seasonal[model][site["id"]].get(year, {}).items()
                })
            row.update({
                f"station_{key}": value
                for key, value in station_targets.get(year, {}).items()
            })
            climate_rows.append(row)
    write_csv(output_dir / "seasonal_climate_targets.csv", climate_rows)

    report_path = output_dir / "calibration_results.json"
    report_path.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    summary_rows = []
    for model in results["models"]:
        metrics = model.get("validation_metrics", {})
        coefficients = model.get("coefficients", {})
        summary_rows.append({
            "site_id": model.get("site_id"),
            "target_source": model.get("target_source"),
            "status": model.get("status"),
            "selected_target": model.get("selected_target"),
            "n_train": model.get("n_train"),
            "n_validation": model.get("n_validation"),
            "intercept": coefficients.get("intercept"),
            "slope": coefficients.get("slope"),
            "slope_ci95_low": coefficients.get("slope_ci95_low"),
            "slope_ci95_high": coefficients.get("slope_ci95_high"),
            "validation_r": metrics.get("correlation_r"),
            "validation_rmse": metrics.get("rmse"),
            "validation_mae": metrics.get("mae"),
            "validation_ce": metrics.get("ce"),
            "validation_re": metrics.get("re"),
            "skill_vs_climatology": metrics.get("skill_vs_climatology"),
            "skill_vs_persistence": metrics.get("skill_vs_persistence"),
            "blocked_cv_skill": model.get("blocked_cv", {}).get("skill_vs_climatology"),
        })
    write_csv(output_dir / "calibration_summary.csv", summary_rows)
    print("PHASE3_CALIBRATION_SUMMARY_BEGIN")
    print(json.dumps({
        "proxy_quality": results["proxy_quality"],
        "models": summary_rows,
        "station_reanalysis_check": results["station_reanalysis_check"],
        "station_status": station_manifest.get("status"),
        "report": str(report_path),
    }, indent=2, allow_nan=False))
    print("PHASE3_CALIBRATION_SUMMARY_END")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
