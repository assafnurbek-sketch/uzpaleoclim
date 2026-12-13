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

    def test_contracts_do_not_claim_implementation_or_validation(self):
        registry = json.loads((ROOT / "schemas/module-contracts.json").read_text())
        for module in registry["modules"]:
            self.assertEqual(module["implementation_status"], "specification_only")
            self.assertIn("Not yet specified", module["uncertainty"])
            self.assertTrue(module["evidence_required"])
            self.assertTrue(module["validation"])


if __name__ == "__main__":
    unittest.main()
