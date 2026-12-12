"""Regression tests for removal of synthetic monument-specific caches."""
import ast
import json
import ssl
import urllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
NETWORK_MODULES = (
    "multi_proxy_paleo_engine.py",
    "paleo_feels_like_system.py",
    "site_paleo_analyzer.py",
    "soil_self_healing.py",
)


class SyntheticCacheCleanupTests(unittest.TestCase):
    def test_confirmed_synthetic_cache_files_are_absent(self):
        for pattern in (
            "era5_safe_daily_*.json",
            "era5_local_seasonal_*.json",
            "era5_local_master_*.json",
        ):
            self.assertEqual(list(DATA.glob(pattern)), [], pattern)

        empty_master = [
            path for path in DATA.glob("era5_master_*.csv")
            if path.stat().st_size == 38
        ]
        self.assertEqual(empty_master, [])

        for path in (
            DATA / "soil_cache.json",
            DATA / "soilgrids_39.75_68.78.json",
            DATA / "soilgrids_40.88_71.45.json",
            ROOT / ".cache_era5" / "39.67_66.99.json",
            ROOT / ".cache_era5" / "40.88_71.45.json",
        ):
            self.assertFalse(path.exists(), str(path))

    def test_remaining_glofas_files_are_discharge_series(self):
        for path in sorted((DATA / "external_sources").glob("glofas_*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            daily = payload.get("daily", {})
            self.assertIn(
                payload.get("daily_units", {}).get("river_discharge"),
                {"m³/s", "m3/s", "m^3 s-1"},
                path.name,
            )
            self.assertIsInstance(daily.get("time"), list, path.name)
            self.assertIsInstance(daily.get("river_discharge"), list, path.name)
            self.assertGreater(len(daily["time"]), 0, path.name)
            self.assertEqual(
                len(daily["time"]), len(daily["river_discharge"]), path.name
            )

    def test_offline_urlopen_helpers_never_generate_fake_payloads(self):
        for filename in NETWORK_MODULES:
            source = (ROOT / filename).read_text(encoding="utf-8")
            lines = source.splitlines(keepends=True)
            helper_lines = []
            collecting = False
            for line in lines:
                if line.startswith("def _uzpaleo_offline_urlopen("):
                    collecting = True
                elif collecting and line.strip() and not line[0].isspace():
                    break
                if collecting:
                    helper_lines.append(line)
            helper_module = ast.parse("".join(helper_lines), filename=filename)
            helper = helper_module.body[0]
            self.assertIsInstance(helper, ast.FunctionDef)
            namespace = {"urllib": urllib}
            isolated = ast.Module(body=[helper], type_ignores=[])
            exec(compile(isolated, filename, "exec"), namespace)
            response = object()
            with patch("urllib.request.urlopen", return_value=response) as upstream:
                result = namespace["_uzpaleo_offline_urlopen"](
                    "https://example.invalid/data",
                    timeout=9,
                    context=ssl._create_unverified_context(),
                )
            upstream.assert_called_once_with(
                "https://example.invalid/data", timeout=9
            )
            self.assertIs(result, response)
            self.assertNotIn("UZPALEO_ENABLE_SYNTHETIC_OFFLINE", source)
            self.assertNotIn("return _Resp(raw)", source)
            self.assertNotIn("def _fetch_openmeteo_fallback", source)


if __name__ == "__main__":
    unittest.main()
