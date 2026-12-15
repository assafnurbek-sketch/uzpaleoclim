"""Server-side PDF generation for individual UzPaC analysis workspaces.

The endpoint accepts structured, already-rendered report content from the current
workspace. It never accepts or executes HTML, JavaScript, file paths or URLs as
fetch instructions. Generated files are addressed only by opaque random IDs.
"""
from __future__ import annotations

import re
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
import reportlab
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPORT_DIR = Path(tempfile.gettempdir()) / "uzpac-workspace-reports"
MAX_REPORT_BYTES = 1_048_576
ALLOWED_MODULES = {
    "site-analysis",
    "site-map",
    "proxy-evidence",
    "oasis-comparison",
    "scientific-audit",
    "reports",
}
_MODULE_LABELS = {
    "site-analysis": "Yodgorlik tahlili / Site analysis",
    "site-map": "Yodgorliklar xaritasi / Archaeological site map",
    "proxy-evidence": "Proksi dalillari / Proxy evidence",
    "oasis-comparison": "Vohalararo tahlil / Oasis comparison",
    "scientific-audit": "Ilmiy audit / Scientific audit",
    "reports": "Hisobotlar / Reports",
}
_REPORT_ID = re.compile(r"^[a-f0-9]{32}$")


class WorkspaceReportError(ValueError):
    """Invalid or unsupported workspace PDF report request."""


def _plain(value: Any, limit: int = 20_000) -> str:
    if value is None:
        return ""
    if not isinstance(value, (str, int, float, bool)):
        raise WorkspaceReportError("Report text fields must be scalar text values.")
    return str(value)[:limit]


def validate_workspace_report(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise WorkspaceReportError("Report payload must be a JSON object.")
    module = payload.get("module")
    if module not in ALLOWED_MODULES:
        raise WorkspaceReportError("Unknown analysis workspace report type.")
    language = payload.get("language", "uz")
    if language not in {"uz", "en"}:
        raise WorkspaceReportError("Report language must be 'uz' or 'en'.")
    sections = payload.get("sections")
    if not isinstance(sections, list) or not sections or len(sections) > 40:
        raise WorkspaceReportError("Report must contain between 1 and 40 sections.")
    normalized_sections: list[dict[str, Any]] = []
    total_cells = 0
    for section in sections:
        if not isinstance(section, dict):
            raise WorkspaceReportError("Each report section must be an object.")
        item: dict[str, Any] = {
            "heading": _plain(section.get("heading", "Section"), 240),
            "text": _plain(section.get("text", ""), 60_000),
            "tables": [],
            "links": [],
        }
        tables = section.get("tables", [])
        if not isinstance(tables, list) or len(tables) > 20:
            raise WorkspaceReportError("A section may contain at most 20 tables.")
        for table in tables:
            if not isinstance(table, list) or len(table) > 1001:
                raise WorkspaceReportError("Report table row count is invalid.")
            rows: list[list[str]] = []
            for row in table:
                if not isinstance(row, list) or len(row) > 16:
                    raise WorkspaceReportError("Report table column count is invalid.")
                if not row:
                    continue
                total_cells += len(row)
                if total_cells > 20_000:
                    raise WorkspaceReportError("Report contains too many table cells.")
                rows.append([_plain(cell, 2_000) for cell in row])
            if rows:
                width = max(len(row) for row in rows)
                item["tables"].append([row + [""] * (width - len(row)) for row in rows])
        links = section.get("links", [])
        if not isinstance(links, list) or len(links) > 100:
            raise WorkspaceReportError("Report link count is invalid.")
        for link in links:
            if not isinstance(link, dict):
                continue
            label = _plain(link.get("label", ""), 500)
            url = _plain(link.get("url", ""), 2_000)
            parsed = urlparse(url)
            if parsed.scheme in {"http", "https"} and parsed.netloc:
                item["links"].append({"label": label or url, "url": url})
        normalized_sections.append(item)
    return {
        "module": module,
        "title": _plain(payload.get("title") or _MODULE_LABELS[module], 240),
        "language": language,
        "generated_at": _plain(payload.get("generated_at", ""), 100),
        "sections": normalized_sections,
    }


def _register_fonts() -> tuple[str, str]:
    reportlab_fonts = Path(reportlab.__file__).resolve().parent / "fonts"
    candidates = [
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ),
        (
            "/Library/Fonts/DejaVuSans.ttf",
            "/Library/Fonts/DejaVuSans-Bold.ttf",
        ),
        (str(reportlab_fonts / "Vera.ttf"), str(reportlab_fonts / "VeraBd.ttf")),
    ]
    for regular, bold in candidates:
        if Path(regular).is_file() and Path(bold).is_file():
            pdfmetrics.registerFont(TTFont("UzPaCWorkspace", regular))
            pdfmetrics.registerFont(TTFont("UzPaCWorkspaceBold", bold))
            return "UzPaCWorkspace", "UzPaCWorkspaceBold"
    return "Helvetica", "Helvetica-Bold"


