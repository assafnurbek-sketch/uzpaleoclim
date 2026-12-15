"""Historical climate anomalies from ERA5 daily reanalysis.

This module computes descriptive instrumental-era anomalies only. It does not
reconstruct pre-instrumental climate and does not treat reanalysis as station
observations. SPI/SPEI are explicitly withheld until a reviewed distributional
implementation and complete monthly inputs are available.
"""
from __future__ import annotations

import calendar
import csv
import datetime as dt
import io
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

ARCHIVE_ENDPOINT = "https://archive-api.open-meteo.com/v1/archive"
SOURCE_MODEL = "era5"
SOURCE_NAME = "Copernicus ERA5 via Open-Meteo Historical Weather API"
SOURCE_URL = "https://open-meteo.com/en/docs/historical-weather-api"
COPERNICUS_URL = "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels"
DEFAULT_BASELINE = (1991, 2020)
VARIABLES = (
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
)


class HistoricalClimateUnavailable(RuntimeError):
    """Raised when historical reanalysis data cannot be retrieved or validated."""


def _finite(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except (TypeError, ValueError, OverflowError):
            return None
    if not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _validate_year(value: Any, label: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a whole year.")
    try:
        year = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a whole year.") from exc
    if str(value).strip() not in {str(year), f"{year}.0"}:
        raise ValueError(f"{label} must be a whole calendar year.")
    if year < 1950:
        raise ValueError(
            f"{label} is outside ERA5 coverage: this reanalysis series begins in 1950. "
            "Pre-1950 climate values are not available from this endpoint."
        )
    if year > dt.date.today().year:
        raise ValueError(f"{label} cannot be later than the current calendar year.")
    return year


def _validate_coordinate(value: Any, label: str, low: float, high: float) -> float:
    number = _finite(value)
    if number is None or not low <= number <= high:
        raise ValueError(f"{label} must be between {low:g} and {high:g}.")
    return number


def _parse_daily(payload: dict[str, Any]) -> list[dict[str, Any]]:
    daily = payload.get("daily")
    if not isinstance(daily, dict) or not isinstance(daily.get("time"), list):
        raise HistoricalClimateUnavailable("ERA5 response has no daily time axis.")
    dates = daily["time"]
    if not dates:
        raise HistoricalClimateUnavailable("ERA5 returned no daily observations.")
    arrays = {name: daily.get(name) for name in VARIABLES}
    if any(not isinstance(values, list) or len(values) != len(dates) for values in arrays.values()):
        raise HistoricalClimateUnavailable("ERA5 daily variables have inconsistent lengths.")
    rows = []
    previous = None
    for index, raw_date in enumerate(dates):
        try:
            day = dt.date.fromisoformat(raw_date)
        except (TypeError, ValueError) as exc:
            raise HistoricalClimateUnavailable("ERA5 returned an invalid date.") from exc
        if previous is not None and (day - previous).days != 1:
            raise HistoricalClimateUnavailable("ERA5 daily time axis contains a gap or duplicate.")
        previous = day
        row = {"date": day.isoformat()}
        for name, values in arrays.items():
            row[name] = _finite(values[index])
        # Do not silently substitute missing meteorological values.
        if any(row[name] is None for name in VARIABLES):
            continue
        rows.append(row)
    if len(rows) < 365:
        raise HistoricalClimateUnavailable("Too few complete daily records for a defensible baseline analysis.")
    return rows


def _monthly(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for row in rows:
        day = dt.date.fromisoformat(row["date"])
        groups.setdefault((day.year, day.month), []).append(row)
    result = []
    for (year, month), values in sorted(groups.items()):
        expected_days = calendar.monthrange(year, month)[1]
        if len(values) != expected_days:
            continue
        result.append({
            "year": year,
            "month": month,
            "days": len(values),
            "temperature_mean_c": sum(x["temperature_2m_mean"] for x in values) / len(values),
            "temperature_max_mean_c": sum(x["temperature_2m_max"] for x in values) / len(values),
            "temperature_min_mean_c": sum(x["temperature_2m_min"] for x in values) / len(values),
            "precipitation_sum_mm": sum(x["precipitation_sum"] for x in values),
        })
    return result


def _add_anomalies(months: list[dict[str, Any]], baseline: tuple[int, int]) -> None:
    start, end = baseline
    if start < 1950 or end < start:
        raise ValueError("Baseline must be an inclusive period beginning in 1950.")
    fields = ("temperature_mean_c", "precipitation_sum_mm")
    climatology: dict[tuple[int, str], list[float]] = {}
    for row in months:
        if start <= row["year"] <= end:
            for field in fields:
                climatology.setdefault((row["month"], field), []).append(row[field])
    minimum_years = math.ceil((end - start + 1) * 0.8)
    missing = [(month, field) for month in range(1, 13) for field in fields
               if len(climatology.get((month, field), [])) < minimum_years]
    if missing:
        raise HistoricalClimateUnavailable(
            "Baseline has less than 80% complete monthly coverage for at least one calendar month."
        )
    for row in months:
        for field in fields:
            reference = climatology[(row["month"], field)]
            normal = sum(reference) / len(reference)
            row[field.replace("_sum_mm", "_normal_mm").replace("_mean_c", "_normal_c")] = round(normal, 4)
            if field == "temperature_mean_c":
                row["temperature_anomaly_c"] = round(row[field] - normal, 4)
            elif field == "precipitation_sum_mm":
                row["precipitation_anomaly_mm"] = round(row[field] - normal, 4)
                row["precipitation_anomaly_percent"] = (
                    round(100 * (row[field] - normal) / normal, 2) if normal > 0 else None
                )


def _annual(months: list[dict[str, Any]], baseline: tuple[int, int]) -> list[dict[str, Any]]:
    groups: dict[int, list[dict[str, Any]]] = {}
    for row in months:
        groups.setdefault(row["year"], []).append(row)
    complete = []
    for year, values in sorted(groups.items()):
        if len(values) != 12:
            continue
        temp = sum(x["temperature_mean_c"] * x["days"] for x in values) / sum(x["days"] for x in values)
        rain = sum(x["precipitation_sum_mm"] for x in values)
        temp_normal = sum(x["temperature_normal_c"] * x["days"] for x in values) / sum(x["days"] for x in values)
        rain_normal = sum(x["precipitation_normal_mm"] for x in values)
        complete.append({
            "year": year, "temperature_mean_c": round(temp, 4),
            "temperature_anomaly_c": round(temp - temp_normal, 4),
            "precipitation_sum_mm": round(rain, 3),
            "precipitation_anomaly_mm": round(rain - rain_normal, 3),
            "precipitation_anomaly_percent": round(100 * (rain - rain_normal) / rain_normal, 2) if rain_normal > 0 else None,
        })
    return complete


def _seasonal(months: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate complete DJF/MAM/JJA/SON seasons; DJF is labelled by Jan/Feb year."""
    seasons = {
        "DJF": ((12, -1), (1, 0), (2, 0)),
        "MAM": ((3, 0), (4, 0), (5, 0)),
        "JJA": ((6, 0), (7, 0), (8, 0)),
        "SON": ((9, 0), (10, 0), (11, 0)),
    }
    by_key = {(row["year"], row["month"]): row for row in months}
    output = []
    years = sorted({row["year"] for row in months})
    for year in years:
        for season, offsets in seasons.items():
            selected = []
            for month, year_offset in offsets:
                row = by_key.get((year + year_offset, month))
                if row is not None:
                    selected.append(row)
            if len(selected) != 3:
                continue
            days = sum(row["days"] for row in selected)
            temp = sum(row["temperature_mean_c"] * row["days"] for row in selected) / days
            temp_normal = sum(row["temperature_normal_c"] * row["days"] for row in selected) / days
            rain = sum(row["precipitation_sum_mm"] for row in selected)
            rain_normal = sum(row["precipitation_normal_mm"] for row in selected)
            output.append({
                "season_year": year, "season": season,
                "temperature_mean_c": round(temp, 4),
                "temperature_anomaly_c": round(temp - temp_normal, 4),
                "precipitation_sum_mm": round(rain, 3),
                "precipitation_anomaly_mm": round(rain - rain_normal, 3),
                "precipitation_anomaly_percent": round(100 * (rain - rain_normal) / rain_normal, 2) if rain_normal > 0 else None,
            })
    return output


def _extremes(rows: list[dict[str, Any]], baseline: tuple[int, int]) -> list[dict[str, Any]]:
    years: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        year = int(row["date"][:4])
        years.setdefault(year, []).append(row)
    complete_years = {
        year for year, values in years.items()
        if len(values) == (366 if calendar.isleap(year) else 365)
    }
    wet_baseline = [
        row["precipitation_sum"]
        for year in complete_years
        if baseline[0] <= year <= baseline[1]
        for row in years[year]
        if row["precipitation_sum"] >= 1.0
    ]
    if not wet_baseline:
        return []
    ordered = sorted(wet_baseline)
    threshold = ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]
    output = []
    for year, values in sorted(years.items()):
        if year not in complete_years:
            continue
        rain = [x["precipitation_sum"] for x in values]
        tmax = [x["temperature_2m_max"] for x in values]
        tmin = [x["temperature_2m_min"] for x in values]
        wet = [value >= 1.0 for value in rain]
        longest_dry = longest_wet = current_dry = current_wet = 0
        for is_wet in wet:
            current_wet = current_wet + 1 if is_wet else 0
            current_dry = 0 if is_wet else current_dry + 1
            longest_wet = max(longest_wet, current_wet)
            longest_dry = max(longest_dry, current_dry)
        rolling5 = [sum(rain[i:i+5]) for i in range(max(0, len(rain)-4))]
        output.append({
            "year": year, "TXx_c": round(max(tmax), 3), "TNn_c": round(min(tmin), 3),
            "Rx1day_mm": round(max(rain), 3),
            "Rx5day_mm": round(max(rolling5), 3) if rolling5 else None,
            "CDD_days": longest_dry, "CWD_days": longest_wet,
            "R95p_mm": round(sum(value for value in rain if value > threshold), 3),
            "R95p_wetday_threshold_mm": round(threshold, 3),
        })
    return output


def build_historical_climate_anomalies(
    latitude: Any, longitude: Any, start_year: Any, end_year: Any,
    baseline_start: Any = DEFAULT_BASELINE[0], baseline_end: Any = DEFAULT_BASELINE[1],
    location_name: str = "", *, opener: Any = urllib.request.urlopen,
) -> dict[str, Any]:
    lat = _validate_coordinate(latitude, "Latitude", 34.0, 48.0)
    lon = _validate_coordinate(longitude, "Longitude", 54.0, 82.0)
    start = _validate_year(start_year, "Start year")
    end = _validate_year(end_year, "End year")
    base_start = _validate_year(baseline_start, "Baseline start")
    base_end = _validate_year(baseline_end, "Baseline end")
    if start > end or base_start > base_end:
        raise ValueError("Start year must not exceed end year.")
    if base_start < start or base_end > end:
        raise ValueError("Requested data period must include the complete baseline period.")
    if end - start > 100:
        raise ValueError("A single request is limited to 101 years.")
    params = {
        "latitude": f"{lat:.5f}", "longitude": f"{lon:.5f}",
        "start_date": f"{start}-01-01", "end_date": f"{end}-12-31",
        "daily": ",".join(VARIABLES), "timezone": "UTC", "models": SOURCE_MODEL,
        "cell_selection": "nearest", "elevation": "nan",
    }
    url = ARCHIVE_ENDPOINT + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "UzPaC/1.0"})
    try:
        with opener(request, timeout=60) as response:
            if getattr(response, "status", 200) != 200:
                raise HistoricalClimateUnavailable("Historical reanalysis provider returned a non-200 response.")
            payload = json.loads(response.read().decode("utf-8"))
    except HistoricalClimateUnavailable:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HistoricalClimateUnavailable("ERA5 historical API could not be reached or parsed.") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("daily_units"), dict):
        raise HistoricalClimateUnavailable("Historical API response has no daily unit metadata.")
    units = payload["daily_units"]
    if units.get("temperature_2m_mean") != "°C" or units.get("precipitation_sum") != "mm":
        raise HistoricalClimateUnavailable("ERA5 response units do not match the expected °C and mm contract.")
    rows = _parse_daily(payload)
    months = _monthly(rows)
    baseline = (base_start, base_end)
    _add_anomalies(months, baseline)
    seasonal = _seasonal(months)
    annual = _annual(months, baseline)
    extremes = _extremes(rows, baseline)
    return {
        "analysis_kind": "HISTORICAL_INSTRUMENTAL_CLIMATE_ANOMALIES",
        "status": "REANALYSIS_DERIVED_DESCRIPTIVE_ANOMALIES_NOT_STATION_OBSERVATIONS",
        "location": {"name": str(location_name or "Tanlangan koordinata")[:120], "requested_latitude": lat, "requested_longitude": lon,
                     "latitude": _finite(payload.get("latitude")) or lat,
                     "longitude": _finite(payload.get("longitude")) or lon},
        "grid_cell": {"latitude": _finite(payload.get("latitude")), "longitude": _finite(payload.get("longitude")),
                      "elevation_m": _finite(payload.get("elevation")),
                      "selection": "nearest", "statistical_elevation_downscaling": "disabled"},
        "source": {"name": SOURCE_NAME, "model": SOURCE_MODEL, "url": SOURCE_URL,
                   "copernicus_dataset": COPERNICUS_URL, "doi": "10.24381/cds.adbb2d47",
                   "spatial_resolution": "0.25 degree (~25 km)", "temporal_resolution": "daily aggregation from hourly reanalysis"},
        "companion_sources": [{
            "name": "Copernicus ERA5-Land",
            "url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land",
            "doi": "10.24381/cds.e2161bac",
            "temporal_coverage": "1950-present",
            "spatial_resolution": "0.1 degree (~9 km native grid)",
            "potential_variables": ["soil_temperature", "soil_moisture", "snow_depth"],
            "precipitation_available_from_open_meteo_model": False,
            "status": "SEPARATE_DATASET_NOT_MIXED_IN_THIS_ANALYSIS",
        }],
        "requested_period": {"start_year": start, "end_year": end},
        "baseline_period": {"start_year": base_start, "end_year": base_end},
        "daily_complete_records": len(rows),
        "monthly": months, "seasonal": seasonal, "annual": annual, "extremes": extremes,
        "drought_indices": {"SPI": "NOT_COMPUTED_REQUIRES_REVIEWED_GAMMA_FIT_AND_MONTHLY_PRECIPITATION_VALIDATION",
                            "SPEI": "NOT_COMPUTED_REQUIRES_REVIEWED_WATER_BALANCE_AND_DISTRIBUTION_FIT"},
        "calibration": {"speleothem": "BLOCKED_NO_SITE_MODERN_MONITORING_AND_INDEPENDENT_HOLDOUT_VALIDATION",
                        "tree_rings": "BLOCKED_PENDING_SITE_SPECIES_CHRONOLOGY_AND_INDEPENDENT_VALIDATION"},
        "limitations": [
            "ERA5 is an atmospheric reanalysis estimate, not a station observation.",
            "Monthly anomalies compare each calendar month with that month's baseline climatology.",
            "Annual rows are emitted only when all 12 months are complete.",
            "Extremes are descriptive ETCCDI-style indices; R95p threshold is computed from baseline wet days at this grid point.",
            "SPI/SPEI are deliberately not estimated in this release.",
            "No pre-1950 climate values are reconstructed by this endpoint.",
        ],
    }


def historical_anomalies_csv(result: dict[str, Any]) -> str:
    """Export anomaly rows with repeatable site, coordinate, grid and source provenance."""
    provenance_fields = [
        "site_id", "site_name", "latitude", "longitude",
        "coordinate_crs", "coordinate_units",
        "coordinate_source", "coordinate_status", "coordinate_precision_m",
        "requested_latitude", "requested_longitude",
        "era5_grid_latitude", "era5_grid_longitude", "grid_selection",
        "climate_source", "climate_model", "source_url", "source_doi",
        "requested_start_year", "requested_end_year",
        "baseline_start_year", "baseline_end_year",
        "generated_at", "software_version",
    ]
    fields = [
        "record_type", "year", "month", "season", "temperature_mean_c",
        "temperature_anomaly_c", "precipitation_sum_mm",
        "precipitation_anomaly_mm", "precipitation_anomaly_percent",
        "TXx_c", "TNn_c", "Rx1day_mm", "Rx5day_mm", "CDD_days", "CWD_days",
        "R95p_mm", "R95p_wetday_threshold_mm",
        *provenance_fields,
    ]
    metadata = dict(result.get("csv_provenance") or {})
    metadata = {field: metadata.get(field) for field in provenance_fields}
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    # Keep metadata available even if a future valid query returns no aggregate rows.
    writer.writerow({"record_type": "metadata", **metadata})
    for category in ("monthly", "seasonal", "annual", "extremes"):
        for record in result.get(category, []):
            row = dict(record)
            row["record_type"] = category
            if "season_year" in row:
                row["year"] = row.pop("season_year")
            writer.writerow({**row, **metadata})
    return stream.getvalue()
