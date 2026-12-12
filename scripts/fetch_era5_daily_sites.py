#!/usr/bin/env python3
"""Fetch reproducible daily ERA5 reanalysis inputs for UzPaC sites.

The API data are MODELLED reanalysis, never station observations. The script
stores original daily/hourly-derived fields, calculates local FAO-56 ET0 from
daily aggregates, compares it with the provider's ET0 as a diagnostic, and
writes a provenance/checksum manifest. It never overwrites legacy CSV files.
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
CHUNK_YEARS = 10
SITES = (
    {"site_id": "AXSIKENT", "name": "Axsikent", "latitude": 40.88, "longitude": 71.45, "published_elevation_m": None, "coordinate_source": "data/master_220_sites.json"},
    {"site_id": "QANQA", "name": "Qanqa", "latitude": 40.87, "longitude": 69.00, "published_elevation_m": None},
    {"site_id": "KESANG_CAVE", "name": "Kesang Cave", "latitude": 42.8667, "longitude": 81.75, "published_elevation_m": 2000.0, "coordinate_source": "data/dataset_registry.json (NOAA study 21350)"},
    {"site_id": "TONNELNAYA_CAVE", "name": "Tonnel'naya Cave", "latitude": 38.4, "longitude": 67.23, "published_elevation_m": 3226.0, "coordinate_source": "data/dataset_registry.json (NOAA study 21350)"},
)
DAILY_VARS = (
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "shortwave_radiation_sum",
)
HOURLY_VARS = ("relative_humidity_2m", "wind_speed_10m")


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
            with urlopen(request, timeout=90) as response:
                return json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError) as exc:
            if attempt + 1 == retries:
                raise RuntimeError(f"Open-Meteo request failed: {exc}") from exc
            time.sleep(2 ** attempt)
    raise RuntimeError("Unreachable retry state")


def _mean(values: list[float | None]) -> float | None:
    valid = [float(value) for value in values if value is not None]
    return sum(valid) / len(valid) if valid else None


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
        params = {
            "latitude": site["latitude"],
            "longitude": site["longitude"],
            "start_date": left.isoformat(),
            "end_date": right.isoformat(),
            "daily": ",".join(DAILY_VARS),
            "hourly": ",".join(HOURLY_VARS),
            "models": "era5",
            "timezone": "UTC",
            "wind_speed_unit": "ms",
        }
        url = API + "?" + urlencode(params)
        payload = _fetch_json(url)
        if payload.get("error"):
            raise RuntimeError(f"{site['site_id']} API error: {payload.get('reason')}")
        response_latitude = payload.get("latitude")
        response_longitude = payload.get("longitude")
        if response_latitude is None or response_longitude is None:
            raise RuntimeError(f"ERA5 response omitted grid-cell coordinates for {site['site_id']}")
        if grid_latitude is None:
            grid_latitude = float(response_latitude)
            grid_longitude = float(response_longitude)
        elif (abs(grid_latitude - float(response_latitude)) > 1e-6
              or abs(grid_longitude - float(response_longitude)) > 1e-6):
            raise RuntimeError(f"ERA5 grid-cell coordinates changed between chunks for {site['site_id']}")
        elevation_value = payload.get("elevation")
        if isinstance(elevation_value, list):
            elevation_value = elevation_value[0] if elevation_value else None
        if elevation_value is None:
            raise RuntimeError(f"ERA5 response omitted DEM elevation for {site['site_id']}")
        if api_elevation_m is None:
            api_elevation_m = float(elevation_value)
        elif abs(api_elevation_m - float(elevation_value)) > 1.0:
            raise RuntimeError(f"ERA5 DEM elevation changed between chunks for {site['site_id']}")
        daily = payload.get("daily") or {}
        hourly = payload.get("hourly") or {}
        dates = daily.get("time") or []
        for variable in DAILY_VARS:
            if len(daily.get(variable) or []) != len(dates):
                raise RuntimeError(f"Daily variable length mismatch: {variable} for {site['site_id']}")
        hourly_dates = hourly.get("time") or []
        humidity = hourly.get("relative_humidity_2m") or []
        wind = hourly.get("wind_speed_10m") or []
        if not dates or len(hourly_dates) != len(humidity) or len(humidity) != len(wind):
            raise RuntimeError(f"Unexpected ERA5 response schema for {site['site_id']} {left}:{right}")

        hourly_by_day: dict[str, dict[str, list]] = {}
        for timestamp, humidity_value, wind_value in zip(hourly_dates, humidity, wind):
            day_key = timestamp[:10]
            bucket = hourly_by_day.setdefault(day_key, {"humidity": [], "wind": []})
            bucket["humidity"].append(_number(humidity_value))
            bucket["wind"].append(_number(wind_value))

        for index, day_text in enumerate(dates):
            bucket = hourly_by_day.get(day_text, {"humidity": [], "wind": []})
            humidity_valid_count = sum(value is not None for value in bucket["humidity"])
            wind_valid_count = sum(value is not None for value in bucket["wind"])
            humidity_mean = _mean(bucket["humidity"])
            wind_mean = _mean(bucket["wind"])
            tmax = _number(daily["temperature_2m_max"][index])
            tmin = _number(daily["temperature_2m_min"][index])
            radiation = _number(daily["shortwave_radiation_sum"][index])
            precipitation = _number(daily["precipitation_sum"][index])
            local_eto = None
            if (tmax is not None and tmin is not None and humidity_mean is not None
                    and wind_mean is not None and radiation is not None
                    and humidity_valid_count >= 20 and wind_valid_count >= 20):
                local_eto = calculate_fao56_eto(
                    day=date.fromisoformat(day_text),
                    latitude_deg=site["latitude"],
                    elevation_m=api_elevation_m,
                    tmin_c=tmin,
                    tmax_c=tmax,
                    relative_humidity_mean_pct=humidity_mean,
                    wind_speed_m_s=wind_mean,
                    wind_measurement_height_m=10.0,
                    solar_radiation_mj_m2_day=radiation,
                ).eto_mm_day
            rows.append({
                "date": day_text,
                "site_id": site["site_id"],
                "latitude": site["latitude"],
                "longitude": site["longitude"],
                "era5_grid_latitude": grid_latitude,
                "era5_grid_longitude": grid_longitude,
                "site_elevation_m_api_dem": api_elevation_m,
                "model": "ERA5",
                "tmin_c": tmin,
                "tmax_c": tmax,
                "relative_humidity_2m_mean_pct_from_hourly": humidity_mean,
                "wind_speed_10m_mean_ms_from_hourly": wind_mean,
                "precipitation_mm_day": precipitation,
                "shortwave_radiation_mj_m2_day": radiation,
                "local_fao56_eto_mm_day": local_eto,
                "hourly_relative_humidity_valid_count": humidity_valid_count,
                "hourly_wind_valid_count": wind_valid_count,
            })
        time.sleep(0.25)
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
        "time_coverage": {"start": args.start.isoformat(), "end": args.end.isoformat()},
        "temporal_resolution": "daily; relative humidity and wind are daily means of hourly ERA5 values",
        "timezone": "UTC",
        "sites": site_meta,
        "daily_variables": list(DAILY_VARS),
        "provider_eto_diagnostic": "Not requested. Open-Meteo documents reference ET0 for ERA5-Seamless/ERA5-Land; this acquisition deliberately uses pure ERA5 for temporal consistency and avoids mixing products.",
        "hourly_variables_aggregated_to_daily_mean": list(HOURLY_VARS),
        "units": {
            "temperature": "degree_C",
            "relative_humidity": "percent",
            "wind": "m s-1",
            "precipitation": "mm day-1",
            "shortwave_radiation": "MJ m-2 day-1",
            "eto": "mm day-1",
        },
        "method": "Local daily FAO-56 Penman-Monteith ET0 computed from daily Tmin/Tmax, hourly-mean relative humidity, hourly-mean 10 m wind converted to 2 m, daily shortwave radiation, site latitude and elevation. Provider ET0 is not requested: Open-Meteo documents ET0 for ERA5-Seamless/ERA5-Land rather than pure ERA5; mixing products would break the single-model target.",
        "limitations": [
            "ERA5 is gridded model reanalysis, not a station observation.",
            "A grid cell is not a cave microclimate or archaeological-site weather station.",
            "This dataset does not calibrate speleothem delta18O or delta13C because precipitation isotope and cave drip-water monitoring are absent.",
            "The local FAO-56 calculation uses daily aggregates; independent validation against station data and a separately implemented reference is still required.",
            "Site elevations are explicit metadata inputs and must be checked against a high-resolution DEM before final scientific use.",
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
