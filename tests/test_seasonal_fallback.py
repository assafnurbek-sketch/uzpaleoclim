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

    def record_source(self, *args, **kwargs):
        self.events.append(("source", kwargs))


class SeasonalFallbackTests(unittest.TestCase):
    def test_missing_cache_blocks_instead_of_generating_synthetic_data(self):
        provenance = RecordingProvenance()
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                with self.assertRaisesRegex(RuntimeError, "Synthetic monthly midpoint values are disabled"):
                    _local_seasonal_era5_bytes(40.88, 71.45, provenance=provenance)
                self.assertFalse(Path("data/era5_local_seasonal_40.88_71.45.json").exists())
            finally:
                os.chdir(previous)

        self.assertEqual(len(provenance.events), 1)
        event, details = provenance.events[0]
        self.assertEqual(event, "data_unavailable")
        self.assertEqual(details["provenance_class"], "UNAVAILABLE")
        self.assertEqual(details["status"], "blocked")

    def test_existing_cache_is_used_and_marked_unknown(self):
        provenance = RecordingProvenance()
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                Path("data").mkdir()
                expected = b'{"daily": {"time": []}}'
                Path("data/era5_local_seasonal_40.88_71.45.json").write_bytes(expected)
                self.assertEqual(
                    _local_seasonal_era5_bytes(40.88, 71.45, provenance=provenance),
                    expected,
                )
            finally:
                os.chdir(previous)

        self.assertEqual(provenance.events[0][0], "source")
        self.assertEqual(provenance.events[0][1]["provenance_class"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
