import json
from functools import partial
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
        self.assertEqual(payload["formula_count"], 48)
        registered = {item["id"] for item in payload["formulas"]}
        self.assertTrue({
            "TR-004", "TR-005", "CAL-005", "VAL-001",
            "VAL-002", "MET-003", "MET-004", "GEO-001",
        }.issubset(registered))

    def test_soil_tree_ring_and_forcing_methods_remain_blocked(self):
        with self.assertRaises(ScientificFormulaBlocked):
            require_scientific_formula_use(["SOIL-001", "TR-001", "TR-002", "FOR-001"])

    def test_unverified_isotope_transfer_is_blocked(self):
        with self.assertRaisesRegex(ScientificFormulaBlocked, "ISO-001=UNVERIFIED"):
            require_scientific_formula_use(["ISO-001"])

    def test_blocker_explains_registry_findings_without_approving_formulas(self):
        formula_ids = [
            "ISO-001", "ISO-003", "ISO-004", "ISO-005", "ISO-006",
            "TR-001", "TR-002", "TR-003", "FOR-001", "TREE-004",
        ]
        with self.assertRaises(ScientificFormulaBlocked) as caught:
            require_scientific_formula_use(formula_ids)

        message = str(caught.exception)
        self.assertIn("ISO-004=UNVERIFIED (Composite proxy weights)", message)
        self.assertIn("ISO-005=NEEDS_SOURCE_AND_CHRONOLOGY_VERIFICATION (Proxy centering and binning)", message)
        self.assertIn("TREE-004=NONCAUSAL_FOR_FORECAST (Centered proxy window)", message)
        self.assertIn("INVALID_PROXY_CONSTRUCTION", message)
        self.assertIn("Future observations", message)
        self.assertIn("scientific gate remains closed", message)
        self.assertNotIn("ISO-004=UNVERIFIED (δ13C)", message)

    def test_scientific_status_alone_does_not_open_the_gate(self):
        payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        record = next(item for item in payload["formulas"] if item["id"] == "ISO-001")
        record["status"] = "SCIENTIFICALLY_VERIFIED"
        with tempfile.TemporaryDirectory() as tmp:
            registry = Path(tmp) / "registry.json"
            registry.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ScientificFormulaBlocked, "ISO-001"):
                require_scientific_formula_use(["ISO-001"], registry_path=registry)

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
                '{"schema_version":"1.1.0","formula_count":2,"formulas":['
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

        site_args = (40.0, 70.0, 300, 400, 10, "test")
        calls = (
            partial(run_query, *site_args),
            partial(run_agro_paleo, *site_args),
            partial(run_feels_like_query, *site_args),
            partial(evaluate_crops, 15.0, 300.0, 10.0, 10.0),
            partial(run_ml_reconstruction, *site_args),
            partial(run_seasonal_paleo, *site_args),
            partial(run_master_analysis, *site_args),
            partial(run_multiproxy, *site_args),
        )
        for call in calls:
            with self.subTest(call=call):
                with self.assertRaises(ScientificFormulaBlocked):
                    call()

    def test_site_comparison_cannot_publish_unverified_reconstruction(self):
        from compare_sites import run_multi_site_comparison

        with self.assertRaises(ScientificFormulaBlocked) as caught:
            run_multi_site_comparison(
                ["uzpac_site_001", "uzpac_site_002"],
                300,
                400,
                10,
            )
        self.assertIn("Scientific reconstruction blocked", str(caught.exception))
        self.assertIn("ISO-001", str(caught.exception))

    def test_api_reports_scientific_gate_as_unavailable_not_internal_error(self):
        from app_web import classify_analysis_exception
        from uzpac.api.errors import ScientificInputUnavailable

        error = classify_analysis_exception(
            ScientificFormulaBlocked("unverified formula blocked")
        )
        self.assertIsInstance(error, ScientificInputUnavailable)
        self.assertEqual(error.status, 422)
        self.assertIn("scientific verification", error.message.casefold())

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
