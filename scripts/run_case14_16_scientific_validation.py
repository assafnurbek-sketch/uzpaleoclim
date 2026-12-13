#!/usr/bin/env python3
"""Read-only Case 14–16 integration of Phase 3/4/6/7 CI evidence."""
from __future__ import annotations
import argparse
import hashlib
import json
import statistics
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

INPUTS = {
    "raw_rwl_calibration": "phase3/calibration_results.json",
    "pages2k_calibration": "phase3/pages2k_calibration_results.json",
    "independent_backtest": "phase4/phase4_independent_backtest.json",
    "chronology_uncertainty": "phase6/phase6-chronology-uncertainty.json",
    "pseudoproxy_suite": "phase7/phase7_ppe_suite.json",
}

def read_json(root: Path, relative: str) -> Any:
    path = root / relative
    if not path.is_file():
        raise FileNotFoundError(f"Required Case 14–16 input is missing: {relative}")
    return json.loads(path.read_text(encoding="utf-8"))

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def status_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    return dict(sorted(Counter(str(row.get("status", "UNSPECIFIED")) for row in rows).items()))

def build_report(input_root: Path) -> dict[str, Any]:
    root = input_root.resolve()
    raw = read_json(root, INPUTS["raw_rwl_calibration"])
    pages = read_json(root, INPUTS["pages2k_calibration"])
    backtest = read_json(root, INPUTS["independent_backtest"])
    chronology = read_json(root, INPUTS["chronology_uncertainty"])
    scenarios = read_json(root, INPUTS["pseudoproxy_suite"])
    raw_models, weak, provisional = raw.get("models"), pages.get("weak_non_robust_models"), pages.get("provisional_holdout_skill_models")
    reports, excluded = backtest.get("model_reports"), backtest.get("excluded_proxy_families")
    if not all(isinstance(v, list) for v in (raw_models, weak, provisional, reports, excluded, scenarios)):
        raise ValueError("Phase 3/4/7 inputs do not match expected report contracts.")
    if not isinstance(chronology.get("summary"), dict):
        raise ValueError("Phase 6 chronology summary is missing.")
    loso, lopo = backtest.get("leave_one_site_out"), backtest.get("leave_one_proxy_out")
    if not isinstance(loso, dict) or not isinstance(lopo, dict):
        raise ValueError("Phase 4 LOSO/LOPO results are missing.")
    if not scenarios:
        raise ValueError("Pseudoproxy suite is empty.")
    fold_rows = [f for m in reports for f in (m.get("chronological_blocked") or {}).get("folds", []) if isinstance(f, dict)]
    fold_skills = [
        f["metrics"]["skill_score_vs_training_climatology"]
        for f in fold_rows
        if isinstance(f.get("metrics"), dict)
        and isinstance(f["metrics"].get("skill_score_vs_training_climatology"), (int, float))
    ]
    coverages = [float(row["interval_coverage_90"]) for row in scenarios
                 if isinstance(row, dict) and isinstance(row.get("interval_coverage_90"), (int, float))]
    if len(coverages) != len(scenarios):
        raise ValueError("Every PPE scenario must contain 90% interval coverage.")
    bayesian = chronology.get("bayesian_hierarchical_readiness", {})
    bayes_status = {str(k): str(v.get("status", "UNSPECIFIED")) for k, v in bayesian.items() if isinstance(v, dict)}
    bayes_blockers = {str(k): list(v.get("blockers", [])) for k, v in bayesian.items() if isinstance(v, dict)}
    validated = (int(raw.get("scientifically_validated_model_count", 0))
                 + int(pages.get("scientifically_validated_model_count", 0))
                 + int(backtest.get("scientifically_validated_model_count", 0)))
    coverage_ok = all(v >= 0.90 for v in coverages)
    blockers = []
    if validated == 0:
        blockers.append("No Phase 3/4 model is scientifically validated.")
    if any(v != "READY" for v in bayes_status.values()):
        blockers.append("Bayesian hierarchical proxy readiness remains blocked.")
    if not coverage_ok:
        blockers.append("Synthetic PPE 90% intervals fail nominal empirical coverage.")
    if excluded:
        blockers.append("Some proxy families remain NOT_ESTIMABLE.")
    hashes = [{"path": p, "sha256": sha256(root / p)} for p in INPUTS.values()]
    return {
        "schema_version": "1.0.0",
        "audit_id": "UZPAC-CASE14-16-INTEGRATED-SCIENTIFIC-VALIDATION",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "audit_mode": "READ_ONLY_CI_ARTIFACT_INTEGRATION",
        "scientific_release_status": "BLOCKED" if blockers else "REVIEW_REQUIRED",
        "scientifically_validated_model_count": validated,
        "case14_instrumental_calibration": {
            "raw_rwl_model_count": len(raw_models),
            "raw_rwl_status_counts": status_counts(raw_models),
            "raw_rwl_calibration_period_ce": raw.get("calibration_period"),
            "raw_rwl_holdout_period_ce": raw.get("primary_validation_period"),
            "pages2k_proxy_record_count": pages.get("proxy_record_count"),
            "pages2k_model_count": pages.get("model_count"),
            "pages2k_scientifically_validated_model_count": pages.get("scientifically_validated_model_count"),
            "pages2k_provisional_holdout_skill_count": len(provisional),
            "pages2k_weak_non_robust_count": len(weak),
            "interpretation": "Instrumental/reanalysis overlap only; raw RWL and standardized PAGES2k trsgi remain separate. Holdout skill does not establish a millennial transfer function."
        },
        "case15_independent_validation": {
            "backtest_status": backtest.get("status"),
            "model_report_count": len(reports),
            "chronological_fold_count": len(fold_rows),
            "folds_with_positive_climatology_skill": sum(v > 0 for v in fold_skills),
            "folds_with_nonpositive_climatology_skill": sum(v <= 0 for v in fold_skills),
            "fold_skill_range": [min(fold_skills), max(fold_skills)] if fold_skills else None,
            "leave_one_site_out": {"status": loso.get("status"), "raw_rwl_result_count": len(loso.get("raw_rwl_results", [])), "pages2k_result_count": len(loso.get("pages2k_results", []))},
            "leave_one_proxy_out": {"status": lopo.get("status"), "eligible_grid_group_count": lopo.get("eligible_grid_groups"), "result_count": len(lopo.get("results", []))},
            "excluded_proxy_families": excluded,
            "interpretation": "Fold skill is diagnostic, not a pooled scientific approval score. Reanalysis targets are not station observations."
        },
        "case16_uncertainty_and_pseudoproxy": {
            "chronology_status": chronology.get("status"),
            "chronology_summary": chronology["summary"],
            "bayesian_readiness": bayes_status,
            "bayesian_blockers": bayes_blockers,
            "pseudoproxy_provenance": "SYNTHETIC/MODELLED",
            "pseudoproxy_scenario_count": len(scenarios),
            "pseudoproxy_interval_coverage_90_range": [min(coverages), max(coverages)],
            "pseudoproxy_interval_coverage_90_mean": statistics.mean(coverages),
            "pseudoproxy_scenarios_meeting_nominal_90pct_coverage": sum(v >= 0.90 for v in coverages),
            "pseudoproxy_nominal_coverage_met": coverage_ok,
            "external_reconstruction_comparison": "NOT_NUMERICALLY_ASSESSED; no eligible like-for-like UzPaC reconstruction is present in these artifacts.",
            "interpretation": "PPE is a controlled synthetic benchmark only. Site-bootstrap interval under-coverage means it is not total reconstruction uncertainty."
        },
        "release_blockers": blockers,
        "source_sha256": hashes,
        "guardrails": [
            "Do not replace missing evidence or calibration coefficients with guessed values.",
            "Do not promote exploratory holdout skill to scientifically validated status.",
            "Keep raw RWL and standardized PAGES2k trsgi source families separate.",
            "Keep ERA5/ERA5-Land reanalysis distinct from station observations.",
            "Never present synthetic PPE as real paleoclimate observations.",
            "Do not convert archaeobotanical remains directly to annual temperature or precipitation.",
            "Do not claim nominal 90% uncertainty coverage when empirical coverage is below nominal.",
            "Do not overwrite source datasets, legacy results, or calibration coefficients."
        ]
    }

