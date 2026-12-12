import json
import tempfile
import unittest
from pathlib import Path

from uzpac.science.formula_policy import (
    ScientificUseBlocked,
    load_formula_registry,
    require_scientific_formula_use,
)


class ScientificFormulaPolicyTests(unittest.TestCase):
    def test_registry_loads_and_contains_formula_records(self):
        payload = load_formula_registry()
        self.assertEqual(payload["formula_count"], len(payload["formulas"]))
        self.assertGreaterEqual(payload["formula_count"], 36)

    def test_unverified_isotope_formula_is_blocked(self):
        with self.assertRaisesRegex(ScientificUseBlocked, "ISO-001"):
            require_scientific_formula_use("paleo_query.run_query", ["ISO-001"])

    def test_invalid_proxy_construction_is_blocked(self):
        with self.assertRaisesRegex(ScientificUseBlocked, "ISO-003"):
            require_scientific_formula_use("multi_proxy_paleo_engine.run_multiproxy", ["ISO-003"])

    def test_dimensionally_invalid_hydrology_is_blocked(self):
        with self.assertRaisesRegex(ScientificUseBlocked, "HYD-003"):
            require_scientific_formula_use("integrate_all_external_sources.evaluate_crops", ["HYD-003"])

    def test_unknown_formula_id_fails_closed(self):
        with self.assertRaisesRegex(ScientificUseBlocked, "UNKNOWN-999"):
            require_scientific_formula_use("legacy.engine", ["UNKNOWN-999"])

    def test_missing_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            with self.assertRaises(ScientificUseBlocked):
                load_formula_registry(missing)

    def test_registry_policy_is_not_self_approved(self):
        payload = load_formula_registry()
        for record in payload["formulas"]:
            if record["status"] == "SCIENTIFICALLY_VERIFIED":
                self.assertEqual(
                    record["execution_policy"],
                    "ALLOW_FOR_SCIENTIFIC_RECONSTRUCTION",
                )
            else:
                self.assertNotEqual(
                    record["execution_policy"],
                    "ALLOW_FOR_SCIENTIFIC_RECONSTRUCTION",
                )


if __name__ == "__main__":
    unittest.main()
