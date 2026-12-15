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
from scripts.build_speleothem_proxy_evidence import build_proxy_records


def build_report(root: Path) -> dict[str, Any]:
    d18o = audit_all(root)
    d13c = audit_d13c_all(root)
    datasets = [
        summarize_dataset(dataset)
        for audit in (d18o, d13c)
        for dataset in audit["datasets"]
    ]

    # Include the three raw Talisman F11 proxy series in chronology coverage.
    # The published derived drought/PCA index is deliberately excluded.
    proxy_records, proxy_manifest = build_proxy_records(root)
    f11_specs = (
        ("SPELEOTHEM_DELTA18O", "TALISMAN_F11_ISO_2024_D18O", "δ18O",
         "data/external_sources/talisman2024/tan2024-f11_iso.txt.gz"),
        ("SPELEOTHEM_DELTA13C", "TALISMAN_F11_ISO_2024_D13C", "δ13C",
         "data/external_sources/talisman2024/tan2024-f11_iso.txt.gz"),
        ("SPELEOTHEM_SR_CA", "TALISMAN_F11_TRACE_2024_SR_CA", "Sr/Ca",
         "data/external_sources/talisman2024/tan2024-f11_trace.txt.gz"),
    )
    for proxy_id, source_id, proxy_label, source_file in f11_specs:
        rows = [
            row for row in proxy_records
            if row["core_id"] == "F11" and row["proxy_id"] == proxy_id
        ]
        if not rows:
            continue
        observations = [
            {
                "source_id": source_id,
                "age_years_bp": row["age_calBP"],
                "age_uncertainty": row["age_uncertainty_2sigma_years"],
                "age_uncertainty_unit": (
                    "yr (2σ)" if row["age_uncertainty_2sigma_years"] is not None else None
                ),
            }
            for row in rows
        ]
        datasets.append(summarize_dataset({
            "source": {
                "source_id": source_id,
                "site": "Talisman Cave, Kyrgyzstan",
                "noaa_path": source_file,
                "clean_path": None,
                "age_model_method_status": "PUBLISHED_COPRA_AGE_MODEL_REPORTED_NOT_IMPORTED",
                "age_model_method_source": "https://doi.org/10.1073/pnas.2321645121",
                "reported_u_th_horizon_count": 33,
                "age_unit_verification_status": "VERIFIED_FROM_NOAA_SOURCE_HEADER_AND_STUDY_METADATA",
                "age_unit_source_url": "https://www.ncei.noaa.gov/access/paleo-search/study/39720",
                "repository_file_header_status": "NOAA_TEMPLATE_HEADER_VERIFIED",
                "source_copy_integrity_status": "RAW_BYTES_AND_GZIP_ROUNDTRIP_SHA256_VERIFIED",
                "noaa_age_model_method_field_status": (
                    "NOT_RECORDED_IN_NOAA_EXPORT; PUBLICATION_REPORTS_COPRA_5000_MONTE_CARLO"
                ),
                "age_uncertainty_status": (
                    "SOURCE_REPORTED_MARGINAL_2SIGMA_AT_33_EXACT_DEPTH_MATCHES_ONLY"
                ),
                "chronology_ensemble_status": (
                    "BLOCKED_FULL_COPRA_POSTERIOR_NOT_IMPORTED; "
                    "CROSS_DEPTH_COVARIANCE_UNAVAILABLE"
                ),
                "proxy_variable": proxy_label,
            },
            "observations": observations,
        }))

    f11_source_manifest = json.loads(
        (root / "data/external_sources/talisman2024/source_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    drought_source = next(
        item for item in f11_source_manifest["source_files"]
        if item["source_id"] == "TALISMAN_F11_DROUGHT_2024"
    )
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
        "SPELEOTHEM_SR_CA": assess_bayesian_hierarchical_readiness(evidence).as_dict(),
    }
    total = sum(item["total_observations"] for item in datasets)
    linked = sum(item["observations_with_reported_2sigma_interval"] for item in datasets)
    return {
        "audit": "UzPaC Phase-6 chronology uncertainty and Bayesian readiness",
        "status": "PARTIAL_EVIDENCE",
        "source_audits": {
            "d18o": d18o["overall_status"],
            "d13c": d13c["overall_status"],
            "talisman_f11": "RAW_FILES_HASH_VERIFIED; MARGINAL_HORIZON_LINKS_ONLY; FULL_COPRA_POSTERIOR_NOT_IMPORTED",
        },
        "summary": {
            "dataset_count": len(datasets),
            "total_observations": total,
            "observations_with_reported_2sigma_interval": linked,
            "observations_without_usable_interval": total - linked,
            "coverage_fraction": linked / total if total else None,
        },
        "datasets": datasets,
        "derived_series_exclusions": [{
            "source_id": "TALISMAN_F11_DROUGHT_2024",
            "observation_count": drought_source["observation_count"],
            "status": "DERIVED_PCA_INDEX_NO_DEPTH_COLUMN_NOT_AN_INDEPENDENT_RAW_PROXY",
        }],
        "proxy_evidence_series_count": len(proxy_manifest["series"]),
        "bayesian_hierarchical_readiness": readiness,
        "scientific_limits": [
            "The NOAA exports provide marginal dated-horizon uncertainty, not a documented cross-depth age covariance matrix.",
            "The inspected NOAA Age_Model_Method field is empty; a defensible age-depth model cannot be reconstructed from these exports alone.",
            "Uncertainty is linked only to unique exact-depth matches at active dated horizons; date_used=no and hiatus rows are excluded, and no uncertainty is interpolated to undated depths.",
            "Reported 2-sigma widths are retained as bounds; no Gaussian probability interpretation is assumed.",
            "No Monte Carlo chronology ensemble or Bayesian proxy fit is run while required chronology and calibration evidence is absent.",
            "Talisman F11 has 33 exact-depth marginal 2σ links per raw series; bracketed and outside-range observations receive no age uncertainty.",
            "The published Talisman F11 drought/PCA index is derived and has no depth column; it is excluded from independent raw proxy chronology counts.",
            "The full Talisman F11 COPRA posterior and cross-depth covariance were not imported; no chronology Monte Carlo ensemble is justified.",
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
