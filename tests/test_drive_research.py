import importlib.util,json,unittest,tempfile
from pathlib import Path
spec=importlib.util.spec_from_file_location('drive_research',Path(__file__).resolve().parents[1]/'scripts/drive_research.py')
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class ResearchTests(unittest.TestCase):
    def test_inventory(self):
        rows=m.sources()
        self.assertEqual(sum(r['path'].endswith('.tif') for r in rows),140)
        self.assertEqual(sum('metadata' in r for r in rows),140)
    def test_reject_unsafe(self):
        r=m.sources()[0]
        for edit in ({'url':'https://example.org/a'},{'path':'../a'},{'path':'/a'},{'sha256':'bad'}):
            with self.assertRaises(ValueError): m.validate({**r,**edit})
    def test_original_metadata(self):
        tiles=json.loads((m.INDEX/'tiles.json').read_text())
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'meta'
            for r in m.sources():
                if 'metadata' in r:
                    p.write_text(json.dumps(tiles[r['metadata']],indent=2))
                    m.require_match(p,r)
                    p.write_bytes(b'X'*r['bytes'])
                    with self.assertRaises(ValueError):m.require_match(p,r)
