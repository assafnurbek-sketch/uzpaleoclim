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

    def test_tonnelnaya_proxy_panel_renders_four_interpretation_directions(self):
        start = APP_SOURCE.index("function renderSpeleothemProxySummary(")
        end = APP_SOURCE.index("\nasync function analyzeSpeleothemProxyEvidence(", start)
        renderer = APP_SOURCE[start:end]
        for direction in (
            "MOISTURE_SOURCE_AND_ATMOSPHERIC_CIRCULATION",
            "EFFECTIVE_MOISTURE_CONDITIONS",
            "HYDROLOGICAL_VARIABILITY",
            "CLIMATE_EVENTS_AND_CHRONOLOGY",
        ):
            self.assertIn(direction, renderer)
        self.assertIn("interpretation_directions", renderer)
        self.assertIn("Not yet ingested", renderer)
        self.assertIn("Temperature (°C) and precipitation (mm) transfers remain disabled", renderer)

    def test_tonnelnaya_proxy_panel_renders_four_interpretation_directions(self):
        start = APP_SOURCE.index("function renderSpeleothemProxySummary(")
        end = APP_SOURCE.index("\\nasync function analyzeSpeleothemProxyEvidence(", start)
        renderer = APP_SOURCE[start:end]
        for direction in (
            "MOISTURE_SOURCE_AND_ATMOSPHERIC_CIRCULATION",
            "EFFECTIVE_MOISTURE_CONDITIONS",
            "HYDROLOGICAL_VARIABILITY",
            "CLIMATE_EVENTS_AND_CHRONOLOGY",
        ):
            self.assertIn(direction, renderer)
        self.assertIn("interpretation_directions", renderer)
        self.assertIn("Not yet ingested", renderer)
        self.assertIn("Temperature (°C) and precipitation (mm) transfers remain disabled", renderer)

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


    def test_dataset_and_formula_tables_are_collapsed_by_default(self):
        self.assertIn('dataset-inventory-accordion', APP_SOURCE)
        self.assertIn('formula-diagnostics-accordion', APP_SOURCE)
        self.assertIn('formula-diagnostics-scroll', APP_SOURCE)

    def test_formula_id_and_permission_columns_remain_readable(self):
        self.assertIn('data-field="id"]{width:78px;min-width:78px;white-space:nowrap;word-break:keep-all', APP_SOURCE)
        self.assertIn('data-field="permission"]{width:150px;min-width:150px;white-space:nowrap;word-break:keep-all', APP_SOURCE)

    def test_local_analysis_uses_compact_three_line_summary(self):
        start = APP_SOURCE.index("function runFreeAiBot()")
        end = APP_SOURCE.index('window.addEventListener("DOMContentLoaded"', start)
        summary = APP_SOURCE[start:end]
        self.assertIn("Available output:", summary)
        self.assertIn("independently validated paleoclimate reconstruction", summary)
        self.assertNotIn("seasonalTempHtml", summary)
        self.assertNotIn("Google Scholar", summary)

    def test_oasis_comparison_has_synced_bce_ce_period_controls(self):
        self.assertIn('id="cmpClimateStart"', APP_SOURCE)
        self.assertIn('id="cmpClimateStartEra"', APP_SOURCE)
        self.assertIn('id="cmpClimateEnd"', APP_SOURCE)
        self.assertIn('id="cmpClimateEndEra"', APP_SOURCE)
        self.assertIn("function syncOasisPeriodToMain()", APP_SOURCE)
        self.assertIn("syncOasisPeriodToMain();", APP_SOURCE)
        self.assertIn('class="site-classification-card"', APP_SOURCE)

    def test_global_nav_and_hero_describe_current_research_status(self):
        self.assertIn('class="uzp-global-navbar"', APP_SOURCE)
        self.assertIn('id="btnLangUz"', APP_SOURCE)
        self.assertIn("independently validated past temperature and precipitation reconstructions are not yet provided", APP_SOURCE)

    def test_scientific_typography_cleanup_is_display_only(self):
        self.assertIn('id="uzpScientificTypography"', APP_SOURCE)
        self.assertIn('δ¹⁸O', APP_SOURCE)
        self.assertIn('δ¹³C', APP_SOURCE)
        self.assertIn('‰', APP_SOURCE)
        self.assertIn('BETA', APP_SOURCE)
        self.assertIn('2σ', APP_SOURCE)


if __name__ == "__main__":
    unittest.main()
