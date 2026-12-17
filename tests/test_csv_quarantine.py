import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.start_with_drive_data import install_inputs
from uzpac.science.quarantine_policy import QUARANTINED_CSV, is_quarantined
from uzpac.api.security import resolve_result_download

class QuarantineTests(unittest.TestCase):
    def test_exact_inventory_and_paired_downloads(self):
        self.assertEqual(len(QUARANTINED_CSV), 59)
        for name in QUARANTINED_CSV:
            self.assertFalse(Path(name).exists(), name)
            self.assertTrue(is_quarantined(name))
            self.assertTrue(is_quarantined(str(Path(name).with_suffix(".html"))))
        self.assertFalse(is_quarantined("data/era5_daily.csv"))
        self.assertFalse(is_quarantined("results/verified_measurements.csv"))

    def test_install_skips_archived_file_and_refuses_active_copy(self):
        name = sorted(QUARANTINED_CSV)[0]
        with tempfile.TemporaryDirectory() as s, tempfile.TemporaryDirectory() as r:
            stage, root = Path(s), Path(r)
            p = stage / name
            p.parent.mkdir(parents=True)
            p.write_bytes(b"old")
            manifest = {"files": [{"path": name, "bytes": 3,
                "sha256": hashlib.sha256(b"old").hexdigest(),
                "kind": "external_candidate", "mode": "100644"}]}
            install_inputs(stage, manifest, root)
            self.assertFalse((root/name).exists())
            dst = root/name
            dst.parent.mkdir(parents=True)
            dst.write_bytes(b"old")
            with self.assertRaises(ValueError):
                install_inputs(stage, manifest, root)

    def test_download_denies_existing_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"results"
            root.mkdir()
            path = root/"ML_TOP3_old.html"
            path.write_text("legacy")
            with self.assertRaises(FileNotFoundError):
                resolve_result_download(str(path), root)
            good = root/"verified.csv"
            good.write_text("source")
            self.assertEqual(resolve_result_download(str(good), root), good)
