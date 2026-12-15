import csv
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import app_web
from uzpac.scientific_sources import (
    calculate_fazilman_period,
    load_scientific_source_points,
    scientific_sources_csv,
    scientific_sources_geojson,
    scientific_sources_lipd,
)


class FakeHandler:
    def __init__(self, path):
        self.path = path
        self.headers = {}
        self.request_headers = {}
        self.command = "GET"
        self.status = None
        self.body = io.BytesIO()
        self.response_headers = {}

    def send_response(self, status):
        self.status = status

    def send_header(self, name, value):
        self.response_headers[name] = value

    def end_headers(self):
        pass

    def wfile(self):
        return self.body


class ScientificSourceRegistryTests(unittest.TestCase):
    def test_registry_has_exactly_twelve_cited_records(self):
        registry = load_scientific_source_points()
        self.assertEqual(len(registry["points"]), 12)
        for point in registry["points"]:
            self.assertTrue(point["source_id"])
            self.assertTrue(point["name"])
            self.assertTrue(point["doi"])
            self.assertTrue(point["source_url"])

    def test_verified_coordinates_and_unverified_coordinates_are_separate(self):
        registry = load_scientific_source_points()
        verified = [
            point for point in registry["points"]
            if point["lat"] is not None and point["lon"] is not None
        ]
        self.assertEqual(
            {(point["source_id"], point["lat"], point["lon"]) for point in verified},
            {
                ("UZP-SP-001", 38.4, 67.23),
                ("UZP-SP-002", 40.550406, 66.589361),
            },
        )
        geojson = scientific_sources_geojson()
        self.assertEqual(geojson["type"], "FeatureCollection")
        self.assertEqual(len(geojson["features"]), 12)
        self.assertEqual(
            sum(feature["geometry"] is not None for feature in geojson["features"]),
            2,
        )

    def test_csv_lipd_and_registry_contracts(self):
        rows = list(csv.DictReader(io.StringIO(scientific_sources_csv())))
        self.assertEqual(len(rows), 12)
        lipd = scientific_sources_lipd()
        self.assertEqual(lipd["LiPDVersion"], "1.3")
        self.assertEqual(len(lipd["paleoData"]), 12)
        self.assertTrue(all(
            item["interpretation"][0]["coefficient"] == "NOT_CALIBRATED"
            for item in lipd["paleoData"]
        ))

    def test_pangaea_period_calculation_fails_closed_when_interval_has_no_rows(self):
        with self.assertRaisesRegex(ValueError, "No Lake Fazilman"):
            calculate_fazilman_period(20000, 10001)

    def test_source_api_routes(self):
        handler = type("Handler", (), {})()
        handler.path = "/api/scientific_sources"
        handler.headers = {}
        handler.request_headers = {}
        handler.command = "GET"
        handler.status = None
        handler.body = io.BytesIO()
        handler.response_headers = {}
        handler.send_response = lambda status: setattr(handler, "status", status)
        handler.send_header = lambda name, value: handler.response_headers.__setitem__(name, value)
        handler.end_headers = lambda: None
        handler.wfile = handler.body
        app_web.UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 200)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(len(payload["points"]), 12)


class ScientificBackupTests(unittest.TestCase):
    def test_backup_script_manifest_helper(self):
        from scripts.scientific_registry_backup import sha256
        source = Path(tempfile.gettempdir()) / "uzpac_backup_test.txt"
        source.write_text("test", encoding="utf-8")
        try:
            digest = sha256(source)
            self.assertEqual(len(digest), 64)
        finally:
            source.unlink(missing_ok=True)

    def test_remote_backup_requires_a_configured_bucket(self):
        from scripts.scientific_registry_backup import main
        with patch.dict(os.environ, {"UZPAC_BACKUP_REQUIRE_REMOTE": "1"}, clear=False):
            os.environ.pop("UZPAC_BACKUP_S3_BUCKET", None)
            with self.assertRaisesRegex(RuntimeError, "UZPAC_BACKUP_S3_BUCKET"):
                main()

    def test_s3_backup_uploads_archive_and_manifest(self):
        from scripts.scientific_registry_backup import create_backup, upload_backup_to_s3

        with tempfile.TemporaryDirectory() as temporary_directory:
            run_dir = create_backup(temporary_directory, "20261215T000000Z")
            calls = []

            def upload_file(filename, bucket, key):
                calls.append((Path(filename).read_bytes(), bucket, key))

            fake_boto3 = SimpleNamespace(
                client=lambda *args, **kwargs: SimpleNamespace(upload_file=upload_file)
            )
            with patch.dict(
                os.environ,
                {
                    "UZPAC_BACKUP_S3_BUCKET": "test-backups",
                    "UZPAC_BACKUP_S3_PREFIX": "uzpac/test",
                },
                clear=False,
            ), patch.dict(sys.modules, {"boto3": fake_boto3}):
                location = upload_backup_to_s3(run_dir, "20261215T000000Z")

            self.assertEqual(
                location,
                "s3://test-backups/uzpac/test/uzpac-scientific-backup-20261215T000000Z.zip",
            )
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1:], (
                "test-backups",
                "uzpac/test/uzpac-scientific-backup-20261215T000000Z.zip",
            ))
            self.assertTrue(calls[0][0].startswith(b"PK"))


if __name__ == "__main__":
    unittest.main()
