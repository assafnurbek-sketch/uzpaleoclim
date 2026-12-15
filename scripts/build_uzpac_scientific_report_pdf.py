#!/usr/bin/env python3
"""Build a provenance-aware UzPaC scientific report PDF and explicit release gate."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read required report input {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"Report input must be a JSON object: {path}")
    return value


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_release_gate(
    case11: dict[str, Any],
    case14_16: dict[str, Any],
    case17: dict[str, Any],
    case18: dict[str, Any],
    case19: dict[str, Any],
    f11_registry: dict[str, Any],
) -> dict[str, Any]:
    validated_models = int(case14_16.get("scientifically_validated_model_count", 0))
    blockers = list(case14_16.get("release_blockers", []))
    blockers.extend(case19.get("release_blockers", []))
    if case19.get("scientific_release_status") != "APPROVED":
        blockers.append("Case 19 does not report an approved scientific release.")
    if case17.get("numeric_comparison_performed") is not True:
        blockers.append("Independent regional proxy comparison is not numerically completed.")
    target_gaps = case18.get("axsikent_qanqa_repository_gaps", {})
    for site_id, record in target_gaps.items():
        if record.get("sample_record_count") is None:
            blockers.append(
                f"{record.get('site_name', site_id)} sample-level archaeobotanical data "
                "remain unavailable in the repository inventory."
            )
    if validated_models == 0:
        blockers.append("No scientifically validated model is reported by Case 14–16.")
    f11_status = f11_registry.get("status", "UNKNOWN")
    if f11_status != "SCIENTIFICALLY_VALIDATED":
        blockers.append(
            "Talisman F11 raw files and source metadata are hash-verified and archived; "
            "the full COPRA posterior, cross-depth covariance, archive-specific calibration "
            "and independent numerical comparison remain pending."
        )

    unique_blockers = list(dict.fromkeys(str(item) for item in blockers))
    return {
        "report_kind": "UZPAC_SCIENTIFIC_REPORT",
        "report_schema_version": "1.0.0",
        "report_status": "COMPILED_FROM_SUPPLIED_EVIDENCE_BUNDLES",
        "scientific_release_status": "BLOCKED" if unique_blockers else "REVIEW_REQUIRED",
        "model_acceptance_status": (
            "NO_MODEL_ACCEPTED" if validated_models == 0 else "SCIENTIFIC_REVIEW_REQUIRED"
        ),
        "scientifically_validated_model_count": validated_models,
        "release_blockers": unique_blockers,
        "period": case11.get("requested_period_ce"),
        "site_ids": case11.get("parameters", {}).get("site_ids", []),
        "case11_report_id": case11.get("report_id"),
        "case14_16_audit_id": case14_16.get("audit_id"),
        "case17_status": case17.get("status"),
        "case18_status": case18.get("status"),
        "case19_status": case19.get("scientific_release_status"),
        "chronology_reconciliation": case19.get("chronology_reconciliation"),
        "chronology_reproduction": case19.get("chronology_reproduction"),
        "f11_archive_id": f11_registry.get("archive", {}).get("archive_id"),
        "scientific_policy": [
            "Report compilation does not validate a model.",
            "A software or CI pass does not constitute scientific acceptance.",
            "Missing evidence remains missing; no synthetic or imputed observations are promoted.",
            "Archaeological observations, regional comparators, proxy measurements and modelled climate context remain separate.",
            "No model is accepted unless independent scientific validation is explicitly recorded in source evidence.",
        ],
    }


def _register_fonts() -> tuple[str, str]:
    candidates = [
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ),
        (
            "/Library/Fonts/DejaVuSans.ttf",
            "/Library/Fonts/DejaVuSans-Bold.ttf",
        ),
        (
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ),
    ]
    for regular, bold in candidates:
        if Path(regular).is_file() and Path(bold).is_file():
            pdfmetrics.registerFont(TTFont("UzPaCFont", regular))
            pdfmetrics.registerFont(TTFont("UzPaCBold", bold))
            return "UzPaCFont", "UzPaCBold"
    return "Helvetica", "Helvetica-Bold"


def _p(value: Any, style: ParagraphStyle) -> Paragraph:
    text = "" if value is None else str(value)
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def _table(
    title: str,
    rows: list[list[Any]],
    styles: dict[str, ParagraphStyle],
    widths: list[float] | None = None,
) -> list[Any]:
    result: list[Any] = [Paragraph(escape(title), styles["Heading2"]), Spacer(1, 3 * mm)]
    if not rows:
        result.append(_p("No rows supplied by the source report.", styles["BodyText"]))
        result.append(Spacer(1, 4 * mm))
        return result
    data = [[_p(cell, styles["TableHeader"] if row_index == 0 else styles["TableCell"])
             for cell in row] for row_index, row in enumerate(rows)]
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8edf3")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#17212b")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#aab4bf")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    result.extend([table, Spacer(1, 5 * mm)])
    return result


def _link(url: str, style: ParagraphStyle) -> Paragraph:
    safe_url = escape(url, {'"': "&quot;"})
    return Paragraph(f'<link href="{safe_url}" color="blue">{escape(url)}</link>', style)


def build_pdf(
    case11: dict[str, Any],
    case14_16: dict[str, Any],
    case17: dict[str, Any],
    case18: dict[str, Any],
    case19: dict[str, Any],
    f11_registry: dict[str, Any],
    output_pdf: Path,
    figures_dir: Path | None = None,
) -> dict[str, Any]:
    gate = build_release_gate(case11, case14_16, case17, case18, case19, f11_registry)
    regular_font, bold_font = _register_fonts()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="UzPaCTitle", parent=styles["Title"], fontName=bold_font,
        fontSize=19, leading=24, alignment=TA_CENTER, spaceAfter=8 * mm,
    ))
    styles.add(ParagraphStyle(
        name="UzPaCHeading", parent=styles["Heading2"], fontName=bold_font,
        fontSize=12, leading=15, spaceBefore=5 * mm, spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="TableCell", parent=styles["BodyText"], fontName=regular_font,
        fontSize=7.5, leading=9.5, wordWrap="CJK",
    ))
    styles.add(ParagraphStyle(
        name="TableHeader", parent=styles["BodyText"], fontName=bold_font,
        fontSize=7.5, leading=9.5, wordWrap="CJK",
    ))
    styles.add(ParagraphStyle(
        name="SmallLink", parent=styles["BodyText"], fontName=regular_font,
        fontSize=7.5, leading=9.5, wordWrap="CJK",
    ))
    styles["BodyText"].fontName = regular_font
    styles["BodyText"].leading = 13
    styles["Heading1"].fontName = bold_font
    styles["Heading2"].fontName = bold_font

    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_pdf), pagesize=A4,
        rightMargin=17 * mm, leftMargin=17 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title="UzPaC Scientific Report",
        author="UzPaC",
        subject="Scientific evidence, validation and release status",
    )
    story: list[Any] = [
        Paragraph("UzPaC Scientific Report", styles["UzPaCTitle"]),
        Paragraph(
            "Evidence inventory, validation status, archaeological context and "
            "scientific release decision",
            styles["BodyText"],
        ),
        Spacer(1, 7 * mm),
    ]

    period = gate.get("period") or {}
    passport = [
        ["Report field", "Value"],
        ["Report ID", gate.get("case11_report_id") or "NOT_PROVIDED"],
        ["Generated UTC", case11.get("created_at_utc", "NOT_PROVIDED")],
        ["Code version", case11.get("code_version", "NOT_PROVIDED")],
        ["Selected period (CE)", f"{period.get('start', 'NOT_SET')}–{period.get('end', 'NOT_SET')}"],
        ["Site IDs", ", ".join(gate.get("site_ids", [])) or "NOT_PROVIDED"],
        ["Scientific release", gate["scientific_release_status"]],
        ["Accepted models", gate["scientifically_validated_model_count"]],
    ]
    story.extend(_table("1. Report passport", passport, styles, [42 * mm, 130 * mm]))

    story.append(Paragraph("2. Executive summary", styles["UzPaCHeading"]))
    story.append(_p(
        f"Report compilation status: {gate['report_status']}. "
        f"Scientific release status: {gate['scientific_release_status']}. "
        f"Scientifically validated models: {gate['scientifically_validated_model_count']}. "
        f"Model acceptance status: {gate['model_acceptance_status']}.",
        styles["BodyText"],
    ))
    story.append(Spacer(1, 3 * mm))

    case14a = case14_16.get("case14_instrumental_calibration", {})
    case15 = case14_16.get("case15_independent_validation", {})
    case16 = case14_16.get("case16_uncertainty_and_pseudoproxy", {})
    validation_rows = [
        ["Validation component", "Status / result"],
        ["Case 14 calibration", case14_16.get("scientific_release_status", "NOT_REPORTED")],
        ["Raw RWL model count", case14a.get("raw_rwl_model_count", "NOT_REPORTED")],
        ["PAGES2k proxy records", case14a.get("pages2k_proxy_record_count", "NOT_REPORTED")],
        ["Scientifically validated models", case14_16.get("scientifically_validated_model_count", 0)],
        ["Chronological folds", case15.get("chronological_fold_count", "NOT_REPORTED")],
        ["Positive / non-positive baseline skill folds",
         f"{case15.get('folds_with_positive_climatology_skill', 'NA')} / "
         f"{case15.get('folds_with_nonpositive_climatology_skill', 'NA')}"],
        ["LOSO status", case15.get("leave_one_site_out", {}).get("status", "NOT_REPORTED")],
        ["LOPO status", case15.get("leave_one_proxy_out", {}).get("status", "NOT_REPORTED")],
        ["Bayesian readiness", case16.get("bayesian_readiness", "NOT_REPORTED")],
        ["Chronology datasets", case16.get("chronology_summary", {}).get("dataset_count", "NOT_REPORTED")],
        ["Chronology proxy observations", case16.get("chronology_summary", {}).get("total_observations", "NOT_REPORTED")],
        ["Source-reported marginal 2σ links", case16.get("chronology_summary", {}).get("observations_with_reported_2sigma_interval", "NOT_REPORTED")],
        ["Marginal 2σ interval coverage", (
            f"{case16.get('chronology_summary', {}).get('coverage_fraction'):.2%}"
            if case16.get("chronology_summary", {}).get("coverage_fraction") is not None
            else "NOT_REPORTED"
        )],
        ["PPE scenarios", case16.get("pseudoproxy_scenario_count", "NOT_REPORTED")],
        ["PPE 90% interval coverage range",
         case16.get("pseudoproxy_interval_coverage_90_range", "NOT_REPORTED")],
    ]
    story.extend(_table("3. Methods and validation summary", validation_rows, styles, [62 * mm, 110 * mm]))
    reconciliation = case19.get("chronology_reconciliation")
    if reconciliation is not None:
        story.append(Paragraph("3.1 Chronology-link reconciliation", styles["UzPaCHeading"]))
        story.append(Paragraph(
            escape(
                f"Raw-source proxy index: {reconciliation['raw_source_proxy_links']}/"
                f"{reconciliation['raw_source_proxy_total']:,}; clean-derivative Phase-6 audit: "
                f"{reconciliation['clean_derivative_audit_links']}/"
                f"{reconciliation['clean_derivative_audit_total']:,}; difference: "
                f"{reconciliation['difference_raw_minus_clean']}. "
                f"{reconciliation['note']}"
            ),
            styles["BodyText"],
        ))

    reproduction = case19.get("chronology_reproduction")
    if reproduction is not None:
        counts = reproduction.get("counts", {})
        scenarios = reproduction.get("scenarios", [])
        scenario_details = "; ".join(
            f"{item.get('scenario')}: M={item.get('monte_carlo_realizations')}, "
            f"mean 95% interval width={item.get('mean_95pct_age_interval_width_years')} years, "
            f"growth variability={item.get('between_dating_growth_variability')}, "
            f"proxy finite fraction={item.get('proxy_ensemble_finite_fraction')}"
            for item in scenarios
        )
        story.append(Paragraph("3.2 COPRA2 F11 chronology reproduction", styles["UzPaCHeading"]))
        story.append(Paragraph(
            escape(
                f"Status: {reproduction.get('status')}; published posterior imported: "
                f"{reproduction.get('published_posterior_imported')}; "
                f"COPRA2 package: {reproduction.get('copra2_package', {}).get('version')} "
                f"({reproduction.get('copra2_package', {}).get('license')}, "
                f"{reproduction.get('copra2_package', {}).get('release_status')}); "
                f"U-Th horizons: {counts.get('active_u_th_horizons')}; "
                f"in-range δ18O samples: {counts.get('in_range_d18o_samples')}; "
                f"excluded out-of-range samples: {counts.get('out_of_range_d18o_samples_excluded_from_run')}; "
                f"scenarios: {scenario_details}. This is an exploratory COPRA2 reproduction, "
                "not the published posterior and not a climate reconstruction."
            ),
            styles["BodyText"],
        ))

    story.append(Paragraph("4. Archaeological integration", styles["UzPaCHeading"]))
    case11_sites = (
        case11.get("analyses", {})
        .get("archaeological_site_integration", {})
        .get("sites", [])
    )
    arch_rows = [["Site", "Region status", "Archaeobotany status", "Sample count", "Climate context"]]
    for site in case11_sites:
        arch = site.get("archaeobotany", {})
        arch_rows.append([
            site.get("name", "UNKNOWN"),
            site.get("regional_attribution", {}).get("membership_status", "UNKNOWN"),
            arch.get("status", "UNKNOWN"),
            arch.get("sample_record_count"),
            site.get("climate_context", {}).get("status", "UNKNOWN"),
        ])
    story.extend(_table("4.1 Site evidence inventory", arch_rows, styles))

    oasis = case11.get("analyses", {}).get("cross_oasis_comparison", {})
    oasis_result = oasis.get("result", {})
    oasis_rows = [
        ["Comparison field", "Value"],
        ["Status", oasis.get("status", "NOT_REPORTED")],
        ["Comparison allowed", oasis_result.get("comparison_allowed", "NOT_REPORTED")],
        ["Analysis kind", oasis_result.get("analysis_kind", "NOT_REPORTED")],
        ["Scientific reconstruction", oasis.get("scientific_reconstruction", False)],
    ]
    story.extend(_table("4.2 Cross-oasis comparison", oasis_rows, styles, [55 * mm, 117 * mm]))

    comparator_rows = [["Comparator", "Site/archive", "Numeric status", "Variables"]]
    for item in case17.get("comparators", []):
        comparator_rows.append([
            item.get("id"), item.get("site"), item.get("numeric_status"),
            ", ".join(item.get("proxy_variables", [])),
        ])
    story.extend(_table("5. Independent regional comparison", comparator_rows, styles))

    target_gaps = case18.get("axsikent_qanqa_repository_gaps", {})
    archaeology_rows = [["Target site", "Repository evidence status", "Sample records"]]
    for site_id, item in target_gaps.items():
        archaeology_rows.append([
            item.get("site_name", site_id),
            item.get("repository_status"),
            item.get("sample_record_count"),
        ])
    story.extend(_table("6. Axsikent and Qanqa sample-level evidence", archaeology_rows, styles))

    f11_rows = [[
        "NOAA series", "Coverage (cal yr BP)", "Observations",
        "Exact U-Th depth matches", "Native units / evidence type",
    ]]
    for series in f11_registry.get("series", []):
        coverage = series.get("age_range_cal_yr_BP") or (
            f"{series.get('first_year_bp')}–{series.get('last_year_bp')}"
        )
        exact_matches = series.get("exact_depth_matches_to_reported_u_th_horizons")
        f11_rows.append([
            series.get("series_id"),
            coverage,
            series.get("observation_count", "NOT_REPORTED"),
            exact_matches if exact_matches is not None else "No depth column",
            series.get("native_units") or series.get("evidence_class"),
        ])
    story.extend(_table("7. Talisman F11 regional proxy archive", f11_rows, styles))
    story.append(_p(
        "Talisman Cave is a regional proxy archive in Kyrgyzstan, not an archaeological "
        "site. No site-level archaeological link is asserted. The F11 drought/PCA "
        "series remains a derived product and is not treated as an independent fourth proxy.",
        styles["BodyText"],
    ))

    story.append(Paragraph("8. Scientific acceptance and release blockers", styles["UzPaCHeading"]))
    story.append(_p(
        f"Model acceptance: {gate['model_acceptance_status']}. "
        f"Scientific release: {gate['scientific_release_status']}.",
        styles["BodyText"],
    ))
    for blocker in gate["release_blockers"]:
        story.append(Paragraph("• " + escape(blocker), styles["BodyText"]))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("9. Limitations and provenance", styles["UzPaCHeading"]))
    limitation_items = []
    limitation_items.extend(case11.get("limitations", []))
    limitation_items.extend(case14_16.get("release_blockers", []))
    limitation_items.extend(case19.get("release_blockers", []))
    for item in dict.fromkeys(str(x) for x in limitation_items):
        story.append(Paragraph("• " + escape(item), styles["BodyText"]))
    story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("10. Source citations and direct links", styles["UzPaCHeading"]))
    links: list[str] = []
    for comparator in case17.get("comparators", []):
        links.extend(comparator.get("source_urls", []))
        links.extend(comparator.get("data_urls", []))
        if comparator.get("publication_doi"):
            links.append("https://doi.org/" + str(comparator["publication_doi"]))
        if comparator.get("dataset_doi"):
            links.append("https://doi.org/" + str(comparator["dataset_doi"]))
    source = f11_registry.get("source", {})
    links.extend([
        source.get("landing_page", ""),
        "https://doi.org/" + str(source.get("dataset_doi", "")),
        "https://doi.org/" + str(source.get("publication_doi", "")),
    ])
    for url in dict.fromkeys(x for x in links if isinstance(x, str) and x.startswith("http")):
        story.append(_link(url, styles["SmallLink"]))
        story.append(Spacer(1, 1 * mm))

    if figures_dir and figures_dir.is_dir():
        figure_paths = sorted(
            path for path in figures_dir.iterdir()
            if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg"}
        )
        if figure_paths:
            story.append(PageBreak())
            story.append(Paragraph("11. Figures supplied with source reports", styles["UzPaCHeading"]))
            max_width, max_height = 170 * mm, 210 * mm
            for path in figure_paths:
                try:
                    img = Image(str(path), width=max_width, height=max_height, kind="proportional")
                    story.extend([Paragraph(escape(path.name), styles["BodyText"]), img, Spacer(1, 4 * mm)])
                except Exception as exc:
                    story.append(_p(f"Figure omitted ({path.name}): {exc}", styles["BodyText"]))
    else:
        story.append(_p(
            "No figure directory was supplied. No figures have been fabricated; "
            "only tables and findings contained in the source report bundles are included.",
            styles["BodyText"],
        ))

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont(regular_font, 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(17 * mm, 10 * mm, "UzPaC Scientific Report — evidence and limitations preserved")
        canvas.drawRightString(A4[0] - 17 * mm, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return gate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case11-json", type=Path, required=True)
    parser.add_argument("--case14-16-json", type=Path, required=True)
    parser.add_argument("--case17-json", type=Path, required=True)
    parser.add_argument("--case18-json", type=Path, required=True)
    parser.add_argument("--case19-json", type=Path, required=True)
    parser.add_argument(
        "--f11-registry",
        type=Path,
        default=Path("data/talisman_f11_archive_registry.json"),
    )
    parser.add_argument("--output-pdf", type=Path, default=Path("reports/uzpac_scientific_report.pdf"))
    parser.add_argument("--figures-dir", type=Path)
    args = parser.parse_args()
    try:
        inputs = [
            read_json(args.case11_json),
            read_json(args.case14_16_json),
            read_json(args.case17_json),
            read_json(args.case18_json),
            read_json(args.case19_json),
            read_json(args.f11_registry),
        ]
        gate = build_pdf(*inputs, args.output_pdf, args.figures_dir)
        gate["input_sha256"] = [
            {"path": str(path), "sha256": sha256_file(path)}
            for path in [
                args.case11_json, args.case14_16_json, args.case17_json,
                args.case18_json, args.case19_json, args.f11_registry,
            ]
        ]
        gate["output_pdf"] = str(args.output_pdf)
        gate["output_pdf_sha256"] = sha256_file(args.output_pdf)
        gate_path = args.output_pdf.with_suffix(".release_gate.json")
        gate_path.parent.mkdir(parents=True, exist_ok=True)
        gate_path.write_text(
            json.dumps(gate, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except (OSError, ValueError, ImportError) as exc:
        print(f"UzPaC report export stopped safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"PDF written: {args.output_pdf}; scientific release="
        f"{gate['scientific_release_status']}; accepted models="
        f"{gate['scientifically_validated_model_count']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
