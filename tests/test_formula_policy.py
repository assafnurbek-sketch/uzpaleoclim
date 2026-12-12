import json
import tempfile
import unittest
from pathlib import Path

from uzpac.science.formula_policy import (
    ScientificFormulaBlocked,
    require_scientific_formula_use,
)


class ScientificFormulaPolicyTests(unittest.TestCase):
    def test_unverified_isotope_transfer_is_blocked(self):
        with self.assertRaisesRegex(ScientificFormulaBlocked, "ISO-001=UNVERIFIED"):
            require_scientific_formula_use(["ISO-001"])

    def test_exploratory_formula_is_not_approved_for_reconstruction(self):
        with self.assertRaisesRegex(ScientificFormulaBlocked, "AGRO-002"):
            require_scientific_formula_use(["AGRO-002"])

    def test_validation_only_metric_is_not_a_reconstruction_equation(self):
        with self.assertRaisesRegex(ScientificFormulaBlocked, "MET-001"):
            require_scientific_formula_use(["MET-001"])

    def test_unregistered_formula_fails_closed(self):
        with self.assertRaisesRegex(ScientificFormulaBlocked, "NOT-IN-REGISTRY=UNREGISTERED"):
            require_scientific_formula_use(["NOT-IN-REGISTRY"])

    def test_missing_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            with self.assertRaisesRegex(ScientificFormulaBlocked, "registry unavailable"):
                require_scientific_formula_use(["ISO-001"], registry_path=missing)

    def test_empty_formula_list_fails_closed(self):
        with self.assertRaisesRegex(ScientificFormulaBlocked, "IDs must be explicitly supplied"):
            require_scientific_formula_use([])


if __name__ == "__main__":
    unittest.main()
