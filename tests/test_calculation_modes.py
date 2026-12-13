import json
import tempfile
import unittest
from pathlib import Path

from uzpac.science.calculation_modes import (
    CalculationModeError,
    assess_calculation_mode,
)


class CalculationModeTests(unittest.TestCase):
    def test_registry_defines_three_modes_for_all_48_formulas(self):
        from uzpac.science.formula_policy import REGISTRY_PATH

        payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        self.assertEqual(payload["formula_count"], 48)
        self.assertEqual(
            set(payload["calculation_modes"]),
            {"data_analysis", "exploratory_reconstruction", "scientific_reconstruction"},
        )
        self.assertTrue(
            all(
                set(item["mode_permissions"]) == set(payload["calculation_modes"])
                for item in payload["formulas"]
            )
        )

    def test_data_analysis_is_diagnostic_and_never_a_reconstruction(self):
        result = assess_calculation_mode("data_analysis", ["ISO-001", "TR-004"], inputs_verified=True)
        self.assertTrue(result["policy_eligible"])
        self.assertTrue(result["readiness_checks_complete"])
        self.assertFalse(result["execution_allowed"])
        self.assertFalse(result["reconstruction_claims_allowed"])
        self.assertEqual(result["formula_execution"], "DISABLED")
        self.assertEqual(result["label"], "DATA_ANALYSIS")

    def test_exploratory_requires_explicit_opt_in(self):
        result = assess_calculation_mode(
            "exploratory_reconstruction", ["TR-004"], inputs_verified=True
        )
        self.assertFalse(result["policy_eligible"])
        self.assertFalse(result["execution_allowed"])
        self.assertTrue(any("opt-in" in item for item in result["blockers"]))

    def test_allowed_exploratory_formula_is_still_labeled_unvalidated(self):
        result = assess_calculation_mode(
            "exploratory_reconstruction",
            ["TR-004"],
            explicit_opt_in=True,
            inputs_verified=True,
        )
        self.assertTrue(result["policy_eligible"])
        self.assertTrue(result["readiness_checks_complete"])
        self.assertFalse(result["execution_allowed"])
        self.assertEqual(result["execution_integration"], "NOT_CONNECTED")
        self.assertEqual(result["label"], "EXPLORATORY_NOT_VALIDATED")
        self.assertFalse(result["reconstruction_claims_allowed"])
        self.assertEqual(result["scientific_status"], "NOT_SCIENTIFICALLY_VALIDATED")

    def test_blocked_formula_prevents_exploratory_execution(self):
        result = assess_calculation_mode(
            "exploratory_reconstruction",
            ["TR-004", "ISO-001"],
            explicit_opt_in=True,
            inputs_verified=True,
        )
        self.assertFalse(result["policy_eligible"])
        self.assertFalse(result["execution_allowed"])
        self.assertTrue(any("ISO-001" in item for item in result["blockers"]))

    def test_scientific_reconstruction_stays_closed_for_current_registry(self):
        result = assess_calculation_mode(
            "scientific_reconstruction", ["ISO-001"], inputs_verified=True
        )
        self.assertFalse(result["policy_eligible"])
        self.assertFalse(result["execution_allowed"])
        self.assertFalse(result["reconstruction_claims_allowed"])

    def test_unknown_formula_fails_closed(self):
        result = assess_calculation_mode("data_analysis", ["UNKNOWN-999"], inputs_verified=True)
        self.assertFalse(result["policy_eligible"])
        self.assertFalse(result["execution_allowed"])
        self.assertTrue(any("not registered" in item for item in result["blockers"]))

    def test_inputs_must_be_verified_before_any_mode_executes(self):
        result = assess_calculation_mode(
            "exploratory_reconstruction", ["TR-004"], explicit_opt_in=True
        )
        self.assertTrue(result["policy_eligible"])
        self.assertFalse(result["readiness_checks_complete"])
        self.assertFalse(result["ready_to_execute"])
        self.assertFalse(result["execution_allowed"])

    def test_boolean_flags_reject_string_values(self):
        with self.assertRaisesRegex(CalculationModeError, "must be boolean"):
            assess_calculation_mode(
                "exploratory_reconstruction",
                ["TR-004"],
                explicit_opt_in="false",
            )

    def test_invalid_registry_version_fails_closed(self):
        from uzpac.science.formula_policy import REGISTRY_PATH

        payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        payload["schema_version"] = "0.0.0"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(CalculationModeError, "schema or formula count"):
                assess_calculation_mode("data_analysis", registry_path=path)


if __name__ == "__main__":
    unittest.main()
