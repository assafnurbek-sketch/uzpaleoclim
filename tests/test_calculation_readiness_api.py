import unittest

from uzpac.api.calculation_readiness import assess_calculation_readiness


class CalculationReadinessApiTests(unittest.TestCase):
    def test_default_data_analysis_reports_all_48_formulas_without_execution(self):
        result = assess_calculation_readiness({})
        self.assertEqual(result["mode"], "data_analysis")
        self.assertEqual(result["request_scope"]["formula_count"], 48)
        self.assertEqual(len(result["formula_diagnostics"]), 48)
        self.assertEqual(result["request_scope"]["input_verification"], "NOT_PERFORMED")
        self.assertFalse(result["execution_allowed"])
        self.assertFalse(result["ready_to_execute"])
        self.assertEqual(result["execution_integration"], "NOT_CONNECTED")

    def test_exploratory_mode_requires_opt_in_and_formula_allowlist(self):
        result = assess_calculation_readiness({
            "mode": ["exploratory_reconstruction"],
            "formula_ids": ["TR-004"],
        })
        self.assertFalse(result["policy_eligible"])
        self.assertTrue(any("opt-in" in item for item in result["blockers"]))
        self.assertFalse(result["execution_allowed"])

    def test_client_cannot_assert_inputs_verified(self):
        with self.assertRaisesRegex(ValueError, "server-controlled"):
            assess_calculation_readiness({
                "mode": ["data_analysis"],
                "inputs_verified": ["true"],
            })

    def test_invalid_mode_and_duplicate_parameters_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "Unsupported calculation mode"):
            assess_calculation_readiness({"mode": ["invented_mode"]})
        with self.assertRaisesRegex(ValueError, "at most once"):
            assess_calculation_readiness({"mode": ["data_analysis", "scientific_reconstruction"]})

    def test_scientific_mode_is_blocked_without_formula_ids_and_evidence(self):
        result = assess_calculation_readiness({
            "mode": ["scientific_reconstruction"],
        })
        self.assertFalse(result["policy_eligible"])
        self.assertFalse(result["execution_allowed"])
        self.assertTrue(result["blockers"])


if __name__ == "__main__":
    unittest.main()
