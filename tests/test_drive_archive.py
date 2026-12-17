import importlib.util,json,tempfile,unittest,zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("drive_archive",root/"scripts/drive_archive.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class ArchiveTests(unittest.TestCase):
    def test_inventory(self):
        rows=json.loads((root/"data/drive_archive/known_artifacts.json").read_text())
        self.assertEqual(len(rows),9)
        self.assertEqual(len({r["id"] for r in rows}),9)
        for r in rows:
            self.assertRegex(r["sha256"],r"^[a-f0-9]{64}$")
            self.assertGreater(r["bytes"],0)
            self.assertTrue(m.artifact_filename(r).endswith(".zip"))
    def test_hash_and_type(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"test.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr("source.txt","evidence")
            good={"bytes":p.stat().st_size,"sha256":m.sha256(p)}
            self.assertTrue(m.valid_artifact(p,good))
            self.assertFalse(m.valid_artifact(p,{**good,"sha256":"0"*64}))
            self.assertFalse(m.valid_artifact(p,{**good,"bytes":1}))
    def test_reject_unsafe_name(self):
        with self.assertRaises(ValueError):m.artifact_filename({"id":1,"name":"../escape"})
    def test_fixed_commit_ids(self):
        for v in m.BASES.values():self.assertRegex(v,r"^[a-f0-9]{40}$")
if __name__=="__main__":unittest.main()
