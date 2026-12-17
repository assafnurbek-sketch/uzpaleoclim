import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts import repository_data_store as m


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        for name, value in {"data/raw.csv": "example,1\n", "data/manifest.json": "{}",
                            "app.py": "print(1)\n", "tests/fixture.csv": "a,b\n"}.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Test",
                        "-c", "user.email=test@example.invalid", "commit", "-qm", "test"], check=True)
        self.out = Path(self.temp.name) / "archive"

    def test_roundtrip(self):
        m.build(self.root, self.out)
        candidate = Path(self.temp.name) / "candidate"
        m.simulate(self.root, self.out, candidate)
        self.assertEqual((candidate / "data/raw.csv").read_bytes(),
                         (self.root / "data/raw.csv").read_bytes())
        self.assertEqual(m.classification("data/raw.csv"), "external_candidate")
        self.assertEqual(m.classification("data/manifest.json"), "keep_metadata")

    def test_fail_closed(self):
        m.build(self.root, self.out)
        manifest = json.loads((self.out / "manifest.json").read_text())
        candidate = Path(self.temp.name) / "other"
        shutil.copytree(self.root, candidate)
        (candidate / "data/raw.csv").write_text("different")
        with self.assertRaises(ValueError):
            m.restore(self.out / "research.zip", manifest, candidate)
        self.assertEqual((candidate / "data/raw.csv").read_text(), "different")
        with self.assertRaises(ValueError):
            m.safe_path(candidate, "../outside")
        with (self.out / "research.zip").open("ab") as stream:
            stream.write(b"corruption")
        with self.assertRaises(ValueError):
            m.restore(self.out / "research.zip", manifest, None)
