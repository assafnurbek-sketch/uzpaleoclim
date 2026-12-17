import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import era5_batch150 as batch


class BatchTest(unittest.TestCase):
    def test_inventory(self):
        groups = batch.plan()
        self.assertEqual(len(groups), 30)
        ids = set()
        for group in groups:
            with batch.group(group):
                self.assertEqual(len(batch.era.select_sites(batch.REGISTRY)), 5)
                self.assertEqual(batch.noaa.IDS, group)
                ids.update(group)
        self.assertEqual(len(ids), 150)
        self.assertFalse(ids & batch.PILOT)
        self.assertEqual(set(batch.era.IDS), batch.PILOT)

    def test_stop_on_incomplete(self):
        with tempfile.TemporaryDirectory() as d, patch.object(batch, "ROOT", Path(d)), patch.object(batch.era, "run", return_value=[]) as run, patch.object(batch.noaa, "run") as compare:
            self.assertEqual(batch.main(), 1)
            run.assert_called_once()
            compare.assert_not_called()
            self.assertEqual(set(batch.noaa.IDS), batch.PILOT)

    def test_duplicate_assignment(self):
        with tempfile.TemporaryDirectory() as d:
            table = Path(d)/"daily.csv"
            data = batch.TABLE.read_bytes()
            table.write_bytes(data.rstrip()+b"\n"+data.splitlines()[1])
            with self.assertRaises(ValueError):
                batch.plan(table)
