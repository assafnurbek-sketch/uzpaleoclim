#!/usr/bin/env python3
"""Run the source-preserving NOAA/clean-CSV δ13C audit."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from uzpac.science.d18o_ingestion import audit_d13c_all


def render_markdown(report: dict) -> str:
    lines = [
        "# UzPaC δ13C source-ingestion audit",
        "",
        f"**Overall status: {report['overall_status']}**",
        "",
        f"NOAA dataset DOI: {report['doi']}",
        "",
        "| Dataset | Rows ingested | Check | Status | Detail |",
        "|---|---:|---|---|---|",
    ]
    for dataset in report["datasets"]:
        source_id = dataset["source"]["source_id"]
        for check in dataset["checks"]:
            detail = check["detail"].replace("|", "\\|")
            lines.append(
                f"| {source_id} | {dataset['observation_count']} | "
                f"{check['name']} | **{check['status']}** | {detail} |"
            )
    lines.extend([
        "",
        "## Data-handling guarantees",
        "",
        "- Original NOAA text files and cleaned CSV files are read-only inputs.",
        "- Isotope values are retained as supplied; no centering or normalization occurs.",
        "- Age conversion is explicit: Kesang ka BP × 1,000; Tonnel'naya yr BP × 1.",
        "- Missing or non-finite isotope values are excluded, never replaced with zero.",
        "- NOAA chronology uncertainty is linked only when a unique exact-depth match exists.",
        "- Every ingested value is labelled measured; interpolation is not performed here.",
        "- JSON observations include SHA-256 hashes for NOAA and cleaned files, row references, DOI, and source columns.",
        "",
        "## Interpolation policy",
        "",
        report["interpolation_policy"],
        "",
        "## Scope and limitations",
        "",
        "- A NOT VERIFIED result means the evidence is absent or ambiguous; it is not a pass.",
        "- This audit validates source correspondence and ingestion metadata, not the scientific",
        "  suitability of proxy weights, the δ18O-to-temperature transfer function, or the",
        "  downstream climate reconstruction formula.",
        "- No model formula is changed by running this audit.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Repository root (default: current directory)")
    parser.add_argument("--json-out", help="Optional path for machine-readable JSON report")
    parser.add_argument("--markdown-out", help="Optional path for Markdown report")
    args = parser.parse_args()

    report = audit_d13c_all(args.root)
    markdown = render_markdown(report)
    print(markdown, end="")

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    if args.markdown_out:
        Path(args.markdown_out).write_text(markdown, encoding="utf-8")
    return 1 if report["overall_status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
