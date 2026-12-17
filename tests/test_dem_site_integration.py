import csv,hashlib,json,math,unittest,sys,os
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/"data"/"dem_integration"
sys.path.insert(0,str(ROOT/"scripts"))
from dem_research_access import site_profile
def rows(name):
    with (D/name).open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))

class DemSnapshot(unittest.TestCase):
    def test_hash_manifest(self):
        m=json.loads((D/"manifest.json").read_text())
        self.assertFalse(m["production_climate_adjustment_enabled"])
        for name,meta in m["files"].items():
            self.assertEqual(hashlib.sha256((D/name).read_bytes()).hexdigest(),meta["sha256"])
            self.assertEqual((D/name).stat().st_size,meta["bytes"])
            if "rows" in meta:self.assertEqual(len(rows(name)),meta["rows"])
    def test_canonical_registry(self):
        path=Path(os.environ.get("UZPAC_SITE_REGISTRY",ROOT/"data"/"uzb_archaeological_sites.json"))
        sites=json.loads(path.read_text())
        manifest=json.loads((D/"manifest.json").read_text())
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),manifest["inputs"]["canonical_registry"]["sha256"])
        lookup={r["site_id"]:(r["lat"],r["lon"]) for r in sites}
        for r in rows("terrain_points.csv"):
            if r["kind"]=="site":self.assertEqual((float(r["latitude"]),float(r["longitude"])),lookup[r["point_id"]])
    def test_site_and_station_count(self):
        a=rows("terrain_points.csv")
        self.assertEqual(len(a),626);self.assertEqual(len({(r["point_id"],r["resolution_m"]) for r in a}),626)
        self.assertEqual(Counter(r["kind"] for r in a),{"site":440,"station":186})
        self.assertTrue(all(r["status"]=="COMPLETE" and math.isfinite(float(r["elevation_m"])) for r in a))
    def test_rasters(self):
        a=rows("source_tiles.csv")
        self.assertEqual(Counter(r["resolution_m_nominal"] for r in a),{"30":68,"90":68})
        self.assertTrue(all(r["status"]=="VERIFIED_RASTER" and len(r["sha256"])==64 and int(r["bytes"])>0 for r in a))
        known={r["tile_id"] for r in a}
        for r in rows("terrain_points.csv"):self.assertTrue(set(r["source_tiles"].split(";"))<=known)
    def test_buffers(self):
        for res in (30,90):
            a=rows(f"terrain_buffers_{res}m.csv")
            self.assertEqual(len(a),1565)
            self.assertEqual(len({(r["point_id"],r["radius_m"]) for r in a}),1565)
            self.assertEqual(set(int(r["radius_m"]) for r in a),{500,1000,5000,10000,25000})
            for r in a:
                self.assertEqual(r["status"],"COMPLETE")
                self.assertEqual(r["coverage"],"1.0")
                self.assertEqual(r["cells"],r["valid_cells"])
                self.assertLessEqual(float(r["min_m"]),float(r["mean_m"]))
                self.assertLessEqual(float(r["mean_m"]),float(r["max_m"]))
                self.assertAlmostEqual(float(r["max_m"])-float(r["min_m"]),float(r["relief_m"]),places=3)
    def test_rank_preserved(self):
        a=rows("station_terrain_links.csv");ref=rows("noaa_recommendations_input.csv")
        lookup={(r["site_id"],r["element"],r["prior_rank"]):r["station_id"] for r in a}
        self.assertEqual(len(a),1980);self.assertEqual(len(lookup),1980)
        for r in ref:
            for i,k in enumerate(("primary","reserve_1","reserve_2"),1):self.assertEqual(lookup[(r["site_id"],r["element"],str(i))],r[k])
    def test_review_hold(self):
        a=rows("site_dem_readiness.csv");self.assertEqual(len(a),220)
        self.assertEqual(sum(r["release_gate"]=="COORDINATE_REVIEW" for r in a),47)
        self.assertTrue(all(r["climate_adjustment_status"]=="NOT_VALIDATED" for r in a))
        for r in rows("station_terrain_links.csv"):
            if r["coordinate_status"]=="REVIEW_COORDINATE_BEFORE_DEM":self.assertTrue(all(not v for k,v in r.items() if k.startswith("score_")))
    def test_transects(self):
        a=rows("station_transects.csv")
        self.assertEqual(len(a),930)
        for r in a:
            if r["status"]=="INCOMPLETE_TRANSECT":self.assertFalse(r["max_elevation_m"]);self.assertFalse(r["max_above_endpoint_chord_m"])
            else:self.assertEqual(r["valid_samples"],r["samples"])
    def test_modern_hydro(self):
        self.assertEqual(len(rows("modern_basins.csv")),313)
        self.assertEqual(len(rows("modern_river_distance.csv")),313)
        self.assertEqual(len(rows("local_hydrology.csv")),313)
        self.assertTrue(all(r["status"]=="LOCAL_WINDOW_ONLY" for r in rows("local_hydrology.csv")))
        for r in rows("modern_river_distance.csv"):
            if r["status"]=="MAPPED_MODERN_REACH":self.assertTrue(0<=float(r["distance_m"])<=50000)
    def test_exposure(self):
        a=rows("terrain_exposure.csv")
        self.assertEqual(len(a),313)
        for r in a:
            self.assertEqual(r["status"],"GEOMETRIC_SCREEN_ONLY");self.assertTrue(0<=float(r["sky_view_horizontal_approx"])<=1)
    def test_historical_no_geometry_invention(self):
        a=json.loads((D/"historical_landscape.geojson").read_text())["features"]
        self.assertTrue(a);self.assertTrue(all(r["geometry"] is None for r in a))
        self.assertEqual(len(a),len(rows("historical_landscape.csv")))
    def test_not_independent_validation(self):
        d=json.loads((D/"diagnostics.json").read_text())
        self.assertEqual(d["independent_accuracy_validation"],"NOT_VALIDATED")
        self.assertEqual(d["30m_minus_90m_same_product"]["site"]["n"],220)
    def test_task_ledger(self):
        a=rows("task_status.csv")
        self.assertEqual([int(r["task_id"]) for r in a],list(range(48,99)))
        self.assertEqual(a[-1]["status"],"NOT_RUN_AUTHORIZATION")
    def test_reader(self):
        r=site_profile("uzpac_site_001",D)
        self.assertFalse(r["climate_adjustment_enabled"])
        self.assertEqual(len(r["records"]["terrain_points.csv"]),2)
        with self.assertRaises(KeyError):site_profile("uzpac_site_999",D)
if __name__=="__main__":unittest.main()
