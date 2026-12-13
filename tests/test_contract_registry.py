import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ModuleContractRegistryTests(unittest.TestCase):
    def test_exactly_fifteen_modules_are_declared_once(self):
        registry = json.loads((ROOT / "schemas/module-contracts.json").read_text())
        modules = registry["modules"]
        self.assertEqual(len(modules), 15)
        self.assertEqual({m["module_id"] for m in modules}, {f"M{i:02d}" for i in range(1, 16)})

    def test_historical_hydrology_registry_preserves_source_specific_evidence(self):
        registry = json.loads((ROOT / "data/historical_hydrology_registry.json").read_text())
        self.assertGreaterEqual(len(registry["records"]), 5)
        ids = {record["evidence_id"] for record in registry["records"]}
        self.assertIn("ARAL-HOLOCENE-KRIVONOGOV-2010", ids)
        self.assertIn("OTRAR-ARYS-HYDROMORPHIC-2020", ids)
        self.assertIn("SAMARKAND-ZERAVSHAN-IRRIGATION-2012", ids)
        for record in registry["records"]:
            self.assertTrue(record["source"]["doi"])
            self.assertTrue(record["limitations"])
        aral = [r for r in registry["records"] if r["basin"] == "Aral Sea"]
        self.assertGreaterEqual(len(aral), 3)
        self.assertTrue(registry["evidence_policy"]["conflicting_published_reconstructions_must_remain_separate"])
        self.assertTrue(registry["evidence_policy"]["no_interpolation_between_discrete_events"])

    def test_amudarya_syrdarya_spatial_inventory_preserves_geometry_and_chronology_limits(self):
        import json

        spatial = json.loads((ROOT / "data/amudarya_syrdarya_spatial_inventory.json").read_text())
        geojson = json.loads((ROOT / "data/amudarya_syrdarya_dated_sample_sites.geojson").read_text())
        self.assertGreaterEqual(len(spatial["map_sources"]), 5)
        self.assertGreaterEqual(len(spatial["channel_corridors"]), 5)
        self.assertEqual(geojson["type"], "FeatureCollection")
        self.assertEqual(len(geojson["features"]), 8)
        self.assertTrue(all(feature["geometry"]["type"] == "Point" for feature in geojson["features"]))
        self.assertTrue(all(feature["properties"]["coordinate_accuracy"] == "NOT_REPORTED" for feature in geojson["features"]))
        rejected = [feature for feature in geojson["features"] if feature["properties"]["chronology_status"] == "REJECTED_BY_SOURCE"]
        self.assertEqual(len(rejected), 2)
        self.assertTrue(all(feature["properties"]["calibrated_age_bp"] is None for feature in rejected))
        self.assertTrue(all(corridor["geometry_status"] == "REFERENCE_MAP_ONLY_NOT_DIGITIZED" for corridor in spatial["channel_corridors"]))
        for feature in geojson["features"]:
            lon, lat = feature["geometry"]["coordinates"]
            self.assertGreaterEqual(lon, -180)
            self.assertLessEqual(lon, 180)
            self.assertGreaterEqual(lat, -90)
            self.assertLessEqual(lat, 90)

    def test_contracts_do_not_claim_implementation_or_validation(self):
        registry = json.loads((ROOT / "schemas/module-contracts.json").read_text())
        for module in registry["modules"]:
            self.assertEqual(module["implementation_status"], "specification_only")
            self.assertIn("Not yet specified", module["uncertainty"])
            self.assertTrue(module["evidence_required"])
            self.assertTrue(module["validation"])


if __name__ == "__main__":
    unittest.main()
