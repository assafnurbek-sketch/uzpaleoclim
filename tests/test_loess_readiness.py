"""Static regression checks for the staged loess data."""
import csv,gzip,hashlib,json,unittest,zipfile
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'data/external_sources/loess2025'
def rows(name):
    with (gzip.open(P/name,'rt',encoding='utf-8') if name.endswith('.gz') else (P/name).open(encoding='utf-8')) as f:
        return list(csv.DictReader(f))
class LoessTest(unittest.TestCase):
    def test_raw(self):
        m=json.loads((P/'manifest.json').read_text())
        self.assertEqual(len(m['files']),6)
        for f in m['files']:
            with zipfile.ZipFile(P/'raw'/(f['file']+'.zip')) as z:
                self.assertIsNone(z.testzip())
                b=z.read(f['file']);self.assertEqual(len(b),f['bytes']);self.assertEqual(hashlib.sha256(b).hexdigest(),f['sha256'])
    def test_coordinates(self):
        g,c=rows('gis_inventory.csv'),rows('chronology_inventory.csv')
        self.assertEqual(len(g),63);self.assertEqual(len(c),63)
        self.assertTrue(all(x['chronology_matches'] or x['proxy_matches'] for x in g))
        self.assertTrue(all(x['gis_matches'] for x in c))
        self.assertEqual(sum(not x['chronology_matches'] for x in g),6)
        self.assertEqual(len({(x['lat'],x['lon']) for x in c}),56)
    def test_distances(self):
        d=rows('site_distances.csv.gz');self.assertEqual(len(d),13860)
        ids=Counter(r['site_id'] for r in d)
        self.assertEqual(len(ids),220);self.assertEqual(set(ids.values()),{63})
        self.assertEqual(len({(r['site_id'],r['gis_id']) for r in d}),13860)
        self.assertEqual(sum(r['rank']=='1' and float(r['distance_km'])<=50 for r in d),80)
        self.assertEqual(sum(r['rank']=='1' and float(r['distance_km'])<=100 for r in d),165)
        self.assertTrue(all(r['status']=='DISTANCE_ONLY_NOT_CLIMATE_TRANSFER' for r in d))
    def test_candidate(self):
        x=rows('candidate_proxy_series.csv');self.assertEqual(len(x),2572)
        self.assertEqual(set(r['profile'] for r in x),{'KA','AQ16'})
        self.assertEqual(len({(r['profile'],r['row'],r['value_column']) for r in x}),len(x))
        self.assertTrue(all(r['status']=='DESCRIPTIVE_SOURCE_AGE_REFERENCE_NOT_VERIFIED' for r in x))
        age=rows('karasu_age_depth.csv');self.assertEqual(len(age),123)
        self.assertEqual(sum(not r['linear_age_ka'] for r in age),13)
        self.assertTrue(all(not r['difference_ka'] for r in age if r['status']=='OUTSIDE_DATE_RANGE'))
        self.assertAlmostEqual(max(abs(float(r['difference_ka'])) for r in age if r['difference_ka']),.687)
