import os
import tempfile
import unittest
from pathlib import Path

from seasonal_paleo import _local_seasonal_era5_bytes


class RecordingProvenance:
    def __init__(self):
        self.events = []

    def record(self, event_type, **kwargs):
        self.events.append((event_type, kwargs))


class SeasonalFallbackTests(unittest.TestCase):
    def test_missing_cache_blocks_instead_of_generating_synthetic_data(self):
        provenance = RecordingProvenance()
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                with self.assertRaisesRegex(RuntimeError, "Synthetic monthly midpoint values"):
                    _local_seasonal_era5_bytes(40.88, 71.45, provenance=provenance)
                self.assertFalse(Path("data/era5_local_seasonal_40.88_71.45.json").exists())
            finally:
                os.chdir(previous)

        self.assertEqual(len(provenance.events), 1)
        event, details = provenance.events[0]
        self.assertEqual(event, "data_unavailable")
        self.assertEqual(details["provenance_class"], "UNAVAILABLE")
        self.assertEqual(details["status"], "blocked")

    def test_cache_without_validated_sidecar_is_rejected(self):
        provenance = RecordingProvenance()
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                Path("data").mkdir()
                Path("data/era5_local_seasonal_40.88_71.45.json").write_text(
                    '{"daily": {"time": []}}', encoding="utf-8"
                )
                with self.assertRaisesRegex(RuntimeError, "caches without validated provenance"):
                    _local_seasonal_era5_bytes(40.88, 71.45, provenance=provenance)
            finally:
                os.chdir(previous)

        self.assertEqual(provenance.events[0][0], "data_unavailable")
        self.assertEqual(provenance.events[0][1]["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
