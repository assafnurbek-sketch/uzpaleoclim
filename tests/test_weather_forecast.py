import json
import unittest
from unittest.mock import patch

from uzpac.api.weather_forecast import (
    WeatherForecastUnavailable,
    WeatherForecastValidationError,
    build_weather_forecast,
)


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


def sample_payload():
    return {
        "timezone": "Asia/Tashkent",
        "timezone_abbreviation": "GMT+5",
        "current": {
            "time": "2026-12-14T12:00",
            "temperature_2m": 8.2,
            "relative_humidity_2m": 55,
            "apparent_temperature": 6.1,
            "is_day": 1,
            "precipitation": 0.0,
            "weather_code": 2,
            "wind_speed_10m": 12.4,
        },
        "daily": {
            "time": [f"2026-12-{day:02d}" for day in range(14, 21)],
            "weather_code": [2, 3, 61, 0, 1, 2, 3],
            "temperature_2m_max": [9, 8, 6, 7, 8, 9, 10],
            "temperature_2m_min": [1, 0, -1, -2, 0, 1, 2],
            "precipitation_sum": [0, 0, 4.2, 0, 0, 0.2, 0],
            "precipitation_probability_max": [5, 10, 70, 0, 5, 15, 5],
            "wind_speed_10m_max": [14, 12, 18, 9, 11, 13, 15],
        },
    }


class WeatherForecastTests(unittest.TestCase):
    def test_returns_seven_day_operational_forecast_with_separate_status(self):
        response = FakeResponse(sample_payload())
        result = build_weather_forecast(40.88, 71.45, "Axsikent", opener=lambda *_a, **_k: response)
        self.assertEqual(result["status"], "OPERATIONAL_WEATHER_FORECAST_NOT_PALEOCLIMATE_RECONSTRUCTION")
        self.assertEqual(result["provider"], "Open-Meteo")
        self.assertEqual(result["location"]["name"], "Axsikent")
        self.assertEqual(result["forecast_days"], 7)
        self.assertEqual(result["current"]["temperature_c"], 8.2)
        self.assertEqual(result["daily"][2]["precipitation_sum_mm"], 4.2)
        self.assertIn("not paleoclimate", result["scientific_note"].lower())

    def test_rejects_coordinates_outside_uzbekistan_catalogue_bounds(self):
        for lat, lon in ((33.9, 71.0), (49.0, 71.0), (41.0, 53.9), (41.0, 82.1)):
            with self.subTest(lat=lat, lon=lon), self.assertRaises(WeatherForecastValidationError):
                build_weather_forecast(lat, lon, opener=lambda *_a, **_k: None)

    def test_rejects_non_finite_coordinates(self):
        for lat, lon in (("nan", 71), (41, "inf"), (True, 71)):
            with self.subTest(lat=lat, lon=lon), self.assertRaises(WeatherForecastValidationError):
                build_weather_forecast(lat, lon, opener=lambda *_a, **_k: None)

    def test_incomplete_provider_payload_fails_closed(self):
        response = FakeResponse({"current": {}, "daily": {"time": []}})
        with self.assertRaises(WeatherForecastUnavailable):
            build_weather_forecast(40.88, 71.45, opener=lambda *_a, **_k: response)

    def test_provider_failure_is_reported_as_unavailable(self):
        def fail(*_args, **_kwargs):
            raise TimeoutError("provider timeout")
        with self.assertRaises(WeatherForecastUnavailable):
            build_weather_forecast(40.88, 71.45, opener=fail)


if __name__ == "__main__":
    unittest.main()
