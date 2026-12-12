import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from uzpac.science.formula_policy import (
    REGISTRY_PATH,
    ScientificFormulaBlocked,
    require_scientific_formula_use,
)


class ScientificFormulaPolicyTests(unittest.TestCase):
    def test_registry_includes_phase3_phase4_methods(self):
        payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        self.assertEqual(payload["formula_count"], 44)
        registered = {item["id"] for item in payload["formulas"]}
        self.assertTrue({
            "TR-004", "TR-005", "CAL-005", "VAL-001",
            "VAL-002", "MET-003", "MET-004", "GEO-001",
        }.issubset(registered))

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

    def test_invalid_registry_schema_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = Path(tmp) / "registry.json"
            registry.write_text(
                '{"schema_version":"0.0.0","formula_count":1,"formulas":[{"id":"ISO-001","status":"SCIENTIFICALLY_VERIFIED"}]}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ScientificFormulaBlocked, "schema or formula count is invalid"):
                require_scientific_formula_use(["ISO-001"], registry_path=registry)

    def test_duplicate_registry_ids_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = Path(tmp) / "registry.json"
            registry.write_text(
                '{"schema_version":"1.0.0","formula_count":2,"formulas":['
                '{"id":"ISO-001","status":"UNVERIFIED"},'
                '{"id":"ISO-001","status":"SCIENTIFICALLY_VERIFIED"}]}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ScientificFormulaBlocked, "duplicate formula ID"):
                require_scientific_formula_use(["ISO-001"], registry_path=registry)

    def test_empty_formula_list_fails_closed(self):
        with self.assertRaisesRegex(ScientificFormulaBlocked, "IDs must be explicitly supplied"):
            require_scientific_formula_use([])

    
    def test_public_legacy_reconstruction_entrypoints_fail_closed(self):
        from paleo_query import run_query
        from paleo_agro_system import run_agro_paleo
        from paleo_feels_like_system import run_feels_like_query
        from integrate_all_external_sources import evaluate_crops
        from ml_paleo_ensemble import run_ml_reconstruction
        from seasonal_paleo import run_seasonal_paleo
        from paleo_master_cli import run_master_analysis
        from multi_proxy_paleo_engine import run_multiproxy

        calls = (
            lambda: run_query(40.0, 70.0, 300, 400, 10, "test"),
            lambda: run_agro_paleo(40.0, 70.0, 300, 400, 10, "test"),
            lambda: run_feels_like_query(40.0, 70.0, 300, 400, 10, "test"),
            lambda: evaluate_crops(15.0, 300.0, 10.0, 10.0),
            lambda: run_ml_reconstruction(40.0, 70.0, 300, 400, 10, "test"),
            lambda: run_seasonal_paleo(40.0, 70.0, 300, 400, 10, "test"),
            lambda: run_master_analysis(40.0, 70.0, 300, 400, 10, "test"),
            lambda: run_multiproxy(40.0, 70.0, 300, 400, 10, "test"),
        )
        for call in calls:
            with self.subTest(call=call):
                with self.assertRaises(ScientificFormulaBlocked):
                    call()

    def test_api_reports_scientific_gate_as_unavailable_not_internal_error(self):
        from app_web import classify_analysis_exception
        from uzpac.api.errors import ScientificInputUnavailable

        error = classify_analysis_exception(
            ScientificFormulaBlocked("unverified formula blocked")
        )
        self.assertIsInstance(error, ScientificInputUnavailable)
        self.assertEqual(error.status, 422)
        self.assertIn("scientific verification", error.message)

    def test_importing_external_sources_does_not_write_cache(self):
        repo_root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["PYTHONPATH"] = str(repo_root)
            subprocess.run(
                [sys.executable, "-c", "import integrate_all_external_sources"],
                cwd=tmp,
                env=env,
                check=True,
                capture_output=True,
                text=True,
            )
            generated = Path(tmp) / "data" / "integrated_external_proxies.json"
            self.assertFalse(generated.exists())


if __name__ == "__main__":
    unittest.main()
