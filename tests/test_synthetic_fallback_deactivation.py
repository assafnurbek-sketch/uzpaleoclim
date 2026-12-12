"""Verify synthetic network fallbacks are disabled while source files are preserved."""
import ast
import ssl
import urllib
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
NETWORK_MODULES = (
    "multi_proxy_paleo_engine.py",
    "paleo_feels_like_system.py",
    "site_paleo_analyzer.py",
    "soil_self_healing.py",
)
PRESERVED_SOURCE_FILES = (
    ".cache_era5/39.67_66.99.json",
    "data/era5_safe_daily_37.26_67.19.json",
    "data/era5_local_seasonal_37.41_67.15.json",
    "data/era5_local_master_39.58_64.01.json",
    "data/era5_master_37.26_67.19.csv",
    "data/external_sources/glofas_37.26_67.19.json",
    "data/soil_cache.json",
    "data/soilgrids_39.75_68.78.json",
    "data/soilgrids_40.88_71.45.json",
)


class SyntheticFallbackDeactivationTests(unittest.TestCase):
    def test_candidate_source_files_are_preserved(self):
        for relative_path in PRESERVED_SOURCE_FILES:
            with self.subTest(path=relative_path):
                self.assertTrue((ROOT / relative_path).is_file(), relative_path)

    def test_offline_urlopen_helpers_only_call_verified_upstream(self):
        for filename in NETWORK_MODULES:
            with self.subTest(module=filename):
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

                self.assertTrue(helper_lines, f"helper missing in {filename}")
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
