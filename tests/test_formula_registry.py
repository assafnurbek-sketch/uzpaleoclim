import unittest

from scripts.validate_formula_registry import validate_registry


class FormulaRegistryTests(unittest.TestCase):
    def test_formula_registry_is_structurally_valid(self):
        self.assertEqual(validate_registry(), [])

    def test_registry_records_critical_unverified_formula_families(self):
        import json
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "data" / "formula_registry.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        records = {item["id"]: item for item in payload["formulas"]}
        for formula_id in ("ISO-001", "ISO-003", "TR-002", "HYD-002", "CAL-001", "GHG-003"):
            self.assertIn(formula_id, records)
        self.assertEqual(records["ISO-003"]["status"], "INVALID_PROXY_CONSTRUCTION")
        self.assertEqual(records["HYD-002"]["status"], "INVALID_DIMENSIONAL_COMBINATION")

    def test_every_formula_has_explicit_case2_evidence_requirements(self):
        import json
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "data" / "formula_registry.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["formula_count"], 48)
        for formula in payload["formulas"]:
            with self.subTest(formula=formula["id"]):
                self.assertGreaterEqual(len(formula["case2_requirements"]), 2)
                self.assertEqual(
                    formula["case2_gate"],
                    "PENDING_EVIDENCE_AND_INDEPENDENT_REVIEW",
                )

    def test_formula_inventory_note_matches_registered_count(self):
        import json
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "data" / "formula_registry.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertIn(f"total {payload['formula_count']}", payload["policy"]["formula_inventory_note"])
        self.assertEqual(
            payload["policy"]["phase2_formula_method_families"]
            + payload["policy"]["phase3_phase4_method_extensions"]
            + payload["policy"]["later_method_extensions"],
            payload["formula_count"],
        )

    def test_no_formula_is_claimed_as_fully_scientifically_verified(self):
        import json
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "data" / "formula_registry.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        for formula in payload["formulas"]:
            self.assertNotEqual(formula["status"], "SCIENTIFICALLY_VERIFIED")


if __name__ == "__main__":
    unittest.main()
