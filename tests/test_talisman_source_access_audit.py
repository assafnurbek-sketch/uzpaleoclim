import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.audit_talisman_f11_source_access import (
    parse_noaa_structure,
    verify_archived_sources,
)


class TalismanSourceAccessAuditTests(unittest.TestCase):
    def test_detects_noaa_multiline_variable_definitions_and_rows(self):
        content = (
            "# Talisman F11\n"
            "# F11-1 4 100 2\n"
            "# F11-2 9 200 3\n"
            "## depth\tdepth,,,millimeter,,speleothems,,,N,\n"
            "## age\tage,,,calendar year before present,,speleothems,,,N,\n"
            "## d18O\tdelta 18O,calcite,,per mil VPDB,,speleothems,,isotope ratio mass spectrometry,N,error 0.1 per mil\n"
            "## d13C\tdelta 13C,calcite,,per mil VPDB,,speleothems,,isotope ratio mass spectrometry,N,error 0.1 per mil\n"
            "4\t755\t-10.2\t-5.1\n"
            "5\t800\t-10.3\t-5.2\n"
        )
        result = parse_noaa_structure(content)
        self.assertTrue(result["data_header_found"])
        self.assertEqual(result["data_columns"], ["depth", "age", "d18O", "d13C"])
        self.assertEqual(result["data_row_count"], 2)
        self.assertEqual(result["chronology_horizon_rows"], 2)
        self.assertEqual(result["age_range"], {"min": 755.0, "max": 800.0})
        self.assertEqual(result["depth_range"], {"min": 4.0, "max": 5.0})


    def test_skips_plain_header_repeated_after_noaa_variable_definitions(self):
        content = (
            "## depth\tdepth,,,millimeter,,speleothems,,,N,\n"
            "## age\tage,,,calendar year before present,,speleothems,,,N,\n"
            "## d18O\tdelta 18O,calcite,,per mil VPDB,,speleothems,,,N,\n"
            "depth\tage\td18O\n"
            "4\t755\t-10.2\n"
        )
        result = parse_noaa_structure(content)
        self.assertEqual(result["data_row_count"], 1)

    def test_metadata_only_file_is_not_misclassified_as_proxy_data(self):
        content = (
            "# Talisman F11\n"
            "# F11-1 4 100 2\n"
            "# F11-2 9 200 3\n"
            "# Data variables follow below\n"
        )
        result = parse_noaa_structure(content)
        self.assertFalse(result["data_header_found"])
        self.assertEqual(result["data_row_count"], 0)
        self.assertEqual(result["chronology_horizon_rows"], 2)


    def _write_archive_fixture(
        self, root: Path, *, tamper_archive=False, include_archive=True
    ):
        raw = b"depth\\tage\\td18O\\n1\\t100\\t-8.2\\n"
        archive = gzip.compress(raw, mtime=0)
        stored = gzip.compress(b"changed", mtime=0) if tamper_archive else archive
        archive_path = (
            root / "data/external_sources/talisman2024/tan2024-f11_iso.txt.gz"
        )
        archive_path.parent.mkdir(parents=True, exist_ok=True)
        if include_archive:
            archive_path.write_bytes(stored)
        manifest = {"source_files": [{
            "source_id": "TALISMAN_F11_ISO_2024",
            "repository_path": "data/external_sources/talisman2024/tan2024-f11_iso.txt.gz",
            "repository_compression": "gzip",
            "repository_sha256": hashlib.sha256(archive).hexdigest(),
            "raw_sha256": hashlib.sha256(raw).hexdigest(),
            "repository_byte_count": len(archive),
            "raw_byte_count": len(raw),
        }]}
        manifest_path = (
            root / "data/external_sources/talisman2024/source_manifest.json"
        )
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def test_archived_source_is_verified_independently_of_network_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_archive_fixture(root)
            result = verify_archived_sources(root)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "ARCHIVED_HASH_VERIFIED")
        self.assertTrue(result[0]["archive_sha256_matches"])
        self.assertTrue(result[0]["raw_sha256_matches"])

    def test_archive_hash_mismatch_is_not_marked_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_archive_fixture(root, tamper_archive=True)
            result = verify_archived_sources(root)
        self.assertEqual(result[0]["status"], "ARCHIVE_INTEGRITY_MISMATCH")
        self.assertFalse(result[0]["archive_sha256_matches"])

    def test_missing_local_archive_is_reported_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_archive_fixture(root, include_archive=False)
            result = verify_archived_sources(root)
        self.assertEqual(result[0]["status"], "ARCHIVE_MISSING")


if __name__ == "__main__":
    unittest.main()
