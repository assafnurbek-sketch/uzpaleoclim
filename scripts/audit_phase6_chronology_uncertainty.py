#!/usr/bin/env python3
"""Run the Phase-6 chronology uncertainty and Bayesian readiness audit."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from uzpac.science.chronology_uncertainty import (
    assess_bayesian_hierarchical_readiness,
    summarize_dataset,
)
from uzpac.science.d18o_ingestion import audit_all, audit_d13c_all


def build_report(root: Path) -> dict[str, Any]:
    d18o = audit_all(root)
    d13c = audit_d13c_all(root)
    datasets = [
        summarize_dataset(dataset)
        for audit in (d18o, d13c)
        for dataset in audit["datasets"]
    ]
    evidence = {
        "proxy_response_function_documented": False,
        "instrumental_calibration_available": False,
        "independent_validation_available": False,
        "chronology_covariance_available": False,
        "measurement_error_characterized": False,
        "site_metadata_verified": False,
        "independent_site_count": 0,
    }
    readiness = {
        "SPELEOTHEM_D18O": assess_bayesian_hierarchical_readiness(evidence).as_dict(),
        "SPELEOTHEM_D13C": assess_bayesian_hierarchical_readiness(evidence).as_dict(),
    }
    total = sum(item["total_observations"] for item in datasets)
    linked = sum(item["observations_with_reported_2sigma_interval"] for item in datasets)
    return {
        "audit": "UzPaC Phase-6 chronology uncertainty and Bayesian readiness",
        "status": "PARTIAL_EVIDENCE",
        "source_audits": {
            "d18o": d18o["overall_status"],
            "d13c": d13c["overall_status"],
        },
        "summary": {
            "dataset_count": len(datasets),
            "total_observations": total,
            "observations_with_reported_2sigma_interval": linked,
            "observations_without_usable_interval": total - linked,
            "coverage_fraction": linked / total if total else None,
        },
        "datasets": datasets,
        "bayesian_hierarchical_readiness": readiness,
        "scientific_limits": [
            "The NOAA exports provide marginal dated-horizon uncertainty, not a documented cross-depth age covariance matrix.",
            "The inspected NOAA Age_Model_Method field is empty; a defensible age-depth model cannot be reconstructed from these exports alone.",
            "Uncertainty is linked only to unique exact-depth matches; it is not interpolated to undated depths.",
            "Reported 2-sigma widths are retained as bounds; no Gaussian probability interpretation is assumed.",
            "No Monte Carlo chronology ensemble or Bayesian proxy fit is run while required chronology and calibration evidence is absent.",
            "No source observations or existing result files are modified.",
        ],
    }


def render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# UzPaC — Phase 6 chronology uncertainty and Bayesian readiness",
        "",
        f'**Status:** {report["status"]}',
        "",
        "## Summary",
        "",
        f'- Datasets audited: {summary["dataset_count"]}',
        f'- Proxy observations: {summary["total_observations"]}',
        f'- Observations with a source-reported 2σ interval: {summary["observations_with_reported_2sigma_interval"]}',
        f'- Observations without a usable interval: {summary["observations_without_usable_interval"]}',
        f'- Interval coverage: {summary["coverage_fraction"]:.4%}' if summary["coverage_fraction"] is not None else "- Interval coverage: not estimable",
        "",
        "## Per-dataset chronology evidence",
        "",
        "| Dataset | Site | Observations | 2σ linked | Unlinked | Coverage | Age model | Ensemble |",
        "|---|---|---:|---:|---:|---:|---|---|",
    ]
    for item in report["datasets"]:
        coverage = item["coverage_fraction"]
        coverage_text = f"{coverage:.2%}" if coverage is not None else "n/a"
        lines.append(
            f'| {item["source_id"]} | {item["site"]} | {item["total_observations"]} '
            f'| {item["observations_with_reported_2sigma_interval"]} '
            f'| {item["observations_without_usable_interval"]} | {coverage_text} '
            f'| {item["age_model_method_status"]} | {item["chronology_ensemble_status"]} |'
        )
    lines += [
        "",
        "## Bayesian hierarchical model readiness",
        "",
        "| Proxy family | Status | Blockers |",
        "|---|---|---|",
    ]
    for proxy, result in report["bayesian_hierarchical_readiness"].items():
        lines.append(f'| {proxy} | {result["status"]} | {"; ".join(result["blockers"])} |')
    lines += ["", "## Scientific limits", ""]
    lines.extend(f"- {item}" for item in report["scientific_limits"])
    lines += [
        "",
        "## Interpretation",
        "",
        "This phase adds conservative interval accounting for dated observations and an explicit readiness gate. "
        "It does not claim a complete age-depth ensemble or a validated Bayesian reconstruction. "
        "Those require source chronology covariance/age-model details and proxy-specific instrumental calibration "
        "that are not present in the inspected repository evidence.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--json-out", type=Path, required=True)
    parser.add_argument("--markdown-out", type=Path, required=True)
    args = parser.parse_args()

    report = build_report(args.root)
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.markdown_out.write_text(render_markdown(report), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, sort_keys=True))
    for proxy, result in report["bayesian_hierarchical_readiness"].items():
        print(f'{proxy}: {result["status"]} ({len(result["blockers"])} blockers)')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
