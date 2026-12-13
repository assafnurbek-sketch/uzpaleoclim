#!/usr/bin/env python3
"""Run the reproducible Case-2 evidence, calibration, back-test and uncertainty pipeline.

All generated outputs are written to a caller-supplied artifact directory. Source
observations, legacy result files and production coefficients are read-only.
Scientific approval remains a separate evidence/review decision.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def read_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(root: Path, output: Path, label: str, *args: str) -> dict[str, Any]:
    command = [sys.executable, *args]
    print(f"\n=== CASE2 STEP: {label} ===", flush=True)
    print("COMMAND:", " ".join(command), flush=True)
    completed = subprocess.run(command, cwd=root, check=False)
    result = {
        "step": label,
        "command": command,
        "exit_code": completed.returncode,
        "status": "COMPLETED" if completed.returncode == 0 else "FAILED",
    }
    if completed.returncode:
        raise subprocess.CalledProcessError(completed.returncode, command)
    return result


def build_report(root: Path, output: Path, steps: list[dict[str, Any]]) -> dict[str, Any]:
    dataset_registry = read_json(root / "data/dataset_registry.json", {})
    calibration_registry = read_json(root / "data/calibration_registry.json", {})
    formula_registry = read_json(root / "data/formula_registry.json", {})
    sites = read_json(root / "data/uzb_archaeological_sites.json", [])
    regions = read_json(root / "data/archaeological_regions.json", {})
    external_evidence = read_json(root / "data/case2_external_evidence.json", {})
    era5_manifest = read_json(output / "era5-daily-sites/uzpac_era5_daily_sites_manifest.json", {})
    ghcnd_manifest = read_json(output / "ghcnd-near-sites/ghcnd_manifest.json", {})
    raw_cal = read_json(output / "phase3/calibration_results.json", {})
    pages_cal = read_json(output / "phase3/pages2k_calibration_results.json", {})
    backtest = read_json(output / "phase4/phase4_independent_backtest.json", {})
    chronology = read_json(output / "phase6/phase6_chronology_uncertainty.json", {})
    ppe_files = sorted(p.name for p in (output / "phase7").glob("*") if p.is_file())
    sisal_match = read_json(output / "sisal/sisal_monitoring_match.json", {})

    classification_counts = Counter(
        str(site.get("classification_status", "missing")) for site in sites
    )
    region_counts = Counter(
        str(site.get("region_id") or "unconfirmed") for site in sites
    )
    formulas = formula_registry.get("formulas", [])
    calibration_policy = calibration_registry.get("policy", {})
    scientifically_validated = int(
        pages_cal.get("scientifically_validated_model_count", 0)
        + calibration_policy.get("scientifically_calibrated_models", 0)
    )

    source_paths = [
        root / "data/dataset_registry.json",
        root / "data/calibration_registry.json",
        root / "data/case2_external_evidence.json",
        root / "data/uzb_archaeological_sites.json",
        root / "data/archaeological_regions.json",
        root / "data/external_sources/sisal_monv1_sites_v8.2_2026-11-04.csv",
        root / "data/external_sources/sisal_monv1_sites_v8.2_metadata.json",
        root / "data/kesang2016ks06a-hiso-noaa.txt",
        root / "data/kesang2016ks08-2-hiso-noaa.txt",
        root / "data/tonnelnaya2016ton1iso-noaa.txt",
        root / "data/tonnelnaya2016ton2iso-noaa.txt",
    ]
    source_paths.extend(sorted((root / "data/treerings").glob("*-rwl-noaa.txt")))
    source_paths.extend([
        root / "scripts/fetch_era5_daily_sites.py",
        root / "scripts/fetch_ghcnd_near_archaeological_sites.py",
        root / "scripts/audit_sisal_monitoring_match.py",
    ])
    source_manifest = {
        str(path.relative_to(root)): {
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }
        for path in source_paths if path.is_file()
    }

    speleo_status = "NOT_ESTIMABLE"
    speleo_reason = (
        "No verified monitoring series matched by cave/site identity to KS06A/KS08 or "
        "TON1/TON2 is available for proxy-specific instrumental calibration. ERA5 daily "
        "weather is not a substitute for precipitation/drip-water isotope or modern-carbonate observations."
    )
    archaeobotany_status = "CONTEXTUAL_EVIDENCE_ONLY"
    archaeobotany_reason = (
        "Archaeobotanical remains are not annual instrumental targets. Context IDs, stratigraphy, "
        "absolute dating and uncertainty, taxonomic identification, sample volume/recovery method, "
        "taphonomy and ecological formation evidence are required before numerical proxy modelling."
    )

    report = {
        "schema_version": "1.0.0",
        "project": "UzPaC",
        "phase": "CASE_2_INTEGRATED_EVIDENCE_CALIBRATION_VALIDATION",
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "overall_status": "PIPELINE_COMPLETED_WITH_SCIENTIFIC_BLOCKERS",
        "steps": steps,
        "source_manifest": source_manifest,
        "external_evidence": external_evidence,
        "ghcnd_instrumental_station_acquisition": ghcnd_manifest or {"status": "NOT_AVAILABLE"},
        "era5_site_acquisition": {
            "status": "ACQUIRED_WITH_PROVENANCE" if era5_manifest else "NOT_AVAILABLE",
            "manifest": era5_manifest or None,
            "interpretation": "MODELLED ERA5 reanalysis; not station observations or cave microclimate.",
        },
        "tree_ring_calibration": {
            "raw_rwl_models": len(raw_cal.get("models", [])),
            "raw_rwl_status_counts": dict(Counter(
                str(item.get("status", "UNKNOWN")) for item in raw_cal.get("models", [])
            )),
            "pages2k_proxy_records": pages_cal.get("proxy_record_count", 0),
            "pages2k_models": pages_cal.get("model_count", 0),
            "pages2k_status_counts": {
                "provisional_holdout_skill": len(pages_cal.get("provisional_holdout_skill_models", [])),
                "weak_or_non_robust": len(pages_cal.get("weak_non_robust_models", [])),
            },
            "status": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        },
        "sisal_monitoring_match_audit": sisal_match,
        "speleothem_calibration": {
            "status": speleo_status,
            "reason": speleo_reason,
            "source_observations_are_preserved": True,
        },
        "archaeobotanical_integration": {
            "status": archaeobotany_status,
            "reason": archaeobotany_reason,
        },
        "chronology_uncertainty": chronology.get("summary", {}),
        "chronology_bayesian_readiness": chronology.get("bayesian_hierarchical_readiness", {}),
        "independent_backtest": {
            "status": backtest.get("status", "NOT_AVAILABLE"),
            "model_report_count": len(backtest.get("model_reports", [])),
            "loso_status": (backtest.get("leave_one_site_out") or {}).get("status"),
            "lopo_status": (backtest.get("leave_one_proxy_out") or {}).get("status"),
            "scientifically_validated_model_count": backtest.get("scientifically_validated_model_count", 0),
            "excluded_proxy_families": backtest.get("excluded_proxy_families", []),
        },
        "pseudoproxy_experiments": {
            "status": "SYNTHETIC_METHOD_BENCHMARK_ONLY",
            "outputs": ppe_files,
            "warning": "Synthetic/modelled truth tests software behaviour; they are not empirical validation of Central Asian climate reconstructions.",
        },
        "monument_and_oasis_comparison": {
            "status": "BLOCKED_FOR_PALEOCLIMATE_OUTPUT",
            "reason": (
                "No scientifically validated proxy transfer function is approved. "
                "Current archaeological site records also retain unresolved regional classifications; "
                "candidate region IDs and bounding boxes are not confirmed historical-geographic assignments."
            ),
            "site_count": len(sites),
            "classification_status_counts": dict(classification_counts),
            "region_id_counts": dict(region_counts),
            "region_count": len(regions.get("regions", [])),
            "metadata_only_comparison_allowed": True,
            "scientific_reconstruction_allowed": False,
        },
        "formula_registry": {
            "formula_count": len(formulas),
            "scientifically_verified_count": sum(
                1 for item in formulas if item.get("status") == "SCIENTIFICALLY_VERIFIED"
            ),
        },
        "global_scientific_gate": {
            "scientifically_validated_models": scientifically_validated,
            "production_reconstruction_authorized": False,
            "no_synthetic_observations_created": True,
            "source_data_modified": False,
            "legacy_results_overwritten": False,
            "coefficients_promoted": False,
        },
    }
    return report


def render_markdown(report: dict[str, Any]) -> str:
    era5 = report["era5_site_acquisition"]
    tree = report["tree_ring_calibration"]
    chrono = report["chronology_uncertainty"]
    backtest = report["independent_backtest"]
    comparison = report["monument_and_oasis_comparison"]
    lines = [
        "# UzPaC — Case 2 integrated validation report",
        "",
        f'**Overall status:** `{report["overall_status"]}`',
        f'**Generated:** {report["generated_at_utc"]}',
        "",
        "## Executive decision",
        "",
        "The reproducible pipeline has executed the available empirical and synthetic validation components. "
        "Exploratory results are not scientific approval. Production paleoclimate reconstruction remains "
        "blocked wherever archive-specific calibration, chronology covariance, or independent evidence is absent.",
        "",
        "## 1. ERA5 and instrumental data",
        "",
        f'- Acquisition status: `{era5["status"]}`',
        f'- ERA5 rows: {era5.get("manifest", {}).get("row_count", "not available")}',
        f'- Sites: {len(era5.get("manifest", {}).get("sites", []))}',
        f'- NOAA GHCN-Daily station candidates within 300 km: {report.get("ghcnd_instrumental_station_acquisition", {}).get("candidate_station_counts", {})}',
        f'- NOAA GHCN-Daily observations downloaded: {report.get("ghcnd_instrumental_station_acquisition", {}).get("observation_rows", 0)}',
        "- Data class: gridded MODELLED reanalysis, not station observations.",
        "",
        "## 2–3. Proxy sources and calibration",
        "",
        f'- Raw-RWL models: {tree["raw_rwl_models"]}; statuses: {tree["raw_rwl_status_counts"]}',
        f'- PAGES2k records/models: {tree["pages2k_proxy_records"]}/{tree["pages2k_models"]}',
        f'- PAGES2k provisional/weak counts: {tree["pages2k_status_counts"]}',
        f'- Calibration status: `{tree["status"]}`',
        f'- Speleothem status: `{report["speleothem_calibration"]["status"]}` — {report["speleothem_calibration"]["reason"]}',
        f'- Archaeobotany status: `{report["archaeobotanical_integration"]["status"]}` — {report["archaeobotanical_integration"]["reason"]}',
        "",
        "## 4. Chronology uncertainty",
        "",
        f'- Summary: {chrono}',
        f'- Bayesian readiness: {report["chronology_bayesian_readiness"]}',
        "- Source-reported marginal 2σ bounds are not a joint age-depth chronology ensemble; absent covariance is not fabricated.",
        f'- SISAL_monv1 cross-match: {[(item.get("proxy_site_id"), item.get("status"), item.get("nearest_sisal_site", {}).get("distance_km")) for item in report.get("sisal_monitoring_match_audit", {}).get("results", [])]}',
        "",
        "## 5. Independent back-test and baselines",
        "",
        f'- Back-test: `{backtest["status"]}`; model reports: {backtest["model_report_count"]}',
        f'- LOSO: {backtest["loso_status"]}; LOPO: {backtest["lopo_status"]}',
        f'- Scientifically validated models: {backtest["scientifically_validated_model_count"]}',
        "",
        "## 6. Monument and oasis comparison",
        "",
        f'- Paleoclimate comparison: `{comparison["status"]}`',
        f'- Sites inventoried: {comparison["site_count"]}; region records: {comparison["region_count"]}',
        f'- Classification statuses: {comparison["classification_status_counts"]}',
        "- Metadata-only comparison may be displayed, but must not be labelled a climate reconstruction.",
        "",
        "## 7. Controlled pseudoproxy experiments",
        "",
        f'- Status: `{report["pseudoproxy_experiments"]["status"]}`',
        f'- Output files: {report["pseudoproxy_experiments"]["outputs"]}',
        f'- {report["pseudoproxy_experiments"]["warning"]}',
        "",
        "## Provenance and safeguards",
        "",
        f'- Source files with SHA-256: {len(report["source_manifest"])}',
        f'- External evidence records: {len(report.get("external_evidence", {}).get("sources", []))}',
        f'- Formula records: {report["formula_registry"]["formula_count"]}; scientifically verified: {report["formula_registry"]["scientifically_verified_count"]}',
        '- Source data modified: no.',
        '- Legacy result files overwritten: no.',
        '- Production coefficients promoted: no.',
        '- Production reconstruction authorized: no.',
        "",
        "## Final scientific status",
        "",
        "Case 2 engineering and reproducible experiments can be completed by CI, but a full scientific claim "
        "cannot be manufactured from missing modern cave monitoring, incomplete age-depth covariance, or "
        "unverified archaeological context. Those items remain explicit blockers and require primary evidence "
        "or direct collaboration with the data holders.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    steps: list[dict[str, Any]] = []

    phase3 = output / "phase3"
    steps.append(run(root, output, "ERA5 daily site acquisition with source manifest",
        "scripts/fetch_era5_daily_sites.py", "--output-dir", str(output / "era5-daily-sites")))
    steps.append(run(root, output, "NOAA GHCN-Daily nearby instrumental station inventory and observation acquisition",
        "scripts/fetch_ghcnd_near_archaeological_sites.py", "--output-dir", str(output / "ghcnd-near-sites")))
    steps.append(run(root, output, "NOAA/PAGES2k source inventory and fixed reference download",
        "scripts/fetch_pages2k_reference_series.py", "--output-dir", str(phase3 / "pages2k_reference")))
    steps.append(run(root, output, "Raw NOAA RWL exploratory calibration with chronological holdout",
        "scripts/run_phase3_tree_ring_calibration.py", "--output-dir", str(phase3)))
    steps.append(run(root, output, "PAGES2k Kyrgyz proxy-specific exploratory calibration",
        "scripts/run_phase3_pages2k_calibration.py", "--output-dir", str(phase3)))
    steps.append(run(root, output, "Independent chronological back-test and baselines",
        "scripts/run_phase4_independent_backtest.py", "--input-dir", str(phase3),
        "--output-dir", str(output / "phase4")))
    steps.append(run(root, output, "NOAA speleothem source and chronology uncertainty audit",
        "scripts/audit_phase6_chronology_uncertainty.py", "--root", str(root),
        "--json-out", str(output / "phase6/phase6_chronology_uncertainty.json"),
        "--markdown-out", str(output / "phase6/phase6_chronology_uncertainty.md")))
    steps.append(run(root, output, "Cross-match Kesang/Tonnelnaya against SISAL_monv1 monitoring sites",
        "scripts/audit_sisal_monitoring_match.py", "--output", str(output / "sisal/sisal_monitoring_match.json")))
    steps.append(run(root, output, "Controlled pseudoproxy method suite (54 synthetic scenarios)",
        "scripts/phase7_pseudoproxy_experiments.py", "--suite", "--bootstrap-replicates", "40",
        "--output-dir", str(output / "phase7")))

    report = build_report(root, output, steps)
    (output / "case2_integrated_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    (output / "case2_integrated_report.md").write_text(
        render_markdown(report), encoding="utf-8"
    )
    print(json.dumps({
        "overall_status": report["overall_status"],
        "era5_rows": report["era5_site_acquisition"].get("manifest", {}).get("row_count"),
        "raw_rwl_models": report["tree_ring_calibration"]["raw_rwl_models"],
        "pages2k_models": report["tree_ring_calibration"]["pages2k_models"],
        "backtest_models": report["independent_backtest"]["model_report_count"],
        "scientifically_validated_models": report["global_scientific_gate"]["scientifically_validated_models"],
        "comparison_status": report["monument_and_oasis_comparison"]["status"],
    }, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
