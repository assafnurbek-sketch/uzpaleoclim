"""Operational short-range weather forecasts for registered Uzbekistan site coordinates.

This module is deliberately separate from paleoclimate reconstruction. It retrieves
forecast data from Open-Meteo and never converts forecast values into historical climate.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


OPEN_METEO_ENDPOINT = "https://api.open-meteo.com/v1/forecast"
FORECAST_DAYS = 7
UZBEKISTAN_BOUNDS = {
    "latitude_min": 34.0,
    "latitude_max": 48.0,
    "longitude_min": 54.0,
    "longitude_max": 82.0,
}

WEATHER_CODES_EN = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle",
    53: "Moderate drizzle", 55: "Dense drizzle", 56: "Light freezing drizzle",
    57: "Dense freezing drizzle", 61: "Slight rain", 63: "Moderate rain",
    65: "Heavy rain", 66: "Light freezing rain", 67: "Heavy freezing rain",
    71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Slight rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
    85: "Slight snow showers", 86: "Heavy snow showers", 95: "Thunderstorm",
    96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail",
}

WEATHER_CODES_UZ = {
    0: "Ochiq osmon",
    1: "Asosan ochiq",
    2: "Qisman bulutli",
    3: "Bulutli",
    45: "Tuman",
    48: "Qirovli tuman",
    51: "Yengil shivalama",
    53: "O‘rtacha shivalama",
    55: "Kuchli shivalama",
    56: "Muzlaydigan yengil shivalama",
    57: "Muzlaydigan kuchli shivalama",
    61: "Yengil yomg‘ir",
    63: "O‘rtacha yomg‘ir",
    65: "Kuchli yomg‘ir",
    66: "Muzlaydigan yengil yomg‘ir",
    67: "Muzlaydigan kuchli yomg‘ir",
    71: "Yengil qor",
    73: "O‘rtacha qor",
    75: "Kuchli qor",
    77: "Qor donachalari",
    80: "Yengil jala",
    81: "O‘rtacha jala",
    82: "Kuchli jala",
    85: "Yengil qor jala",
    86: "Kuchli qor jala",
    95: "Momaqaldiroq",
    96: "Do‘l ehtimoli bilan momaqaldiroq",
    99: "Kuchli do‘l ehtimoli bilan momaqaldiroq",
}


class WeatherForecastValidationError(ValueError):
    """Raised when the requested forecast coordinates or response shape are invalid."""


class WeatherForecastUnavailable(RuntimeError):
    """Raised when the external operational weather provider is unavailable."""


def _coordinate(value: Any, label: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool):
        raise WeatherForecastValidationError(f"{label} must be a finite number.")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise WeatherForecastValidationError(f"{label} must be a finite number.") from exc
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise WeatherForecastValidationError(
            f"{label} must be between {minimum:g} and {maximum:g} for the Uzbekistan site catalogue."
        )
    return number


def _number_or_none(value: Any) -> float | int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return value


def build_weather_forecast(
    latitude: Any,
    longitude: Any,
    location_name: str = "",
    *,
    opener: Any = urllib.request.urlopen,
) -> dict[str, Any]:
    """Fetch a seven-day forecast for a selected Uzbekistan site or custom coordinate."""
    lat = _coordinate(
        latitude, "Latitude", UZBEKISTAN_BOUNDS["latitude_min"], UZBEKISTAN_BOUNDS["latitude_max"]
    )
    lon = _coordinate(
        longitude, "Longitude", UZBEKISTAN_BOUNDS["longitude_min"], UZBEKISTAN_BOUNDS["longitude_max"]
    )
    name = str(location_name or "").strip()[:120] or "Tanlangan koordinata"

    params = {
        "latitude": f"{lat:.5f}",
        "longitude": f"{lon:.5f}",
        "current": (
            "temperature_2m,relative_humidity_2m,apparent_temperature,"
            "is_day,precipitation,weather_code,wind_speed_10m"
        ),
        "daily": (
            "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,"
            "precipitation_probability_max,wind_speed_10m_max"
        ),
        "forecast_days": str(FORECAST_DAYS),
        "timezone": "auto",
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
    url = OPEN_METEO_ENDPOINT + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "UzPaC/1.0 weather-forecast"},
    )
    try:
        with opener(request, timeout=15) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise WeatherForecastUnavailable(f"Weather provider returned HTTP {status}.")
            payload = json.loads(response.read().decode("utf-8"))
    except WeatherForecastUnavailable:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WeatherForecastUnavailable("Open-Meteo forecast service could not be reached or parsed.") from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("current"), dict):
        raise WeatherForecastUnavailable("Weather provider response is missing current conditions.")
    daily = payload.get("daily")
    if not isinstance(daily, dict):
        raise WeatherForecastUnavailable("Weather provider response is missing the daily forecast.")

    required = (
        "time",
        "weather_code",
        "temperature_2m_max",
        "temperature_2m_min",
        "precipitation_sum",
        "precipitation_probability_max",
        "wind_speed_10m_max",
    )
    if any(not isinstance(daily.get(key), list) for key in required):
        raise WeatherForecastUnavailable("Weather provider returned an incomplete daily forecast.")
    lengths = {len(daily[key]) for key in required}
    if len(lengths) != 1 or not lengths or next(iter(lengths)) < 1:
        raise WeatherForecastUnavailable("Weather provider returned inconsistent daily forecast arrays.")

    current = payload["current"]
    current_code = _number_or_none(current.get("weather_code"))
    current_out = {
        "time": current.get("time"),
        "temperature_c": _number_or_none(current.get("temperature_2m")),
        "apparent_temperature_c": _number_or_none(current.get("apparent_temperature")),
        "relative_humidity_percent": _number_or_none(current.get("relative_humidity_2m")),
        "precipitation_mm": _number_or_none(current.get("precipitation")),
        "wind_speed_kmh": _number_or_none(current.get("wind_speed_10m")),
        "weather_code": current_code,
        "weather_description_uz": WEATHER_CODES_UZ.get(int(current_code), "Holat tavsifi mavjud emas")
        if current_code is not None else "Holat tavsifi mavjud emas",
        "weather_description_en": WEATHER_CODES_EN.get(int(current_code), "Description unavailable")
        if current_code is not None else "Description unavailable",
    }

    days = []
    count = min(next(iter(lengths)), FORECAST_DAYS)
    for index in range(count):
        code = _number_or_none(daily["weather_code"][index])
        days.append({
            "date": daily["time"][index],
            "weather_code": code,
            "weather_description_uz": WEATHER_CODES_UZ.get(int(code), "Holat tavsifi mavjud emas")
            if code is not None else "Holat tavsifi mavjud emas",
            "weather_description_en": WEATHER_CODES_EN.get(int(code), "Description unavailable")
            if code is not None else "Description unavailable",
            "temperature_max_c": _number_or_none(daily["temperature_2m_max"][index]),
            "temperature_min_c": _number_or_none(daily["temperature_2m_min"][index]),
            "precipitation_sum_mm": _number_or_none(daily["precipitation_sum"][index]),
            "precipitation_probability_max_percent": _number_or_none(
                daily["precipitation_probability_max"][index]
            ),
            "wind_speed_max_kmh": _number_or_none(daily["wind_speed_10m_max"][index]),
        })

    return {
        "status": "OPERATIONAL_WEATHER_FORECAST_NOT_PALEOCLIMATE_RECONSTRUCTION",
        "location": {"name": name, "latitude": lat, "longitude": lon},
        "provider": "Open-Meteo",
        "provider_url": "https://open-meteo.com/",
        "api_url": url,
        "retrieved_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "timezone": payload.get("timezone"),
        "timezone_abbreviation": payload.get("timezone_abbreviation"),
        "forecast_days": len(days),
        "current": current_out,
        "daily": days,
        "scientific_note": (
            "Operational short-range weather forecast only. These values are not "
            "paleoclimate reconstructions, archaeological-period observations, or "
            "validated climate projections."
        ),
    }
