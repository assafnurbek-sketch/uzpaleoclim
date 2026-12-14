"""Verify synthetic network fallbacks are disabled and quarantined assets are preserved."""
import ast
import hashlib
import json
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


class SyntheticFallbackDeactivationTests(unittest.TestCase):
    def test_quarantined_assets_are_inactive_and_byte_preserved(self):
        manifest_path = ROOT / "quarantine" / "pr13" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        records = manifest.get("records", [])

        self.assertEqual(manifest.get("count"), 663)
        self.assertEqual(len(records), manifest.get("count"))

        for record in records:
            original = ROOT / record["original_path"]
            quarantined = ROOT / record["quarantine_path"]
            with self.subTest(path=record["original_path"]):
                self.assertFalse(original.exists(), "original active path must be inactive")
                self.assertTrue(quarantined.is_file(), "quarantined copy must exist")
                self.assertTrue(
                    quarantined.is_relative_to(ROOT / "quarantine" / "pr13"),
                    "quarantined asset must remain outside active data paths",
                )
                payload = quarantined.read_bytes()
                git_blob = hashlib.sha1(
                    f"blob {len(payload)}\\0".encode("ascii") + payload
                ).hexdigest()
                self.assertEqual(git_blob, record["git_blob_sha"])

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
