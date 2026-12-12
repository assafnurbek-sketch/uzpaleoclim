"""Unit tests for soil-cache provenance events.

Run from the repository root with:
    python -m unittest discover -s tests -p "test_cache_provenance.py" -v
"""
import builtins
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import soil_self_healing as soil
from provenance_runtime import ProvenanceRun


class CacheProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.cache_path = Path(self.temp_dir.name) / "soil_cache.json"
        self.cache_path_patch = patch.object(soil, "CACHE_FILE", str(self.cache_path))
        self.cache_path_patch.start()
        self.addCleanup(self.cache_path_patch.stop)
        self.audit = ProvenanceRun(site_name="cache-provenance-test")

    def test_successful_cache_write_and_read_are_summarized(self):
        expected = {"40.880_71.450": {"score": 73.5, "source": "test"}}

        soil._save_cache(expected, self.audit)
        loaded = soil._load_cache(self.audit)

        self.assertEqual(loaded, expected)
        self.assertEqual(
            [event["status"] for event in self.audit.events],
            ["written", "loaded"],
        )
        summary = self.audit.summary()
        self.assertEqual(summary["cache_event_count"], 2)
        self.assertEqual(summary["cache_read_count"], 1)
        self.assertEqual(summary["cache_write_count"], 1)
        self.assertEqual(summary["cache_read_error_count"], 0)
        self.assertEqual(summary["cache_write_error_count"], 0)

    def test_corrupt_json_is_recorded_as_read_error(self):
        self.cache_path.write_text('{"broken": ', encoding="utf-8")

        self.assertEqual(soil._load_cache(self.audit), {})
        event = self.audit.events[-1]
        self.assertEqual(event["event_type"], "cache")
        self.assertEqual(event["method"], "json_cache_read")
        self.assertEqual(event["status"], "corrupt_json")
        self.assertEqual(self.audit.summary()["cache_read_error_count"], 1)

    def test_successful_cache_write_records_size_and_record_count(self):
        cache = {"site-a": {"score": 81.2}}

        soil._save_cache(cache, self.audit)

        event = self.audit.events[-1]
        self.assertEqual(event["event_type"], "cache")
        self.assertEqual(event["method"], "json_cache_write")
        self.assertEqual(event["status"], "written")
        self.assertEqual(event["parameters"]["record_count"], 1)
        self.assertGreater(event["parameters"]["file_size_bytes"], 0)

    def test_cache_write_error_is_recorded_and_reraised(self):
        real_open = builtins.open

        def failing_open(file, mode="r", *args, **kwargs):
            if str(file) == str(self.cache_path) and "w" in mode:
                raise OSError("simulated disk-full condition")
            return real_open(file, mode, *args, **kwargs)

        with patch("builtins.open", side_effect=failing_open):
            with self.assertRaisesRegex(OSError, "simulated disk-full"):
                soil._save_cache({"site-a": {"score": 81.2}}, self.audit)

        event = self.audit.events[-1]
        self.assertEqual(event["event_type"], "cache")
        self.assertEqual(event["method"], "json_cache_write")
        self.assertEqual(event["status"], "write_error")
        self.assertEqual(event["parameters"]["error_type"], "OSError")
        self.assertEqual(self.audit.summary()["cache_write_error_count"], 1)


if __name__ == "__main__":
    unittest.main()