def _paragraph(value: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(value).replace("\n", "<br/>"), style)


def create_workspace_pdf(payload: Any) -> tuple[str, Path, str]:
    report = validate_workspace_report(payload)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    now = time.time()
    for old_file in REPORT_DIR.glob("*.pdf"):
        try:
            if now - old_file.stat().st_mtime > 24 * 60 * 60:
                old_file.unlink()
        except OSError:
            pass

    report_id = uuid.uuid4().hex
    output = REPORT_DIR / f"{report_id}.pdf"
    wide = report["module"] in {"site-analysis", "oasis-comparison"}
    page_size = landscape(A4) if wide else A4
    regular_font, bold_font = _register_fonts()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="UzPaCTitle", parent=styles["Title"], fontName=bold_font,
        fontSize=18, leading=22, alignment=TA_CENTER, textColor=colors.HexColor("#173f63"),
        spaceAfter=5 * mm,
    ))
    styles.add(ParagraphStyle(
        name="UzPaCSection", parent=styles["Heading2"], fontName=bold_font,
        fontSize=12, leading=15, textColor=colors.HexColor("#174a68"),
        spaceBefore=5 * mm, spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="UzPaCCell", parent=styles["BodyText"], fontName=regular_font,
        fontSize=7.2, leading=9, wordWrap="CJK",
    ))
    styles.add(ParagraphStyle(
        name="UzPaCHeaderCell", parent=styles["BodyText"], fontName=bold_font,
        fontSize=7.2, leading=9, wordWrap="CJK",
    ))
    styles.add(ParagraphStyle(
        name="UzPaCLink", parent=styles["BodyText"], fontName=regular_font,
        fontSize=8, leading=10, wordWrap="CJK",
    ))
    styles["BodyText"].fontName = regular_font
    styles["Heading1"].fontName = bold_font
    styles["Heading2"].fontName = bold_font
    styles["Heading3"].fontName = bold_font
    doc = SimpleDocTemplate(
        str(output), pagesize=page_size, rightMargin=13 * mm, leftMargin=13 * mm,
        topMargin=14 * mm, bottomMargin=14 * mm,
        title=report["title"], author="UzPaC",
        subject=f"Individual {report['module']} analysis workspace report",
    )
    story: list[Any] = [
        Paragraph(escape(report["title"]), styles["UzPaCTitle"]),
        _paragraph(
            f"{_MODULE_LABELS[report['module']]} · Generated: {report['generated_at'] or 'not recorded'}",
            styles["BodyText"],
        ),
        Spacer(1, 4 * mm),
    ]
    for section in report["sections"]:
        block: list[Any] = [
            Paragraph(escape(section["heading"] or "Section"), styles["UzPaCSection"])
        ]
        if section["text"].strip():
            block.append(_paragraph(section["text"], styles["BodyText"]))
            block.append(Spacer(1, 2 * mm))
        for rows in section["tables"]:
            table_data = []
            for row_index, row in enumerate(rows):
                cell_style = styles["UzPaCHeaderCell"] if row_index == 0 else styles["UzPaCCell"]
                table_data.append([_paragraph(cell, cell_style) for cell in row])
            columns = max(len(row) for row in rows)
            available_width = page_size[0] - 26 * mm
            widths = [available_width / columns] * columns
            table = Table(table_data, colWidths=widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8edf3")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#aab4bf")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            block.extend([table, Spacer(1, 3 * mm)])
        if section["links"]:
            block.append(Paragraph("Sources / Havolalar", styles["Heading3"]))
            for link in section["links"]:
                safe_url = escape(link["url"], {'"': "&quot;"})
                label = escape(link["label"])
                block.append(Paragraph(
                    f'<link href="{safe_url}" color="blue">{label}</link>',
                    styles["UzPaCLink"],
                ))
        story.append(KeepTogether(block) if len(block) <= 2 else block[0])
        if len(block) > 2:
            story.extend(block[1:])
    doc.build(story)
    return report_id, output, report["module"]


def workspace_pdf_path(report_id: str) -> Path | None:
    if not isinstance(report_id, str) or not _REPORT_ID.fullmatch(report_id):
        return None
    candidate = REPORT_DIR / f"{report_id}.pdf"
    try:
        if not candidate.is_file() or candidate.resolve().parent != REPORT_DIR.resolve():
            return None
        if time.time() - candidate.stat().st_mtime > 24 * 60 * 60:
            candidate.unlink(missing_ok=True)
            return None
        return candidate
    except OSError:
        return None
