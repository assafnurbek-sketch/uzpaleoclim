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
    def test_admin_and_disposition(self):
        with (DATA/"administrative_point_screen.csv").open(encoding="utf-8") as f:screen=list(csv.DictReader(f))
        self.assertEqual(len(screen),220)
        self.assertEqual(len({x["site_id"] for x in screen}),220)
        by_id={x["site_id"]:x for x in screen}
        for r in self.rows:
            a=by_id[r["site_id"]]
            self.assertEqual((r["latitude"],r["longitude"]),(a["latitude"],a["longitude"]))
            self.assertEqual(r["point_region_status"],a["region_screen_status"])
            self.assertEqual(r["point_district_status"],a["district_screen_status"])
            if r["match_status"] in {"SHARED_ENTRY_REVIEW","COMPLEX_COMPONENT_REVIEW","SOURCE_IDENTITY_CONFLICT"} or a["region_screen_status"]!="SINGLE_INTERIOR":
                self.assertEqual(r["microclimate_use"],"REVIEW_COORDINATE_BEFORE_DEM")
            if r["microclimate_use"]=="REFERENCE_CONCORDANT_SCREEN_ONLY":
                self.assertEqual(r["coordinate_comparison_status"],"WITHIN_1KM")
        self.assertEqual(sum(self.summ["dem_dispositions"].values()),220)
        self.assertEqual(self.summ["production_identity_validation"],"NOT_COMPLETE")
    def test_apostrophe_normalization(self):
        self.assertEqual(p.norm("Boyovutʼ"),p.norm("Boyovut'"))
        self.assertEqual(p.norm("Chigʻatoy"),p.norm("Chig‘atoy"))
    def test_geometry_holes_and_border(self):
        spec=importlib.util.spec_from_file_location("admin",ROOT/"scripts/screen_archaeological_admin.py")
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        outer=[[0,0],[2,0],[2,2],[0,2],[0,0]]
        hole=[[.8,.8],[1.2,.8],[1.2,1.2],[.8,1.2],[.8,.8]]
        f={"properties":{"n":"A"},"geometry":{"type":"Polygon","coordinates":[outer,hole]}}
        self.assertEqual(mod.memberships((.5,.5),[f],"n")[:2],("A","SINGLE_INTERIOR"))
        self.assertEqual(mod.memberships((1,1),[f],"n")[:2],("","OUTSIDE_POLYGONS"))
        self.assertEqual(mod.memberships((.001,.5),[f],"n")[1],"BORDER_REVIEW")
        self.assertEqual(mod.memberships((.5,.5),[f,{**f,"properties":{"n":"B"}}],"n")[1],"OVERLAP_REVIEW")
    def test_haversine(self):
        self.assertAlmostEqual(p.haversine(0,0,0,1),111.195,places=2)
        self.assertEqual(p.haversine(40,70,40,70),0)

if __name__=="__main__":unittest.main()
