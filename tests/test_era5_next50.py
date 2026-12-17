import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import era5_next50 as run
from scripts import era5_batch150 as batch


class Next50Test(unittest.TestCase):
    def test_inventory(self):
        groups = run.plan()
        self.assertEqual(len(groups), 10)
        self.assertEqual(tuple(s for g in groups for s in g), run.EXPECTED_IDS)
        self.assertEqual(len(set(run.EXPECTED_IDS)), 50)
        self.assertFalse(set(run.EXPECTED_IDS) & set(batch.plan()[0]))
        self.assertEqual(run.WORK_MINUTES, 160)
        self.assertEqual(batch.CONNECT_SECONDS, 90)

    def test_stop_at_budget(self):
        with self.assertRaises(run.Checkpoint):
            run.check_deadline(0)

    def test_429_checkpoints_entire_batch(self):
        error = HTTPError("https://example.test", 429, "limit", {"Retry-After": "7200"}, None)
        site = {"site_id": run.EXPECTED_IDS[0]}
        lo, hi = next(batch.era.chunks())
        with patch.object(batch.era, "acquire", side_effect=error) as acquire:
            with run.limits(run.monotonic()+300), self.assertRaises(run.Checkpoint) as caught:
                batch.era.acquire(site, lo, hi, Path("."))
            acquire.assert_called_once()
            self.assertEqual(caught.exception.result["reason"], "HTTP 429")
            self.assertIn("retry_after_utc", caught.exception.result)

    def test_completion_requires_all_12_values(self):
        def recover(registry, path):
            path.mkdir()
            return [dict(site_id=s, complete_core=True, complete_all=all_values)
                    for s in batch.era.IDS]

        for all_values in (False, True):
            with tempfile.TemporaryDirectory() as dest, patch.object(run, "ROOT", Path(dest)), \
                    patch.object(batch.era, "run", side_effect=recover), \
                    patch.object(batch.noaa, "run", return_value=0):
                self.assertEqual(run.main(), 0)
                audit = json.loads((Path(dest)/"audit.json").read_text())
                self.assertEqual(len(audit["results"]), 10)
                self.assertTrue(audit["complete_core"])
                self.assertEqual(audit["complete"], all_values)

    def test_checkpoint_retains_incomplete_status(self):
        with tempfile.TemporaryDirectory() as dest, patch.object(run, "ROOT", Path(dest)), \
                patch.object(batch.era, "run", side_effect=run.Checkpoint("HTTP 429")) as recover:
            self.assertEqual(run.main(), 0)
            recover.assert_called_once()
            audit = json.loads((Path(dest)/"audit.json").read_text())
            self.assertFalse(audit["complete"])
            self.assertEqual(audit["reason"], "HTTP 429")
