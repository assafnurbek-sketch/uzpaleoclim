import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from uzpac.api import drive_read as m


class Response:
    def __init__(self, value=None, payload=b"", status=200):
        self.value, self.payload, self.status_code = value, payload, status
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def json(self):
        return self.value
    def iter_content(self, size):
        yield self.payload


class GoogleReaderTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.reader = m._GoogleReader(self.session, "root_1")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest = Path(self.tmp.name) / "data"

    def test_scoped_path_and_media(self):
        self.session.get.side_effect = [
            Response({"files": [{"id": "sub", "name": "folder", "mimeType": m.FOLDER}]}),
            Response({"files": [{"id": "file1", "name": "a.csv", "mimeType": "text/csv", "size": "3"}]}),
            Response(payload=b"abc"),
        ]
        self.reader.copy_path("folder/a.csv", self.dest, 3, 3)
        self.assertEqual(self.dest.read_bytes(), b"abc")
        self.assertIn("'root_1' in parents", self.session.get.call_args_list[0].kwargs["params"]["q"])
        self.assertEqual(self.session.get.call_args_list[-1].kwargs["params"]["alt"], "media")
        self.assertTrue(all(not call.kwargs["allow_redirects"] for call in self.session.get.call_args_list))

    def test_duplicate_and_shortcut_rejected(self):
        item = {"id": "file", "name": "a.csv", "mimeType": "text/csv", "size": "3"}
        for items in ([item, item], [dict(item, mimeType="application/vnd.google-apps.shortcut")]):
            self.session.get.return_value = Response({"files": items})
            with self.assertRaises(RuntimeError):
                self.reader.copy_path("a.csv", self.dest, 3, 3)
        self.assertFalse(self.dest.exists())

    def test_bounds_and_traversal(self):
        for path in ("../a", "/a", "foo/./a", "foo/'a"):
            with self.assertRaises(RuntimeError):
                self.reader.copy_path(path, self.dest, 3)
        self.session.get.assert_not_called()
        self.session.get.side_effect = [
            Response({"files": [{"id": "file", "name": "a.csv", "mimeType": "text/csv", "size": "3"}]}),
            Response(payload=b"abcd"),
        ]
        with self.assertRaises(RuntimeError):
            self.reader.copy_path("a.csv", self.dest, 3, 3)

    def test_bad_status(self):
        self.session.get.return_value = Response(status=403)
        with self.assertRaises(RuntimeError):
            self.reader.copy_path("a.csv", self.dest, 3, 3)


class SnapshotTests(unittest.TestCase):
    def test_no_partial_output_and_lock_release(self):
        data = b"abc"
        rows = {"one.csv": {"path": m.PREFIX+"one.csv", "bytes": 3,
                            "sha256": hashlib.sha256(data).hexdigest()},
                "two.csv": {"path": m.PREFIX+"two.csv", "bytes": 3,
                            "sha256": hashlib.sha256(data).hexdigest()}}
        from contextlib import contextmanager
        @contextmanager
        def reader():
            def copy(row, dest):
                dest.write_bytes(data if dest.name == "one.csv" else b"bad")
            yield copy
        with patch.object(m, "_records", return_value=rows), patch.object(m, "_reader", reader):
            with self.assertRaises(RuntimeError), m.verified_snapshot(rows):
                self.fail("Partial data escaped")
            with m.verified_snapshot(["one.csv"]) as path:
                self.assertEqual((path/"one.csv").read_bytes(), data)
            self.assertFalse(path.exists())
            with self.assertRaises(KeyError), m.verified_snapshot(["../one.csv"]):
                pass

    def test_denies_invalid_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root/"data/drive_research/sources.json"
            p.parent.mkdir(parents=True)
            row = {"path": m.PREFIX+"one.csv", "bytes": 1, "sha256": "a"*64}
            p.write_text(json.dumps([row,row]))
            with patch.object(m, "ROOT", root), self.assertRaises(RuntimeError):
                m._records()


if __name__ == "__main__":
    unittest.main()
