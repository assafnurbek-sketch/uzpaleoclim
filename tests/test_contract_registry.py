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

    def test_contracts_do_not_claim_implementation_or_validation(self):
        registry = json.loads((ROOT / "schemas/module-contracts.json").read_text())
        for module in registry["modules"]:
            self.assertEqual(module["implementation_status"], "specification_only")
            self.assertIn("Not yet specified", module["uncertainty"])
            self.assertTrue(module["evidence_required"])
            self.assertTrue(module["validation"])


if __name__ == "__main__":
    unittest.main()
