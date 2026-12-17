"""Contract tests for the separate archaeological passport staging data."""
import csv
import importlib.util
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("passports",ROOT/"scripts/build_archaeological_passports.py")
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
DATA=ROOT/"data/archaeological_passports"

class TestPassports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (DATA/"passports.csv").open(encoding="utf-8") as f:cls.rows=list(csv.DictReader(f))
        with (DATA/"register_candidates.csv").open(encoding="utf-8") as f:cls.candidates=list(csv.DictReader(f))
        cls.summ=json.loads((DATA/"summary.json").read_text())
    def test_all_ids(self):
        self.assertEqual(len(self.rows),220)
        self.assertEqual({x["site_id"] for x in self.rows},{f"uzpac_site_{i:03d}" for i in range(1,221)})
    def test_canonical_points_preserved(self):
        path=ROOT/"data/uzb_archaeological_sites.json"
        if not path.exists():path=ROOT.parent/"pilot/data/uzb_archaeological_sites.json"
        sites={x["site_id"]:x for x in json.loads(path.read_text())}
        for r in self.rows:
            s=sites[r["site_id"]]
            self.assertEqual((float(r["latitude"]),float(r["longitude"]),r["site_name_uz"]),(s["lat"],s["lon"],s["name"]))
    def test_dates(self):
        self.assertEqual(p.century_interval("III — IV asrlar"),(201,400))
        self.assertEqual(p.century_interval("Mil.avv. IV-III asrlar"),(-400,-201))
        self.assertEqual(p.century_interval("mil. avv. III asrdan — mil. XII asrgacha"),(-300,1200))
        for t in ["IV — II asrlar","II — IV, IX — XI asrlar","Bronza davri","Mil.avv. IV — XII asrlar","Aniqlanmagan"]:
            self.assertIsNone(p.century_interval(t))
    def test_no_invented_occupation_bounds(self):
        self.assertTrue(all(not r["occupation_start_ce"] and not r["occupation_end_ce"] for r in self.rows))
    def test_sources(self):
        for r in self.rows:
            if r["official_name_candidate"]:
                self.assertTrue(r["register_source_url"])
                self.assertIn(int(r["register_page"]),range(2,808))
            if r["property_rights"]:self.assertEqual(r["match_status"],"REVIEWED_NAME_CONTEXT")
        self.assertEqual(self.summ["ownership_reviewed"],2)
    def test_conflicts(self):
        d={int(r["legacy_site_id"]):r for r in self.rows}
        for i in (3,14,31,86):self.assertEqual(d[i]["match_status"],"SOURCE_IDENTITY_CONFLICT")
        for i in (6,38):self.assertEqual(d[i]["match_status"],"SHARED_ENTRY_REVIEW")
        self.assertEqual(d[31]["coordinate_comparison_status"],"WITHIN_1KM")
        self.assertEqual(d[13]["coordinate_comparison_status"],"SOURCE_DISCREPANCY_REVIEW")
    def test_summary(self):
        self.assertEqual(sum(self.summ["matches"].values()),220)
        self.assertEqual(len(self.candidates),self.summ["candidate_rows"])
        self.assertEqual(len({r["site_id"] for r in self.candidates}),self.summ["sites_with_register_candidates"])
    def test_haversine(self):
        self.assertAlmostEqual(p.haversine(0,0,0,1),111.195,places=2)
        self.assertEqual(p.haversine(40,70,40,70),0)

if __name__=="__main__":unittest.main()
