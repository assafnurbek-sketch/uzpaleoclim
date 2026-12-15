"""Regression contracts for the scientific results presentation layer."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
APP_SOURCE = (ROOT / "app_web.py").read_text(encoding="utf-8")


class ScientificReportingUIContracts(unittest.TestCase):
    def test_site_report_does_not_mix_independent_cave_archive(self):
        start = APP_SOURCE.index("function renderDataAnalysisReport(")
        end = APP_SOURCE.index("\nfunction renderOasisEvidenceReport(", start)
        report = APP_SOURCE[start:end]
        self.assertIn("Datasetlar jadvali", report)
        self.assertIn("G‘or izotop arxivi", report)
        self.assertNotIn("speleothem_proxy_evidence", report)

    def test_main_analysis_does_not_automatically_render_proxy_archive(self):
        start = APP_SOURCE.index("async function runAll()")
        end = APP_SOURCE.index("\nfunction ", start)
        run_all = APP_SOURCE[start:end]
        self.assertIn("renderDataAnalysisReport(data);", run_all)
        self.assertNotIn("renderSpeleothemProxySummary(data.speleothem_proxy_evidence", run_all)

    def test_proxy_plots_are_built_from_dated_source_records(self):
        start = APP_SOURCE.index("function renderSpeleothemProxySummary(")
        end = APP_SOURCE.index("\nasync function analyzeSpeleothemProxyEvidence(", start)
        renderer = APP_SOURCE[start:end]
        self.assertIn("data.records", renderer)
        self.assertIn("measurement_value", renderer)
        self.assertIn("year_astronomical", renderer)
        self.assertIn("Observed-value histogram", renderer)

    def test_oasis_report_is_a_readiness_matrix_not_a_numeric_ranking(self):
        start = APP_SOURCE.index("function renderOasisEvidenceReport(")
        end = APP_SOURCE.index("\nasync function runExploratoryCalculation(", start)
        report = APP_SOURCE[start:end]
        self.assertIn("Hududlar bo‘yicha tayyorlik matritsasi", report)
        self.assertIn("Sonli iqlim reytingi bloklangan", report)
        self.assertIn("Source catalogue and links", report)
        self.assertIn("historical_map_catalog", report)

    def test_scientific_audit_leads_with_interpreted_findings(self):
        start = APP_SOURCE.index("async function runScientificStatusAudit(")
        end = APP_SOURCE.index("\nasync function runRegionalProxyCalculation(", start)
        audit = APP_SOURCE[start:end]
        self.assertIn("Auditning asosiy xulosalari", audit)
        self.assertIn("Tasdiqlangan kalibrlash modeli yo‘q", audit)
        self.assertIn("JSON.stringify", audit)  # Detailed technical appendix remains available.


if __name__ == "__main__":
    unittest.main()
