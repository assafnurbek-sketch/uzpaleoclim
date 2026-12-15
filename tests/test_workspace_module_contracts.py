"""UI contracts for independently navigable analysis workspaces."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "app_web.py").read_text(encoding="utf-8")
WORKSPACE_JS = (ROOT / "frontend" / "uzpac_workspace.js").read_text(encoding="utf-8")


class WorkspaceModuleContracts(unittest.TestCase):
    def test_analysis_routes_keep_only_module_relevant_panels(self):
        start = APP.index("const selectors = {", APP.index("function ensureWorkspaceModuleHeader"))
        end = APP.index("};", start)
        selectors = APP[start:end]
        for selector in (
            "#runBtn",
            "#uzpaleoclim-map-card",
            "#speleothemProxyExportControls",
            "#cmpRegionFilter",
            "#scientificStatusAuditCard",
            "#allResultsExportCard",
        ):
            self.assertIn(selector, selectors)

    def test_map_is_a_separate_module_and_part_of_site_analysis(self):
        start = APP.index("const selectors = {", APP.index("function ensureWorkspaceModuleHeader"))
        end = APP.index("};", start)
        selectors = APP[start:end]
        self.assertIn('analysis: ["#runBtn", "#uzpaleoclim-map-card"', selectors)
        self.assertIn('map: ["#uzpaleoclim-map-card"]', selectors)

    def test_every_module_header_has_a_server_generated_pdf_action(self):
        self.assertIn('id = "uzpModulePdfButton"', APP)
        self.assertIn("window.uzpExportCurrentModulePdf", APP)
        self.assertIn('fetch("/api/workspace_reports"', WORKSPACE_JS)
        self.assertIn("button.dataset.downloadUrl", WORKSPACE_JS)
        self.assertIn("/api/workspace_reports/", APP)

    def test_afrosiyob_site_analysis_pdf_includes_source_backed_archaeological_passport(self):
        self.assertIn('item.site_id==="uzpac_site_004"', WORKSPACE_JS)
        self.assertIn("Afrosiyob archaeological passport", WORKSPACE_JS)
        self.assertIn("Afrasiab I–IV ceramic periodization belongs to the pre-Common Era", WORKSPACE_JS)
        self.assertIn("Kidarites are dated after 437 CE", WORKSPACE_JS)
        self.assertIn("not proof of a site-specific Xionite/Kidarite occupation phase", WORKSPACE_JS)
        self.assertIn("afrasiab-the-ruined-site", WORKSPACE_JS)
        self.assertIn("sogdiana-iii-history-and-archaeology", WORKSPACE_JS)

    def test_report_payload_uses_visible_page_cards_and_source_links(self):
        self.assertIn('root.querySelectorAll(".card, #uzpaleoclim-map-card")', WORKSPACE_JS)
        self.assertIn('querySelectorAll("a[href]")', WORKSPACE_JS)
        self.assertIn('tables:tables', WORKSPACE_JS)
        self.assertIn('fetch("/api/site_registry"', WORKSPACE_JS)
        self.assertIn("Archaeological site registry", WORKSPACE_JS)


if __name__ == "__main__":
    unittest.main()