def render_markdown(report: dict[str, Any]) -> str:
    a, b, c = report["case14_instrumental_calibration"], report["case15_independent_validation"], report["case16_uncertainty_and_pseudoproxy"]
    lines = [
        "# UzPaC Case 14–16 — Integrated scientific validation", "",
        f"- Created UTC: {report['created_at_utc']}",
        f"- Audit mode: {report['audit_mode']}",
        f"- Scientific release: **{report['scientific_release_status']}**",
        f"- Scientifically validated model count: **{report['scientifically_validated_model_count']}**", "",
        "## Case 14 — Instrumental calibration", "",
        f"- Raw-RWL models: {a['raw_rwl_model_count']} — {a['raw_rwl_status_counts']}",
        f"- PAGES2k: {a['pages2k_proxy_record_count']} proxy records; {a['pages2k_model_count']} tested models; {a['pages2k_scientifically_validated_model_count']} scientifically validated.",
        f"- PAGES2k weak/non-robust: {a['pages2k_weak_non_robust_count']}; provisional holdout-skill: {a['pages2k_provisional_holdout_skill_count']}.", "",
        a["interpretation"], "", "## Case 15 — Independent validation and baselines", "",
        f"- Back-test: {b['backtest_status']}; model reports: {b['model_report_count']}; chronological folds: {b['chronological_fold_count']}.",
        f"- Positive climatology-skill folds: {b['folds_with_positive_climatology_skill']}; non-positive: {b['folds_with_nonpositive_climatology_skill']}.",
        f"- Fold skill range: {b['fold_skill_range']}.",
        f"- LOSO: {b['leave_one_site_out']}.",
        f"- LOPO: {b['leave_one_proxy_out']}.", "", b["interpretation"], "",
        "## Case 16 — Chronology uncertainty and pseudoproxy", "",
        f"- Chronology status: {c['chronology_status']}; reported 2σ coverage: {c['chronology_summary'].get('coverage_fraction')}.",
        f"- Bayesian readiness: {c['bayesian_readiness']}.",
        f"- PPE: {c['pseudoproxy_scenario_count']} synthetic scenarios; empirical 90% interval coverage: {c['pseudoproxy_interval_coverage_90_range']}; mean: {c['pseudoproxy_interval_coverage_90_mean']:.4f}.",
        f"- Scenarios meeting nominal 90% coverage: {c['pseudoproxy_scenarios_meeting_nominal_90pct_coverage']}.",
        f"- External comparison: {c['external_reconstruction_comparison']}.", "", c["interpretation"], "",
        "## Scientific release blockers", ""
    ]
    lines.extend(f"- {item}" for item in report["release_blockers"])
    lines.extend(["", "## Preservation guardrails", ""])
    lines.extend(f"- {item}" for item in report["guardrails"])
    lines.extend(["", "## Input SHA-256", ""])
    lines.extend(f"- {item['path']}: {item['sha256']}" for item in report["source_sha256"])
    return "\n".join(lines) + "\n"

def write_report(report: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    jp, mp = output_dir / "case14_16_integrated_validation.json", output_dir / "case14_16_integrated_validation.md"
    jp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    mp.write_text(render_markdown(report), encoding="utf-8")
    manifest = {"audit_id": report["audit_id"], "source_sha256": report["source_sha256"],
                "outputs": [{"path": p.name, "sha256": sha256(p)} for p in (jp, mp)],
                "manifest_self_hash": "omitted to avoid recursive hashing"}
    (output_dir / "sha256_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = build_report(args.input_root)
    write_report(report, args.output_dir)
    print(f"Case 14–16 report written: {report['scientifically_validated_model_count']} scientifically validated models; release {report['scientific_release_status']}.")

if __name__ == "__main__":
    main()
