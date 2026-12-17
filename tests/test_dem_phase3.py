"""Analytical test fixtures only; never exported as observed data."""
import csv
import json
import hashlib
import sys
import unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from dem_acquire import tiles,identifier,plan,REGIONS
from dem_features import topography,hydrology,horizons,solar

class DEMTests(unittest.TestCase):
    def test_persisted_evidence_contract(self):
        data=ROOT/"data/dem_phase3"
        with (data/"task_status.csv").open() as f: rows=list(csv.DictReader(f))
        self.assertEqual([int(r["task_id"]) for r in rows],list(range(1,48)))
        with (data/"tile_plan.csv").open() as f: plan_rows=list(csv.DictReader(f))
        self.assertEqual(len(plan_rows),1143)
        self.assertEqual(len({r["tile_id"] for r in plan_rows}),1143)
        a=json.loads((data/"axsikent_source_manifest.json").read_text())
        b=json.loads((data/"regional_sample_manifest.json").read_text())
        self.assertEqual(len({r["sha256"] for r in a+b}),8)
        self.assertTrue(all(r["status"]=="VERIFIED_RASTER" and r["raster"]["valid_cells"]>0 for r in a+b))
        for res in (30,90):
            point=json.loads((data/f"axsikent_{res}m.json").read_text())
            self.assertEqual(point["status"],"EXPLORATORY_MODERN_DSM_POINT_NOT_SITE_VALIDATION")
            self.assertIn(point["source_sha256"],{r["sha256"] for r in a})
            self.assertIsNone(point["metrics"]["geomorphons"])
            self.assertEqual(point["site_point"],{"latitude":40.88,"longitude":71.45})
    def test_tile_negative_coordinates(self):
        self.assertEqual(identifier(30,-1,-2),"Copernicus_DSM_COG_10_S01_00_W002_00_DEM")
        self.assertEqual(tiles((70.9,39.9,71.1,40.1)),{(39,70),(39,71),(40,70),(40,71)})
    def test_plan_unique(self):
        rows=plan([{"lat":40.88,"lon":71.45}])
        self.assertEqual(len(rows),len({r["tile_id"] for r in rows}))
        self.assertEqual({r["resolution_m_nominal"] for r in rows},{30,90})
        for name in REGIONS:self.assertTrue(any(name in r["study_envelopes"] for r in rows if r["resolution_m_nominal"]==90))
    def test_planar_east_slope(self):
        z=np.tile(np.arange(21)*3.,(21,1));t=topography(z,30,90)
        self.assertAlmostEqual(t["slope_deg"][10,10],np.degrees(np.arctan(.1)))
        self.assertAlmostEqual(t["aspect_deg"][10,10],270)
        self.assertAlmostEqual(t["laplacian_curvature_m_inv"][10,10],0)
        self.assertAlmostEqual(t["tpi_m"][10,10],0)
        self.assertAlmostEqual(t["riley_tri_m"][10,10],np.sqrt(54))
        self.assertAlmostEqual(t["roughness_m"][10,10],6)
    def test_flat_aspect_undefined(self):
        t=topography(np.zeros((21,21)),30,90)
        self.assertTrue(np.isnan(t["aspect_deg"][10,10]))
        self.assertEqual(t["slope_deg"][10,10],0)
    def test_nodata_not_filled(self):
        z=np.ones((21,21));z[10,10]=np.nan
        t=topography(z,30,90)
        self.assertTrue(np.isnan(t["tpi_m"][10,11]))
        self.assertTrue(np.isnan(t["slope_deg"][10,11]))
        with self.assertRaises(ValueError):hydrology(z,30)
    def test_closed_pit_and_area_conservation(self):
        z=np.full((9,9),10.);z[4,4]=2
        h=hydrology(z,30,1800)
        self.assertEqual(h["depression_fill_depth_m"][4,4],8)
        outlet=h["local_outlet_id"];area=h["upstream_area_m2"]
        oy,ox=np.unravel_index(np.unique(outlet),z.shape)
        self.assertAlmostEqual(area[oy,ox].sum(),z.size*900)
    def test_flow_direction_south(self):
        z=np.tile(np.arange(10,0,-1.)[:,None],(1,10));h=hydrology(z,30)
        self.assertEqual(h["flow_dir_d8"][4,4],4)
        self.assertGreater(h["upstream_area_m2"][7,4],h["upstream_area_m2"][3,4])
        self.assertTrue(h["possible_edge_inflow"][7,4])
    def test_flat_twi_undefined(self):
        h=hydrology(np.ones((9,9)),30)
        self.assertTrue(np.isnan(h["twi"][4,4]))
    def test_horizon_and_solar(self):
        z=np.zeros((21,21));az,angles=horizons(z,30,(10,10),range_m=240,sectors=24)
        self.assertTrue(np.all(angles==0))
        summer=solar(40,23.44,az,angles,0,0,0)
        winter=solar(40,-23.44,az,angles,0,0,0)
        self.assertGreater(summer["potential_visible_sun_hours"],winter["potential_visible_sun_hours"])
        self.assertGreater(summer["potential_direct_MJ_m2_day"],winter["potential_direct_MJ_m2_day"])
        self.assertEqual(winter["terrain_shadow_hours"],0)
        # Uniform horizon obstacle removes visible daylight (fixture only).
        blocked=solar(40,23.44,az,np.full_like(angles,89),0,0,0)
        self.assertEqual(blocked["potential_visible_sun_hours"],0)
    def test_horizon_rejects_missing(self):
        z=np.zeros((21,21));z[9,10]=np.nan
        with self.assertRaises(ValueError):horizons(z,30,(10,10),range_m=240)
if __name__=="__main__":unittest.main()
