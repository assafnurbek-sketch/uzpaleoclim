from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from uzpac.api import workspace_pdf_reports as reports


class WorkspacePdfReportTests(unittest.TestCase):
    def payload(self):
        return {
            "module": "oasis-comparison",
            "title": "Vohalararo tahlil",
            "language": "uz",
            "generated_at": "2026-12-15T12:00:00Z",
            "sections": [
                {
                    "heading": "Taqqoslash maqomi",
                    "text": "Sonli iqlim reytingi bloklangan. Faqat daliliy tayyorlik taqqoslanadi.",
                    "tables": [
                        [["Hudud", "Holat"], ["Farg‘ona", "NOT_ESTABLISHED"]],
                    ],
                    "links": [
                        {"label": "Source", "url": "https://example.org/source"},
                        {"label": "Unsafe", "url": "javascript:alert(1)"},
                    ],
                }
            ],
        }

    def test_creates_downloadable_pdf_and_opaque_id(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(reports, "REPORT_DIR", Path(temp)):
                report_id, path, module = reports.create_workspace_pdf(self.payload())
                self.assertEqual(module, "oasis-comparison")
                self.assertRegex(report_id, r"^[a-f0-9]{32}$")
                self.assertEqual(reports.workspace_pdf_path(report_id), path)
                self.assertTrue(path.is_file())
                self.assertTrue(path.read_bytes().startswith(b"%PDF"))
                self.assertGreater(path.stat().st_size, 900)

    def test_rejects_unknown_module_and_non_scalar_text(self):
        invalid = self.payload()
        invalid["module"] = "../../etc/passwd"
        with self.assertRaises(reports.WorkspaceReportError):
            reports.validate_workspace_report(invalid)

        invalid = self.payload()
        invalid["sections"][0]["text"] = {"html": "<script>alert(1)</script>"}
        with self.assertRaises(reports.WorkspaceReportError):
            reports.validate_workspace_report(invalid)

    def test_rejects_unbounded_table_dimensions(self):
        invalid = self.payload()
        invalid["sections"][0]["tables"] = [[["x"] * 17]]
        with self.assertRaises(reports.WorkspaceReportError):
            reports.validate_workspace_report(invalid)

    def test_expired_pdf_is_removed_and_cannot_be_downloaded(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(reports, "REPORT_DIR", Path(temp)):
                report_id, path, _ = reports.create_workspace_pdf(self.payload())
                expired = time.time() - 86_401
                os.utime(path, (expired, expired))
                self.assertIsNone(reports.workspace_pdf_path(report_id))
                self.assertFalse(path.exists())

    def test_report_id_cannot_be_used_as_a_path(self):
        self.assertIsNone(reports.workspace_pdf_path("../secret"))
        self.assertIsNone(reports.workspace_pdf_path("a" * 31))


if __name__ == "__main__":
    unittest.main()
