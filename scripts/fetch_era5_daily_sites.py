#!/usr/bin/env python3
"""Fetch provenance-tracked daily ERA5 inputs and calculate local FAO-56 ET0.

The source is gridded MODELLED reanalysis, never station observations. The
script preserves requested and returned grid-cell coordinates, DEM elevation,
units, source model, retrieval dates and a SHA-256 manifest. Legacy files are
never overwritten.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from uzpac.science.fao56 import calculate_fao56_eto


API = "https://archive-api.open-meteo.com/v1/archive"
START = date(1950, 1, 1)
END = date(2025, 12, 31)
CHUNK_YEARS = 25
SITES = (
    {
        "site_id": "AXSIKENT",
        "name": "Axsikent",
        "latitude": 40.88,
        "longitude": 71.45,
        "published_elevation_m": None,
        "coordinate_source": "data/master_220_sites.json",
    },
    {
        "site_id": "QANQA",
        "name": "Qanqa",
        "latitude": 40.87,
        "longitude": 69.00,
        "published_elevation_m": None,
        "coordinate_source": "data/master_220_sites.json",
    },
    {
        "site_id": "KESANG_CAVE",
        "name": "Kesang Cave",
        "latitude": 42.8667,
        "longitude": 81.75,
        "published_elevation_m": 2000.0,
        "coordinate_source": "data/dataset_registry.json (NOAA study 21350)",
    },
    {
        "site_id": "TONNELNAYA_CAVE",
        "name": "Tonnel'naya Cave",
        "latitude": 38.4,
        "longitude": 67.23,
        "published_elevation_m": 3226.0,
        "coordinate_source": "data/dataset_registry.json (NOAA study 21350)",
    },
)
DAILY_VARS = (
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "shortwave_radiation_sum",
    "relative_humidity_2m_mean",
    "wind_speed_10m_mean",
)


def _chunks(start: date, end: date):
    year = start.year
    while year <= end.year:
        left = date(year, 1, 1) if year > start.year else start
        right = date(min(year + CHUNK_YEARS - 1, end.year), 12, 31)
        if right > end:
            right = end
        yield left, right
        year += CHUNK_YEARS


def _fetch_json(url: str, retries: int = 4) -> dict:
    request = Request(url, headers={"User-Agent": "UzPaC-scientific-data/1.0"})
    for attempt in range(retries):
        try:
            with urlopen(request, timeout=120) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if attempt + 1 == retries:
                raise RuntimeError(f"Open-Meteo request failed: {exc}") from exc
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After")
                try:
                    wait_seconds = max(15, int(retry_after)) if retry_after else 15 * (2 ** attempt)
                except ValueError:
                    wait_seconds = 15 * (2 ** attempt)
            else:
                wait_seconds = 2 ** attempt
            print(f"Open-Meteo HTTP {exc.code}; retrying in {wait_seconds}s", flush=True)
            time.sleep(wait_seconds)
        except (URLError, TimeoutError) as exc:
            if attempt + 1 == retries:
                raise RuntimeError(f"Open-Meteo request failed: {exc}") from exc
            wait_seconds = 2 ** attempt
            print(f"Open-Meteo connection issue; retrying in {wait_seconds}s: {exc}", flush=True)
            time.sleep(wait_seconds)
    raise RuntimeError("Unreachable retry state")


def _number(value):
    if value is None:
        return None
    result = float(value)
    return result if result == result and abs(result) != float("inf") else None


def fetch_site(site: dict, start: date, end: date) -> tuple[list[dict], float, float, float]:
    rows: list[dict] = []
    api_elevation_m = None
    grid_latitude = None
    grid_longitude = None

    for left, right in _chunks(start, end):
        print(f"Fetching {site['site_id']} {left.isoformat()}..{right.isoformat()}", flush=True)
        params = {
            "latitude": site["latitude"],
            "longitude": site["longitude"],
            "start_date": left.isoformat(),
            "end_date": right.isoformat(),
            "daily": ",".join(DAILY_VARS),
            "models": "era5",
            "timezone": "UTC",
            "wind_speed_unit": "ms",
        }
        url = API + "?" + urlencode(params)
        payload = _fetch_json(url)
        if payload.get("error"):
            raise RuntimeError(f"{site['site_id']} API error: {payload.get('reason')}")

        response_latitude = _number(payload.get("latitude"))
        response_longitude = _number(payload.get("longitude"))
        if response_latitude is None or response_longitude is None:
            raise RuntimeError(f"ERA5 response omitted grid-cell coordinates for {site['site_id']}")
        if grid_latitude is None:
            grid_latitude = response_latitude
            grid_longitude = response_longitude
        elif (abs(grid_latitude - response_latitude) > 1e-6
              or abs(grid_longitude - response_longitude) > 1e-6):
            raise RuntimeError(f"ERA5 grid-cell coordinates changed between chunks for {site['site_id']}")

        elevation = _number(payload.get("elevation"))
        if elevation is None:
            raise RuntimeError(f"ERA5 response omitted DEM elevation for {site['site_id']}")
        if api_elevation_m is None:
            api_elevation_m = elevation
        elif abs(api_elevation_m - elevation) > 1.0:
            raise RuntimeError(f"ERA5 DEM elevation changed between chunks for {site['site_id']}")

        daily = payload.get("daily") or {}
        dates = daily.get("time") or []
        if not dates:
            raise RuntimeError(f"ERA5 response contains no daily dates for {site['site_id']} {left}:{right}")
        for variable in DAILY_VARS:
            if len(daily.get(variable) or []) != len(dates):
                raise RuntimeError(f"Daily variable length mismatch: {variable} for {site['site_id']}")

        for index, day_text in enumerate(dates):
            tmax = _number(daily["temperature_2m_max"][index])
            tmin = _number(daily["temperature_2m_min"][index])
            precipitation = _number(daily["precipitation_sum"][index])
            radiation = _number(daily["shortwave_radiation_sum"][index])
            humidity = _number(daily["relative_humidity_2m_mean"][index])
            wind = _number(daily["wind_speed_10m_mean"][index])

            local_eto = None
            if all(value is not None for value in (tmax, tmin, radiation, humidity, wind)):
                local_eto = calculate_fao56_eto(
                    day=date.fromisoformat(day_text),
                    latitude_deg=site["latitude"],
                    elevation_m=api_elevation_m,
                    tmin_c=tmin,
                    tmax_c=tmax,
                    relative_humidity_mean_pct=humidity,
                    wind_speed_m_s=wind,
                    wind_measurement_height_m=10.0,
                    solar_radiation_mj_m2_day=radiation,
                ).eto_mm_day

            rows.append({
                "date": day_text,
                "site_id": site["site_id"],
                "requested_latitude": site["latitude"],
                "requested_longitude": site["longitude"],
                "era5_grid_latitude": grid_latitude,
                "era5_grid_longitude": grid_longitude,
                "site_elevation_m_api_dem": api_elevation_m,
                "model": "ERA5",
                "tmin_c": tmin,
                "tmax_c": tmax,
                "relative_humidity_2m_mean_pct": humidity,
                "wind_speed_10m_mean_ms": wind,
                "precipitation_mm_day": precipitation,
                "shortwave_radiation_mj_m2_day": radiation,
                "local_fao56_eto_mm_day": local_eto,
            })
        print(f"Fetched {site['site_id']} {left.isoformat()}..{right.isoformat()}: {len(dates)} daily rows", flush=True)
        time.sleep(2.0)

    if api_elevation_m is None or grid_latitude is None or grid_longitude is None:
        raise RuntimeError(f"Missing ERA5 elevation or grid coordinates for {site['site_id']}")
    return rows, api_elevation_m, grid_latitude, grid_longitude


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start", type=date.fromisoformat, default=START)
    parser.add_argument("--end", type=date.fromisoformat, default=END)
    args = parser.parse_args()
    if args.start > args.end:
        parser.error("--start must not be after --end")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    all_rows = []
    site_meta = []
    for site in SITES:
        rows, api_elevation_m, grid_latitude, grid_longitude = fetch_site(
            site, args.start, args.end
        )
        all_rows.extend(rows)
        site_meta.append({
            **site,
            "api_dem_elevation_m": api_elevation_m,
            "era5_grid_latitude": grid_latitude,
            "era5_grid_longitude": grid_longitude,
            "published_to_api_dem_elevation_difference_m": (
                api_elevation_m - site["published_elevation_m"]
                if site["published_elevation_m"] is not None else None
            ),
        })

    if not all_rows:
        raise RuntimeError("ERA5 acquisition returned no daily observations.")
    output = args.output_dir / "uzpac_era5_daily_sites_1950_2025.csv"
    fields = list(all_rows[0])
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_rows)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    manifest = {
        "dataset_id": "UZPAC-ERA5-DAILY-SITES",
        "provenance_class": "MODELLED",
        "provider": "Open-Meteo Historical Weather API",
        "api": API,
        "api_documentation": "https://open-meteo.com/en/docs/historical-weather-api",
        "source_model": "ERA5",
        "source_resolution": "0.25 degree (~25 km)",
        "api_request_parameters": {
            "models": "era5",
            "daily": list(DAILY_VARS),
            "timezone": "UTC",
            "wind_speed_unit": "ms",
            "chunk_years": CHUNK_YEARS,
        },
        "time_coverage": {"start": args.start.isoformat(), "end": args.end.isoformat()},
        "temporal_resolution": "daily",
        "timezone": "UTC",
        "sites": site_meta,
        "daily_variables": list(DAILY_VARS),
        "units": {
            "temperature": "degree_C",
            "relative_humidity": "percent",
            "wind": "m s-1",
            "precipitation": "mm day-1",
            "shortwave_radiation": "MJ m-2 day-1",
            "eto": "mm day-1",
        },
        "method": "Local daily FAO-56 Penman-Monteith ET0 computed from daily Tmin/Tmax, mean relative humidity (FAO-56 Eq. 19), mean 10 m wind converted to 2 m, daily shortwave radiation, site latitude and API DEM elevation. Provider ET0 is not requested: Open-Meteo documents ET0 for ERA5-Seamless/ERA5-Land rather than pure ERA5; mixing products would break the single-model target.",
        "limitations": [
            "ERA5 is gridded model reanalysis, not a station observation.",
            "A grid cell is not a cave microclimate or archaeological trench weather station.",
            "This dataset does not provide measured precipitation isotope, drip-water isotope or modern carbonate data for speleothem calibration.",
            "The local FAO-56 calculation requires independent comparison with quality-controlled station observations and a separate reference implementation.",
            "API DEM elevation and published cave elevation are both recorded where available; discrepancies require review before final site use.",
        ],
        "retrieved_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "row_count": len(all_rows),
        "csv_file": output.name,
        "csv_sha256": digest,
        "attribution": "Weather data by Open-Meteo.com, CC BY 4.0; ERA5 produced by ECMWF/Copernicus.",
    }
    manifest_path = args.output_dir / "uzpac_era5_daily_sites_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "rows": len(all_rows),
        "sites": len(site_meta),
        "csv": str(output),
        "sha256": digest,
        "manifest": str(manifest_path),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
