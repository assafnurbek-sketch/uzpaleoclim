import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import MethodType
from unittest.mock import patch

import app_web
import integrate_all_external_sources
from app_web import UnifiedPaleoHandler
from paleo_master_cli import _read_verified_era5_master
from uzpac.api.errors import RequestValidationError, UpstreamDataUnavailable


class ScientificCacheValidationTests(unittest.TestCase):
    def test_era5_cache_requires_matching_provider_model_url_coordinates_and_hash(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            cache = Path(temp_dir) / "era5.csv"
            sidecar = Path(str(cache) + ".provenance.json")
            payload = (
                b"year,temp_C,feels_C,precip_mm,et0_mm" + bytes([10])
                + b"1951,12,10,300,900" + bytes([10])
            )
            cache.write_bytes(payload)
            url = "https://archive-api.open-meteo.com/v1/archive?models=era5_seamless"
            metadata = {
                "provider": "Open-Meteo Archive API",
                "model": "ERA5-Seamless",
                "url": url,
                "latitude": 40.88,
                "longitude": 71.45,
                "retrieved_utc": "2026-12-12T00:00:00+00:00",
                "temporal_coverage": [1951, 1951],
                "derived_from": "daily archive variables aggregated to annual values",
                "csv_sha256": hashlib.sha256(payload).hexdigest(),
            }
            sidecar.write_text(json.dumps(metadata), encoding="utf-8")
            self.assertEqual(
                _read_verified_era5_master(str(cache), str(sidecar), url, 40.88, 71.45),
                metadata,
            )
            self.assertIsNone(
                _read_verified_era5_master(str(cache), str(sidecar), url, 40.87, 71.45)
            )
            cache.write_bytes(payload + b"# modified" + bytes([10]))
            self.assertIsNone(
                _read_verified_era5_master(str(cache), str(sidecar), url, 40.88, 71.45)
            )

    def test_era5_cache_rejects_missing_or_wrong_model_sidecar(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            cache = Path(temp_dir) / "era5.csv"
            sidecar = Path(str(cache) + ".provenance.json")
            cache.write_text("year,temp_C,feels_C,precip_mm,et0_mm" + chr(10), encoding="utf-8")
            self.assertIsNone(
                _read_verified_era5_master(str(cache), str(sidecar), "url", 1.0, 2.0)
            )
            sidecar.write_text(json.dumps({
                "provider": "Open-Meteo Archive API",
                "model": "best_match",
                "url": "url",
                "latitude": 1.0,
                "longitude": 2.0,
                "csv_sha256": hashlib.sha256(cache.read_bytes()).hexdigest(),
            }), encoding="utf-8")
            self.assertIsNone(
                _read_verified_era5_master(str(cache), str(sidecar), "url", 1.0, 2.0)
            )

    def test_glofas_sidecar_without_source_trace_and_hash_is_rejected(self):
        previous_dir = integrate_all_external_sources.EXT_DIR
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                integrate_all_external_sources.EXT_DIR = temp_dir
                cache = Path(temp_dir) / "glofas_40.88_71.45.json"
                cache.write_text(json.dumps({
                    "latitude": 40.88,
                    "longitude": 71.45,
                    "daily_units": {"river_discharge": "m³/s"},
                    "daily": {"time": ["2000-01-01"], "river_discharge": [1.0]},
                }), encoding="utf-8")
                Path(str(cache) + ".provenance.json").write_text(json.dumps({
                    "source": "GloFAS",
                    "units": "m3/s",
                    "latitude": 40.88,
                    "longitude": 71.45,
                }), encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "source_url"):
                    integrate_all_external_sources.get_glofas_baseline(40.88, 71.45)
        finally:
            integrate_all_external_sources.EXT_DIR = previous_dir

    def test_glofas_json_without_provenance_sidecar_is_rejected(self):
        previous_dir = integrate_all_external_sources.EXT_DIR
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                integrate_all_external_sources.EXT_DIR = temp_dir
                cache = Path(temp_dir) / "glofas_40.88_71.45.json"
                cache.write_text(json.dumps({
                    "daily": {"river_discharge": [1.0, 2.0]},
                    "daily_units": {"river_discharge": "m³/s"},
                }), encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "provenance sidecar"):
                    integrate_all_external_sources.get_glofas_baseline(40.88, 71.45)
        finally:
            integrate_all_external_sources.EXT_DIR = previous_dir


class FakeResponseHandler:
    def __init__(self, path=""):
        self.path = path
        self.status = None
        self.headers = {}
        self.wfile = io.BytesIO()
        self._send_api_error = MethodType(UnifiedPaleoHandler._send_api_error, self)
        self._acquire_analysis_lock = MethodType(UnifiedPaleoHandler._acquire_analysis_lock, self)
        self._log_analysis_failure = MethodType(UnifiedPaleoHandler._log_analysis_failure, self)

    def send_response(self, status):
        self.status = status

    def send_header(self, name, value):
        self.headers[name] = value

    def end_headers(self):
        pass


class ApiErrorResponseTests(unittest.TestCase):
    def test_api_error_is_valid_json_with_service_unavailable_status(self):
        handler = FakeResponseHandler()
        UnifiedPaleoHandler._send_api_error(
            handler, UpstreamDataUnavailable("Verified GloFAS source unavailable.")
        )
        payload = json.loads(handler.wfile.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 503)
        self.assertEqual(handler.headers["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(payload["error"], "upstream_data_unavailable")
        self.assertIn("GloFAS", payload["message"])

    def test_run_all_endpoint_returns_json_when_scientific_data_is_unavailable(self):
        handler = FakeResponseHandler("/api/run_all?lat=40.88&lon=71.45")
        with patch.object(app_web, "run_ml_reconstruction") as legacy_calculation:
            UnifiedPaleoHandler.do_GET(handler)
        payload = json.loads(handler.wfile.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 422)
        self.assertEqual(payload["error"], "scientific_input_unavailable")
        self.assertIn("Legacy all-in-one reconstruction is disabled", payload["message"])
        legacy_calculation.assert_not_called()

    def test_compare_endpoint_returns_json_when_analysis_raises(self):
        handler = FakeResponseHandler("/api/compare?sites=site_0,site_1")
        with patch.object(app_web, "run_multi_site_comparison") as legacy_comparison:
            UnifiedPaleoHandler.do_GET(handler)
        payload = json.loads(handler.wfile.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 422)
        self.assertEqual(payload["error"], "scientific_input_unavailable")
        self.assertIn("Legacy site comparison is disabled", payload["message"])
        legacy_comparison.assert_not_called()

    def test_frontend_uses_checked_json_reader_for_both_analysis_routes(self):
        source = (Path(__file__).resolve().parents[1] / "app_web.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("const data = await readApiJson(resp);"), 2)
        self.assertIn("Server returned HTTP", source)
        self.assertIn('resp.headers.get("content-type")', source)

    def test_invalid_request_uses_client_error_status(self):
        handler = FakeResponseHandler()
        UnifiedPaleoHandler._send_api_error(
            handler, RequestValidationError("Start year must not exceed end year.")
        )
        payload = json.loads(handler.wfile.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 400)
        self.assertEqual(payload["error"], "invalid_request")


if __name__ == "__main__":
    unittest.main()
