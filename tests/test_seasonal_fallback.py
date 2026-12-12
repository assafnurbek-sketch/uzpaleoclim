import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from seasonal_paleo import _local_seasonal_era5_bytes


class RecordingProvenance:
    def __init__(self):
        self.events = []

    def record(self, event_type, **kwargs):
        self.events.append((event_type, kwargs))

    def record_source(self, *args, **kwargs):
        self.events.append(("source", kwargs))


class SeasonalFallbackTests(unittest.TestCase):
    def test_network_failure_does_not_create_synthetic_daily_data(self):
        provenance = RecordingProvenance()
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                with patch("urllib.request.urlopen", side_effect=OSError("network unavailable")):
                    with self.assertRaisesRegex(OSError, "network unavailable"):
                        _local_seasonal_era5_bytes(40.88, 71.45, provenance=provenance)
                self.assertFalse(Path("data/era5_local_seasonal_40.88_71.45.json").exists())
            finally:
                os.chdir(previous)

        self.assertEqual(provenance.events, [])

    def test_cache_without_validated_sidecar_is_not_used(self):
        provenance = RecordingProvenance()
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                Path("data").mkdir()
                Path("data/era5_local_seasonal_40.88_71.45.json").write_text(
                    '{"daily": {"time": []}}', encoding="utf-8"
                )
                with patch("urllib.request.urlopen", side_effect=OSError("network unavailable")):
                    with self.assertRaisesRegex(OSError, "network unavailable"):
                        _local_seasonal_era5_bytes(40.88, 71.45, provenance=provenance)
            finally:
                os.chdir(previous)

        self.assertEqual(provenance.events, [])


if __name__ == "__main__":
    unittest.main()
