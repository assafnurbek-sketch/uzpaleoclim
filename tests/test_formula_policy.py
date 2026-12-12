import json
import tempfile
import unittest
from pathlib import Path

from uzpac.science.formula_policy import (
    ScientificUseBlocked,
    load_formula_registry,
    require_scientific_formula_use,
)

ROOT = Path(__file__).resolve().parents[1]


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

    def test_explicitly_approved_formula_is_allowed(self):
        approved = {
            "formulas": [{
                "id": "TEST-APPROVED",
                "status": "SCIENTIFICALLY_VERIFIED",
                "execution_policy": "ALLOW_FOR_SCIENTIFIC_RECONSTRUCTION",
            }]
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            path.write_text(json.dumps(approved), encoding="utf-8")
            require_scientific_formula_use(
                "test.approved_entrypoint", ["TEST-APPROVED"], registry_path=path
            )

    def test_critical_entrypoints_call_runtime_policy(self):
        expected = {
            "paleo_query.py": "run_query",
            "paleo_feels_like_system.py": "run_feels_like_query",
            "paleo_agro_system.py": "run_agro_paleo",
            "paleo_master_cli.py": "run_master_analysis",
            "multi_proxy_paleo_engine.py": "run_multiproxy",
            "seasonal_paleo.py": "run_seasonal_paleo",
            "ghg_primap_module.py": "apply_ghg_to_220_sites",
            "core_calibration_220.py": "run_220_calibration",
            "build_and_calibrate_220.py": "run_full_220",
            "calibrate_and_export.py": "load_and_fit",
            "ghg_multi_gas_model.py": "fit_multigas_model",
            "integrate_all_external_sources.py": "evaluate_crops",
            "agro_ghg_220.py": "run_agro_ghg_220",
            "ml_paleo_ensemble.py": "run_ml_reconstruction",
        }
        for filename, function_name in expected.items():
            source = (ROOT / filename).read_text(encoding="utf-8")
            function_start = source.find(f"def {function_name}(")
            self.assertGreaterEqual(function_start, 0, filename)
            function_body = source[function_start: function_start + 1200]
            self.assertIn("require_scientific_formula_use", function_body, filename)

    def test_legacy_standalone_scripts_are_blocked_before_calculation(self):
        expected = [
            "reconstruct_historical_era.py",
            "site_paleo_analyzer.py",
            "uz_paleo_forecast.py",
            "multi_step_forecast.py",
            "predict_baseline.py",
            "scenario_hist_forecast.py",
            "scenarios_baseline.py",
            "train_co2_ssp_model.py",
            "build_dual_ssp_dashboard.py",
            "build_final_dashboard.py",
            "build_holocene_composite.py",
            "calibrate_uzb_meteo.py",
        ]
        for filename in expected:
            source = (ROOT / filename).read_text(encoding="utf-8")
            self.assertIn("require_scientific_formula_use", source, filename)


if __name__ == "__main__":
    unittest.main()
