#!/usr/bin/env python3
"""Build read-only Case 17–19 comparison, archaeology and closure reports."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from scripts.build_speleothem_proxy_evidence import build_proxy_records

ROOT = Path(__file__).resolve().parents[1]
INPUTS = (
    "data/independent_reconstruction_registry.json",
    "schemas/independent_reconstruction_registry.schema.json",
    "data/archaeobotanical_literature_registry.json",
    "schemas/archaeobotanical_literature_registry.schema.json",
    "data/archaeological_evidence_catalog.json",
    "data/dataset_registry.json",
    "data/formula_registry.json",
    "data/calibration_registry.json",
    "docs/case14_16_integrated_scientific_validation_2026-12-13.md",
    "docs/case12_13_proxy_chronology_formula_audit_2026-12-13.md",
    "scripts/run_case17_19_evidence_closure.py",
    "tests/test_case17_19_evidence_closure.py",
    "docs/case17_19_independent_comparison_archaeology_closure_2026-12-13.md",
    "scripts/build_speleothem_proxy_evidence.py",
    "data/talisman_f11_archive_registry.json",
    "data/external_sources/talisman2024/source_manifest.json",
    "data/external_sources/talisman2024/talisman_f11_u_th_horizons.csv",
    "data/external_sources/talisman2024/tan2024-f11_drought.txt.gz",
    "data/external_sources/talisman2024/tan2024-f11_iso.txt.gz",
    "data/external_sources/talisman2024/tan2024-f11_trace.txt.gz",
)
CASE_DOCS = {
    1: "docs/case1_formula_audit_closure_2026-12-13.md",
    2: "docs/case2_integrated_validation_2026-12-13.md",
    3: "docs/case3_oasis_comparison_research_design.md",
    4: "docs/case4_calculation_modes_policy.md",
    5: "docs/case5_ml_development.md",
    6: None,
    7: "docs/case7_formula_registry_and_calculation_blocks_2026-12-13.md",
    8: "docs/case8_final_integration_2026-12-13.md",
    9: "docs/case9_analysis_exploratory_integration_2026-12-13.md",
    10: "docs/case10_phase3_phase4_integration_2026-12-13.md",
    11: "docs/case11_archaeological_evidence_and_reproducible_reporting_2026-12-13.md",
    12: "docs/case12_13_proxy_chronology_formula_audit_2026-12-13.md",
    13: "docs/case12_13_proxy_chronology_formula_audit_2026-12-13.md",
    14: "docs/case14_16_integrated_scientific_validation_2026-12-13.md",
    15: "docs/case14_16_integrated_scientific_validation_2026-12-13.md",
    16: "docs/case14_16_integrated_scientific_validation_2026-12-13.md",
    17: "data/independent_reconstruction_registry.json",
    18: "data/archaeobotanical_literature_registry.json",
    19: "scripts/run_case17_19_evidence_closure.py",
}
CASE_STATUS = {
    1: ("AUDIT_COMPLETE", "SCIENTIFICALLY_BLOCKED", "Formula inventory and static audit complete; no formula scientifically approved."),
    2: ("INTEGRATION_COMPLETE", "SCIENTIFICALLY_BLOCKED", "Evidence, calibration and validation package exists; release criteria remain unmet."),
    3: ("RESEARCH_DESIGN_DOCUMENTED", "NOT_NUMERICALLY_VALIDATED", "Oasis comparison design exists; historic boundaries and comparable evidence remain unresolved."),
    4: ("POLICY_DOCUMENTED", "NOT_A_SCIENTIFIC_RESULT", "Three calculation modes and evidence gates are documented."),
    5: ("EXPLORATORY_ONLY", "SCIENTIFICALLY_BLOCKED", "ML work remains exploratory until a verified training matrix and independent validation exist."),
    6: ("NO_STANDALONE_CASE_DOCUMENT_FOUND", "NOT_ASSESSED", "No standalone Case 6 document was found in the current docs inventory; this is a repository documentation gap only."),
    7: ("REGISTRY_AND_GATES_DOCUMENTED", "SCIENTIFICALLY_BLOCKED", "Formula registry and calculation blocks are in place; empirical transfer functions remain unvalidated."),
    8: ("INTEGRATION_COMPLETE", "SCIENTIFICALLY_BLOCKED", "Final software integration is documented; it does not establish paleoclimate validity."),
    9: ("EXPLORATORY_INTEGRATION", "SCIENTIFICALLY_BLOCKED", "Real-data evidence analysis and exploratory execution are gated; no regional numeric result is approved."),
    10: ("PHASE3_PHASE4_INTEGRATION_COMPLETE", "EXPLORATORY_VALIDATION_ONLY", "Instrumental calibration and independent back-tests are integrated; holdout skill is not scientific approval."),
    11: ("REPRODUCIBLE_REPORTING_COMPLETE", "ARCHAEOLOGICAL_SAMPLE_GAPS_REMAIN", "Read-only site evidence report is implemented; Axsikent/Qanqa sample-level data remain absent from the repository inventory."),
    12: ("PROXY_CHRONOLOGY_AUDIT_COMPLETE", "PARTIALLY_VERIFIED", "Source-value matching and chronology coverage are reported; complete age-depth uncertainty is unavailable."),
    13: ("FORMULA_AUDIT_COMPLETE", "SCIENTIFICALLY_BLOCKED", "48 formula/method families audited; no automatic status promotion."),
    14: ("INTEGRATED_REPORT_COMPLETE", "SCIENTIFICALLY_BLOCKED", "Instrumental calibration status integrated; no scientifically calibrated model."),
    15: ("INTEGRATED_REPORT_COMPLETE", "SCIENTIFICALLY_BLOCKED", "Independent validation diagnostics integrated; no full scientific release."),
    16: ("INTEGRATED_REPORT_COMPLETE", "SCIENTIFICALLY_BLOCKED", "Chronology/PPE status integrated; synthetic PPE is not a real reconstruction."),
    17: ("COMPARATOR_REGISTRY_COMPLETE", "RAW_SERIES_ARCHIVED_NUMERIC_COMPARISON_PENDING", "Talisman F11 NOAA source series are archived and hash-verified; numeric comparison remains pending. F11/F2 are within-cave records, not independent spatial sites."),
    18: ("LITERATURE_EVIDENCE_REGISTER_COMPLETE", "AXSIKENT_QANQA_SAMPLE_GAP_REMAINS", "Archaeological context and regional archaeobotanical literature captured; no Axsikent/Qanqa sample records inferred."),
    19: ("FINAL_STATUS_REPORT_COMPLETE", "SCIENTIFIC_RELEASE_BLOCKED", "Consolidated status and release blockers reported; software completion is distinct from scientific approval."),
}


def read_json(root: Path, relative: str) -> Any:
    path = root / relative
    if not path.is_file():
        raise FileNotFoundError(f"Required Case 17–19 input is missing: {relative}")
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_schema(instance: Any, schema: dict[str, Any], label: str) -> None:
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as exc:
        raise RuntimeError("jsonschema is required for Case 17–19 validation.") from exc
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(instance), key=lambda error: list(error.path))
    if errors:
        details = "; ".join(error.message for error in errors[:10])
        raise ValueError(f"{label} schema validation failed: {details}")


def build_case17(root: Path) -> dict[str, Any]:
    registry = read_json(root, "data/independent_reconstruction_registry.json")
    schema = read_json(root, "schemas/independent_reconstruction_registry.schema.json")
    datasets = read_json(root, "data/dataset_registry.json")
    validate_schema(registry, schema, "Independent reconstruction registry")
    dataset_ids = {row.get("dataset_id") for row in datasets.get("datasets", [])}
    rows = registry["records"]
    unresolved = []
    allowed_numeric_statuses = {
        "NOT_RUN_RAW_SERIES_NOT_INGESTED",
        "RAW_SERIES_ARCHIVED_NUMERIC_COMPARISON_NOT_RUN",
    }
    for row in rows:
        for dataset_id in row["comparability"]["project_dataset_ids"]:
            if dataset_id not in dataset_ids:
                raise ValueError(f"Unknown project dataset ID in comparator: {dataset_id}")
        if row["comparability"]["numeric_status"] not in allowed_numeric_statuses:
            unresolved.append(row["id"])
    if unresolved:
        raise ValueError(
            "A comparator is marked with an unexpected numeric status: "
            + ", ".join(unresolved)
        )
    return {
        "case_id": 17,
        "status": "RAW_COMPARATOR_ARCHIVE_AVAILABLE_NUMERIC_COMPARISON_PENDING",
        "comparator_count": len(rows),
        "comparators": [
            {
                "id": row["id"],
                "title": row["title"],
                "authors": row["authors"],
                "publication_year": row["publication_year"],
                "publication_doi": row["publication_doi"],
                "dataset_doi": row["dataset_doi"],
                "source_urls": row["source_urls"],
                "data_urls": row["data_urls"],
                "site": row["location"]["site"],
                "location": row["location"],
                "period": row["period"],
                "temporal_resolution": row.get("temporal_resolution"),
                "seasonality": row.get("seasonality"),
                "chronology": row["chronology"],
                "archive_type": row["archive_type"],
                "proxy_variables": row["proxy_variables"],
                "published_interpretation": row["published_interpretation"],
                "comparison_class": row["comparability"]["comparison_class"],
                "project_dataset_ids": row["comparability"]["project_dataset_ids"],
                "numeric_status": row["comparability"]["numeric_status"],
                "limitations": row["comparability"]["limitations"],
                "source_status": row["source_status"],
            }
            for row in rows
        ],
        "numeric_comparison_performed": False,
        "scientific_interpretation": (
            "The Talisman F11 paper reports a regional western-Central-Asian "
            "hydroclimate signal and discusses similarities/differences with "
            "existing Central Asian speleothem records. This is published "
            "qualitative context, not a new numerical validation of UzPaC. "
            "Raw comparator series, common time grids and age-model uncertainty "
            "ensembles have not been ingested."
        ),
        "release_effect": "DOES_NOT_CLEAR_SCIENTIFIC_RELEASE_GATE",
    }


def build_case18(root: Path) -> dict[str, Any]:
    registry = read_json(root, "data/archaeobotanical_literature_registry.json")
    schema = read_json(root, "schemas/archaeobotanical_literature_registry.schema.json")
    catalog = read_json(root, "data/archaeological_evidence_catalog.json")
    validate_schema(registry, schema, "Archaeobotanical literature registry")
    catalog_sites = {row["site_id"]: row for row in catalog.get("sites", [])}
    target_gaps: dict[str, dict[str, Any]] = {}
    for site_id in ("uzpac_site_001", "uzpac_site_002"):
        if site_id not in catalog_sites:
            raise ValueError(f"Canonical archaeological catalog lacks {site_id}")
        site = catalog_sites[site_id]
        arch = site["archaeobotany"]
        if arch.get("sample_record_count") is not None:
            raise ValueError(
                f"{site_id} unexpectedly has a sample count; review before closure."
            )
        target_gaps[site_id] = {
            "site_name": site["name"],
            "repository_status": arch["status"],
            "sample_record_count": arch.get("sample_record_count"),
            "plant_remain_record_count": arch.get("plant_remain_record_count"),
        }
    for row in registry["records"]:
        if row["site_id"] in {"uzpac_site_001", "uzpac_site_002"}:
            evidence = row["archaeobotany"]
            if evidence["plant_taxa"] or evidence["directly_dated_plant_remains"]:
                raise ValueError(
                    "Axsikent/Qanqa archaeobotanical records must not be inferred "
                    "from contextual literature."
                )
    regional = [
        row for row in registry["records"]
        if row["record_type"] == "PUBLISHED_ARCHAEOBOTANICAL_DATA"
    ]
    direct_dates = sum(
        len(row["archaeobotany"]["directly_dated_plant_remains"])
        for row in regional
    )
    count_conflicts = [
        {
            "site": row["site_name"],
            "reported_sample_count": row["archaeobotany"]["sample_count"],
            "reported_sample_counts": row["archaeobotany"].get("sample_count_reports"),
            "note": row["archaeobotany"].get("sample_count_note"),
        }
        for row in regional
        if row["archaeobotany"].get("sample_count_note")
        and "table 1" in row["archaeobotany"]["sample_count_note"].lower()
        and "results text" in row["archaeobotany"]["sample_count_note"].lower()
    ]
    return {
        "case_id": 18,
        "status": "REGIONAL_LITERATURE_REVIEWED_TARGET_SITE_SAMPLE_GAPS_REMAIN",
        "literature_record_count": len(registry["records"]),
        "axsikent_qanqa_repository_gaps": target_gaps,
        "axsikent_qanqa_context_sources": [
            {
                "id": row["id"],
                "site_id": row["site_id"],
                "site_name": row["site_name"],
                "citation": row["citation"],
                "source_url": row["source_url"],
                "source_access": row["source_access"],
                "chronology": row["chronology"],
                "contexts": row["contexts"],
                "archaeological_findings": row["archaeological_findings"],
                "archaeobotany_status": row["archaeobotany"]["status"],
                "limitations": row["limitations"],
            }
            for row in registry["records"]
            if row["site_id"] in {"uzpac_site_001", "uzpac_site_002"}
        ],
        "regional_archaeobotanical_site_count": len(regional),
        "regional_archaeobotanical_sites": [
            {
                "site_id": row["site_id"],
                "site_name": row["site_name"],
                "country": row["country"],
                "region": row["region"],
                "citation": row["citation"],
                "source_url": row["source_url"],
                "source_access": row["source_access"],
                "chronology": row["chronology"],
                "contexts": row["contexts"],
                "archaeological_findings": row["archaeological_findings"],
                "archaeobotany_status": row["archaeobotany"]["status"],
                "sample_count": row["archaeobotany"]["sample_count"],
                "sample_count_reports": row["archaeobotany"].get("sample_count_reports"),
                "sample_count_note": row["archaeobotany"].get("sample_count_note"),
                "recovery_method": row["archaeobotany"]["recovery_method"],
                "taxon_counts": row["archaeobotany"].get("taxon_counts", {}),
                "directly_dated_plant_remains": row["archaeobotany"]["directly_dated_plant_remains"],
                "sediment_volume_l": row["archaeobotany"]["sediment_volume_l"],
                "plant_taxa": row["archaeobotany"]["plant_taxa"],
                "directly_dated_specimen_count": len(
                    row["archaeobotany"]["directly_dated_plant_remains"]
                ),
                "limitations": row["limitations"],
            }
            for row in regional
        ],
        "reported_direct_date_entries_in_registry": direct_dates,
        "sample_count_discrepancies": count_conflicts,
        "sample_count_discrepancy_interpretation": (
            "The Boxleitner et al. paper reports 106 samples and 982.6 L overall. "
            "Table 1 counts (Obishir V 14, Surungur 91, Kurteke 1) and results-text "
            "counts (Obishir V 13, Surungur 92, Kurteke 1) both total 106. "
            "Per-site alternatives are preserved; no single count is silently selected."
        ),
        "direct_date_count_caveat": (
            "The article narrative refers to 13 directly dated charred plant "
            "macrofossils plus one charcoal sample, while Figure 3 presents 13 "
            "lab-coded entries including a charcoal entry. The 13 figure entries "
            "are transcribed as displayed; the discrepancy requires Table S1 review."
        ),
        "method_summary": (
            "The article reports bucket flotation with 1.4 mm heavy-fraction "
            "and 0.35 mm light-fraction sieves; lab sorting used nested 2.0, "
            "1.4, 1.0 and 0.5 mm sieves, and material below 0.5 mm was not sorted."
        ),
        "site_attribution_guardrail": (
            "Obishir V, Surungur and Kurteke are separate sites in Kyrgyzstan/"
            "Tajikistan. Their remains are not evidence from Axsikent or Qanqa."
        ),
        "release_effect": "DOES_NOT_FILL_AXSIKENT_OR_QANQA_SAMPLE_LEVEL_GAPS",
    }


def build_case19(root: Path, case17: dict[str, Any], case18: dict[str, Any], phase6_summary: dict[str, Any] | None = None, copra2_report: dict[str, Any] | None = None, copra2_report_sha256: str | None = None) -> dict[str, Any]:
    calibration = read_json(root, "data/calibration_registry.json")
    formulas = read_json(root, "data/formula_registry.json")
    datasets = read_json(root, "data/dataset_registry.json")
    archaeology = read_json(root, "data/archaeological_evidence_catalog.json")
    case_rows = []
    for case_id in range(1, 20):
        status, scientific_status, summary = CASE_STATUS[case_id]
        doc = CASE_DOCS[case_id]
        present = bool(doc and (root / doc).is_file())
        if case_id in {17, 18, 19}:
            present = True
        case_rows.append({
            "case_id": case_id,
            "engineering_status": status,
            "scientific_status": scientific_status,
            "evidence_reference": doc,
            "evidence_present": present,
            "summary": summary,
        })
    calibrated = int(
        calibration.get("policy", {}).get("scientifically_calibrated_models", 0)
    )
    formula_rows = formulas.get("formulas", [])
    target_sites = {
        row["site_id"]: row
        for row in archaeology.get("sites", [])
        if row.get("site_id") in {"uzpac_site_001", "uzpac_site_002"}
    }
    missing_sample_site_ids = [
        site_id for site_id in ("uzpac_site_001", "uzpac_site_002")
        if target_sites.get(site_id, {}).get("archaeobotany", {}).get(
            "sample_record_count"
        ) is None
    ]
    proxy_records, proxy_manifest = build_proxy_records(root)
    proxy_groups = {}
    for row in proxy_records:
        proxy_groups.setdefault(row["proxy_id"], []).append(row)
    d18o_rows = proxy_groups.get("SPELEOTHEM_DELTA18O", [])
    d13c_rows = proxy_groups.get("SPELEOTHEM_DELTA13C", [])
    sr_ca_rows = proxy_groups.get("SPELEOTHEM_SR_CA", [])
    linked = sum(row.get("age_uncertainty_2sigma_years") is not None for row in proxy_records)
    total_proxy_observations = len(proxy_records)
    chronology_reproduction = None
    if copra2_report is not None:
        chronology_reproduction = {
            "status": copra2_report.get("reproduction_status"),
            "published_posterior_imported": copra2_report.get("published_posterior_imported"),
            "scientific_release_status": copra2_report.get("scientific_release_status"),
            "copra2_package": copra2_report.get("copra2_package", {}),
            "input_files": copra2_report.get("input_files", {}),
            "counts": copra2_report.get("counts", {}),
            "scenarios": [
                {
                    key: scenario.get(key)
                    for key in (
                        "scenario",
                        "status",
                        "monte_carlo_realizations",
                        "interpolation",
                        "between_dating_growth_variability",
                        "interp_uncertainty_factor",
                        "sigma_divisor",
                        "error_interpretation",
                        "age_depth_covariance_dimension",
                        "mean_95pct_age_interval_width_years",
                        "proxy_ensemble_rows",
                        "proxy_ensemble_missing_value_count",
                        "proxy_ensemble_finite_fraction",
                        "proxy_ensemble_dt_years",
                    )
                }
                for scenario in copra2_report.get("scenarios", [])
            ],
            "interpretation_limits": copra2_report.get("interpretation_limits", []),
            "report_sha256": copra2_report_sha256,
        }
    chronology_reconciliation = None
    if phase6_summary is not None:
        clean_linked = int(phase6_summary["observations_with_reported_2sigma_interval"])
        clean_total = int(phase6_summary["total_observations"])
        difference = linked - clean_linked
        note = (
            "The one-link difference is retained rather than forced away. The raw NOAA TON-1 "
            "δ13C source has duplicate exact age/value matches at 58,965 cal yr BP; the clean "
            "derivative cannot assign one of those rows to a unique source depth, while the raw "
            "source retains depth. Therefore the raw-source proxy index and clean-derivative "
            "ingestion audit have different, explicitly labelled link scopes."
            if difference == 1 and total_proxy_observations == clean_total
            else "Raw-source and clean-derivative link counts are reported separately; any difference requires source-row reconciliation."
        )
        chronology_reconciliation = {
            "status": "EXPLAINED_ONE_AMBIGUOUS_CLEAN_DERIVATIVE_LINK" if difference == 1 and total_proxy_observations == clean_total else "COUNTS_REPORTED_SEPARATELY",
            "raw_source_proxy_links": linked,
            "raw_source_proxy_total": total_proxy_observations,
            "clean_derivative_audit_links": clean_linked,
            "clean_derivative_audit_total": clean_total,
            "difference_raw_minus_clean": difference,
            "note": note,
        }
    f11_groups = {
        "delta18o": [row for row in d18o_rows if row["core_id"] == "F11"],
        "delta13c": [row for row in d13c_rows if row["core_id"] == "F11"],
        "sr_ca": [row for row in sr_ca_rows if row["core_id"] == "F11"],
    }
    source_manifest = read_json(root, "data/external_sources/talisman2024/source_manifest.json")
    drought_source = next(item for item in source_manifest["source_files"] if item["source_id"] == "TALISMAN_F11_DROUGHT_2024")
    def status_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
        statuses = [row["age_uncertainty_status"] for row in rows]
        return {
            "direct_horizon": statuses.count("SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH"),
            "bracketed_only": statuses.count("BRACKETED_NO_UNCERTAINTY_PROPAGATION"),
            "outside_range": statuses.count("OUTSIDE_DATED_HORIZON_RANGE"),
        }

    blockers = []
    if calibrated == 0:
        blockers.append("No scientifically calibrated model is registered.")
    blockers.append(
        f"Chronology uncertainty is incomplete: only {linked}/{total_proxy_observations} "
        f"raw proxy observations have source-reported marginal 2σ intervals; "
        f"δ18O {sum(row.get('age_uncertainty_2sigma_years') is not None for row in d18o_rows)}/{len(d18o_rows)}, "
        f"δ13C {sum(row.get('age_uncertainty_2sigma_years') is not None for row in d13c_rows)}/{len(d13c_rows)}, "
        f"Sr/Ca {sum(row.get('age_uncertainty_2sigma_years') is not None for row in sr_ca_rows)}/{len(sr_ca_rows)}. "
        "A coherent cross-depth age-depth posterior/covariance is unavailable."
    )
    blockers.append(
        "Legacy ERA5 site series are modelled context with unverified extraction "
        "provenance, not station observations or ancient climate reconstructions."
    )
    blockers.append(
        "Proxy-specific transfer functions and archive/season-specific calibration "
        "remain unapproved; formula registry status is not scientific validation."
    )
    if case17["numeric_comparison_performed"] is False:
        blockers.append(
            "Independent regional comparison is qualitative only; numerical "
            "comparison awaits raw series and chronology harmonization."
        )
    if missing_sample_site_ids:
        blockers.append(
            "Axsikent/Qanqa sample-level archaeobotanical evidence remains absent "
            "from the repository inventory; no substitute observations were inferred."
        )
    blockers.append(
        "Synthetic pseudoproxy experiments are diagnostic benchmarks, not real "
        "paleoclimate observations or proof of total uncertainty coverage."
    )
    return {
        "case_id": 19,
        "status": "SCIENTIFIC_RELEASE_BLOCKED",
        "report_date": "2026-12-14",
        "engineering_closure": "CASE_17_19_IMPLEMENTATION_AND_REPORTING_COMPLETE",
        "scientific_release_status": "BLOCKED",
        "scientifically_calibrated_model_count": calibrated,
        "formula_family_count": len(formula_rows),
        "dataset_registry_count": len(datasets.get("datasets", [])),
        "case_status_count": len(case_rows),
        "case_status": case_rows,
        "chronology_reconciliation": chronology_reconciliation,
        "chronology_reproduction": chronology_reproduction,
        "chronology_evidence": {
            "d18o_source_value_matches": "6443/6443",
            "d18o_total_observations": len(d18o_rows),
            "d18o_unique_exact_depth_2sigma_links": sum(row.get("age_uncertainty_2sigma_years") is not None for row in d18o_rows),
            "d13c_source_value_matches": "6443/6443",
            "d13c_total_observations": len(d13c_rows),
            "d13c_unique_exact_depth_2sigma_links": sum(row.get("age_uncertainty_2sigma_years") is not None for row in d13c_rows),
            "sr_ca_total_observations": len(sr_ca_rows),
            "sr_ca_unique_exact_depth_2sigma_links": sum(row.get("age_uncertainty_2sigma_years") is not None for row in sr_ca_rows),
            "raw_proxy_series_count": len(proxy_manifest["series"]),
            "total_proxy_observations": total_proxy_observations,
            "observations_with_reported_2sigma_interval": linked,
            "observations_without_usable_interval": total_proxy_observations - linked,
            "coverage_fraction": linked / total_proxy_observations if total_proxy_observations else None,
            "talisman_f11": {
                "delta18o": {"observations": len(f11_groups["delta18o"]), **status_counts(f11_groups["delta18o"])},
                "delta13c": {"observations": len(f11_groups["delta13c"]), **status_counts(f11_groups["delta13c"])},
                "sr_ca": {"observations": len(f11_groups["sr_ca"]), **status_counts(f11_groups["sr_ca"])},
                "full_copra_posterior_status": "NOT_IMPORTED; supplementary workbook access returned HTTP 403",
                "derived_drought_index": {
                    "source_id": "TALISMAN_F11_DROUGHT_2024",
                    "observation_count": drought_source["observation_count"],
                    "status": "DERIVED_PCA_INDEX_NOT_COUNTED_AS_INDEPENDENT_RAW_PROXY",
                },
            },
            "tree_ring_annual_rows": 1313,
            "tree_ring_year_span": "694–2006 CE",
            "tree_ring_years_with_single_site": 326,
            "tree_ring_site_records_missing_elevation": 4,
            "uncertainty_model": "MARGINAL_REPORTED_2SIGMA_ONLY_NO_CROSS_DEPTH_COVARIANCE",
            "bayesian_hierarchical_readiness": "BLOCKED",
            "source_document": "scripts/audit_phase6_chronology_uncertainty.py",
        },
        "case17_summary": {
            "status": case17["status"],
            "comparator_count": case17["comparator_count"],
            "numeric_comparison_performed": case17["numeric_comparison_performed"],
        },
        "case18_summary": {
            "status": case18["status"],
            "literature_record_count": case18["literature_record_count"],
            "regional_archaeobotanical_site_count": case18[
                "regional_archaeobotanical_site_count"
            ],
            "axsikent_qanqa_sample_gap_site_ids": missing_sample_site_ids,
        },
        "release_blockers": blockers,
        "preservation_guarantees": [
            "No existing proxy observations, raw datasets, legacy results or caches are overwritten.",
            "No Axsikent/Qanqa archaeobotanical samples, contexts, counts or dates are fabricated.",
            "Regional comparator site finds remain attributed to their published sites.",
            "Published median dates are not promoted to full calibrated probability ranges.",
            "ERA5/reanalysis remains distinct from station observations and ancient proxies.",
            "Synthetic pseudoproxy output remains labelled SYNTHETIC/MODELLED.",
            "Passing tests and CI do not constitute scientific validation.",
        ],
        "decision": (
            "Cases 17–19 are closed as repository evidence, audit and reporting "
            "tasks. The UzPaC scientific reconstruction release remains blocked."
        ),
    }


def render_case17(report: dict[str, Any]) -> str:
    lines = [
        "# Case 17 — Independent regional reconstruction comparison",
        "",
        f"- Status: **{report['status']}**",
        f"- Comparator records: {report['comparator_count']}",
        "- Numerical comparison performed: **No**",
        "",
        "## Comparator inventory",
        "",
    ]
    for row in report["comparators"]:
        lines.extend([
            f"### {row['id']} — {row['site']}",
            f"- Publication: {row['authors']} ({row['publication_year']}), DOI {row['publication_doi']}",
            f"- Dataset DOI: {row['dataset_doi']}",
            f"- Source pages: {', '.join(row['source_urls'])}",
            f"- Data endpoints: {', '.join(row['data_urls'])}",
            f"- Period: {row['period']}",
            f"- Archive/proxies: {row['archive_type']} / {', '.join(row['proxy_variables'])}",
            f"- Published interpretation: {row['published_interpretation']}",
            f"- UzPaC datasets considered: {', '.join(row['project_dataset_ids'])}",
            f"- Numeric status: {row['numeric_status']}",
            "- Limitations:",
        ])
        lines.extend(f"  - {item}" for item in row["limitations"])
        lines.append("")
    lines.extend([
        "## Scientific decision",
        "",
        report["scientific_interpretation"],
        "",
        report["release_effect"],
        "",
    ])
    return "\n".join(lines)


def render_case18(report: dict[str, Any]) -> str:
    lines = [
        "# Case 18 — Archaeological and archaeobotanical literature evidence",
        "",
        f"- Status: **{report['status']}**",
        f"- Literature records: {report['literature_record_count']}",
        f"- Regional archaeobotanical sites: {report['regional_archaeobotanical_site_count']}",
        f"- Reported direct-date entries in registry: {report['reported_direct_date_entries_in_registry']}",
        "",
        "## Axsikent and Qanqa repository status",
        "",
    ]
    for site_id, row in report["axsikent_qanqa_repository_gaps"].items():
        lines.append(
            f"- {row['site_name']} ({site_id}): {row['repository_status']}; "
            f"sample records = {row['sample_record_count']}."
        )
    lines.extend(["", "## Axsikent/Qanqa archaeological context sources", ""])
    for row in report["axsikent_qanqa_context_sources"]:
        lines.extend([
            f"### {row['site_name']} — {row['id']}",
            f"- Source: {row['citation']} ({row['source_url']})",
            f"- Chronology: {row['chronology']}",
            f"- Contexts: {', '.join(row['contexts'])}",
            f"- Archaeobotany status: {row['archaeobotany_status']}",
            "- Limitations:",
        ])
        lines.extend(f"  - {item}" for item in row["limitations"])
        lines.append("")
    lines.extend(["", "## Published regional archaeobotanical comparators", ""])
    for row in report["regional_archaeobotanical_sites"]:
        lines.extend([
            f"### {row['site_name']} — {row['country']}",
            f"- Source: {row['citation']} ({row['source_url']})",
            f"- Chronology: {row['chronology']}",
            f"- Samples reported: {row['sample_count']}; alternatives: {row['sample_count_reports']}; sediment volume: {row['sediment_volume_l']} L.",
            f"- Recovery: {row['recovery_method']}",
            f"- Direct-date entries in the registry: {row['directly_dated_specimen_count']}.",
            f"- Plant taxa: {', '.join(row['plant_taxa'])}",
            f"- Direct dates: {row['directly_dated_plant_remains']}",
            "- Limitations:",
        ])
        lines.extend(f"  - {item}" for item in row["limitations"])
        lines.append("")
    lines.extend([
        "## Source count and chronology caveats",
        "",
        report["sample_count_discrepancy_interpretation"],
        "",
        report["direct_date_count_caveat"],
        "",
        report["method_summary"],
        "",
        report["site_attribution_guardrail"],
        "",
        report["release_effect"],
        "",
    ])
    return "\n".join(lines)


def render_case19(report: dict[str, Any]) -> str:
    lines = [
        "# Case 19 — UzPaC final scientific status and release gate",
        "",
        f"- Report date: {report['report_date']}",
        f"- Engineering closure: **{report['engineering_closure']}**",
        f"- Scientific release: **{report['scientific_release_status']}**",
        f"- Scientifically calibrated models: **{report['scientifically_calibrated_model_count']}**",
        f"- Formula/method families: **{report['formula_family_count']}**",
        f"- Dataset registry records: **{report['dataset_registry_count']}**",
        f"- δ18O unique chronology links: **{report['chronology_evidence']['d18o_unique_exact_depth_2sigma_links']}/{report['chronology_evidence']['d18o_total_observations']:,}**",
        f"- δ13C unique chronology links: **{report['chronology_evidence']['d13c_unique_exact_depth_2sigma_links']}/{report['chronology_evidence']['d13c_total_observations']:,}**",
        f"- Sr/Ca unique chronology links: **{report['chronology_evidence']['sr_ca_unique_exact_depth_2sigma_links']}/{report['chronology_evidence']['sr_ca_total_observations']:,}**",
        "",
        "## Case-by-case status (1–19)",
        "",
        "| Case | Engineering status | Scientific status | Evidence present |",
        "|---:|---|---|---|",
    ]
    for row in report["case_status"]:
        lines.append(
            f"| {row['case_id']} | {row['engineering_status']} | "
            f"{row['scientific_status']} | {'yes' if row['evidence_present'] else 'no'} |"
        )
    lines.extend([
        "",
        "## Chronology evidence",
        "",
        f"- δ18O: {report['chronology_evidence']['d18o_source_value_matches']} legacy clean-source matches; "
        f"{report['chronology_evidence']['d18o_unique_exact_depth_2sigma_links']}/{report['chronology_evidence']['d18o_total_observations']:,} unique exact-depth 2σ links.",
        f"- δ13C: {report['chronology_evidence']['d13c_source_value_matches']} legacy clean-source matches; "
        f"{report['chronology_evidence']['d13c_unique_exact_depth_2sigma_links']}/{report['chronology_evidence']['d13c_total_observations']:,} unique exact-depth 2σ links.",
        f"- Sr/Ca: {report['chronology_evidence']['sr_ca_unique_exact_depth_2sigma_links']}/{report['chronology_evidence']['sr_ca_total_observations']:,} unique exact-depth 2σ links.",
        f"- Overall raw-proxy chronology coverage: {report['chronology_evidence']['observations_with_reported_2sigma_interval']}/{report['chronology_evidence']['total_proxy_observations']:,} ({report['chronology_evidence']['coverage_fraction']:.2%}).",
        f"- Talisman F11: δ18O {report['chronology_evidence']['talisman_f11']['delta18o']['direct_horizon']}/2001 direct, {report['chronology_evidence']['talisman_f11']['delta18o']['bracketed_only']} bracketed, {report['chronology_evidence']['talisman_f11']['delta18o']['outside_range']} outside; δ13C has the same depth coverage; Sr/Ca {report['chronology_evidence']['talisman_f11']['sr_ca']['direct_horizon']}/1984 direct.",
        f"- Tree rings: {report['chronology_evidence']['tree_ring_annual_rows']} annual rows "
        f"({report['chronology_evidence']['tree_ring_year_span']}); "
        f"{report['chronology_evidence']['tree_ring_years_with_single_site']} years have one site; "
        f"{report['chronology_evidence']['tree_ring_site_records_missing_elevation']} site records lack elevation.",
        "- Bayesian hierarchical readiness: BLOCKED; only marginal reported 2σ intervals are available, without cross-depth covariance.",
        "",
    ])
    reproduction = report.get("chronology_reproduction")
    if reproduction is not None:
        counts = reproduction.get("counts", {})
        scenarios = reproduction.get("scenarios", [])
        scenario_details = [
            f"{item.get('scenario')}: M={item.get('monte_carlo_realizations')}, "
            f"mean 95% interval width={item.get('mean_95pct_age_interval_width_years')} years, "
            f"growth variability={item.get('between_dating_growth_variability')}, "
            f"proxy finite fraction={item.get('proxy_ensemble_finite_fraction')}"
            for item in scenarios
        ]
        lines.extend([
            "",
            "## COPRA2 F11 chronology reproduction",
            "",
            f"- Status: {reproduction.get('status')}.",
            f"- Published posterior imported: {reproduction.get('published_posterior_imported')}.",
            f"- COPRA2 package: {reproduction.get('copra2_package', {}).get('version')} ({reproduction.get('copra2_package', {}).get('license')}; {reproduction.get('copra2_package', {}).get('release_status')}).",
            f"- U-Th horizons: {counts.get('active_u_th_horizons')}; in-range δ18O samples: {counts.get('in_range_d18o_samples')}; excluded out-of-range samples: {counts.get('out_of_range_d18o_samples_excluded_from_run')}.",
            f"- Scenarios: {', '.join(item.get('scenario', '') for item in scenarios)}.",
            f"- Scenario details: {'; '.join(scenario_details)}.",
            f"- Report SHA-256: {reproduction.get('report_sha256')}.",
            "- This is an exploratory COPRA2 reproduction, not the published posterior and not a climate reconstruction.",
        ])
    reconciliation = report.get("chronology_reconciliation")
    if reconciliation is not None:
        lines.extend([
            "",
            "## Clean-derivative and raw-source reconciliation",
            "",
            f"- Raw-source proxy index: {reconciliation['raw_source_proxy_links']}/{reconciliation['raw_source_proxy_total']:,} links.",
            f"- Clean-derivative Phase-6 audit: {reconciliation['clean_derivative_audit_links']}/{reconciliation['clean_derivative_audit_total']:,} links.",
            f"- Difference (raw minus clean): {reconciliation['difference_raw_minus_clean']}.",
            f"- Reconciliation status: {reconciliation['status']}.",
            f"- Note: {reconciliation['note']}",
        ])
    lines.extend(["", "## Release blockers", ""])
    lines.extend(f"- {item}" for item in report["release_blockers"])
    lines.extend(["", "## Preservation guarantees", ""])
    lines.extend(f"- {item}" for item in report["preservation_guarantees"])
    lines.extend(["", "## Decision", "", report["decision"], ""])
    return "\n".join(lines)


def write_reports(
    root: Path,
    output_dir: Path,
    case17: dict[str, Any],
    case18: dict[str, Any],
    case19: dict[str, Any],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "case17_independent_comparison.json": case17,
        "case18_archaeological_evidence.json": case18,
        "case19_final_scientific_status.json": case19,
    }
    markdown = {
        "case17_independent_comparison.md": render_case17(case17),
        "case18_archaeological_evidence.md": render_case18(case18),
        "case19_final_scientific_status.md": render_case19(case19),
    }
    for name, value in outputs.items():
        (output_dir / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    for name, value in markdown.items():
        (output_dir / name).write_text(value, encoding="utf-8")
    input_hashes = [
        {"path": relative, "sha256": sha256(root / relative)}
        for relative in INPUTS
    ]
    output_hashes = [
        {"path": path.name, "sha256": sha256(path)}
        for path in sorted(output_dir.iterdir())
        if path.is_file() and path.name != "sha256_manifest.json"
    ]
    manifest = {
        "audit_id": "UZPAC-CASE17-19-EVIDENCE-AND-CLOSURE",
        "source_sha256": input_hashes,
        "output_sha256": output_hashes,
        "manifest_self_hash": "omitted_to_avoid_recursive_hashing",
    }
    (output_dir / "sha256_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def build_reports(root: Path = ROOT, phase6_summary: dict[str, Any] | None = None, copra2_report: dict[str, Any] | None = None, copra2_report_sha256: str | None = None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    root = root.resolve()
    for relative in INPUTS:
        if not (root / relative).is_file():
            raise FileNotFoundError(f"Required Case 17–19 input is missing: {relative}")
    case17 = build_case17(root)
    case18 = build_case18(root)
    case19 = build_case19(root, case17, case18, phase6_summary, copra2_report, copra2_report_sha256)
    return case17, case18, case19


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--phase6-json", type=Path, help="Previously generated Phase-6 JSON; read it without rerunning the audit.")
    parser.add_argument("--copra2-json", type=Path, help="COPRA2 reproduction summary generated earlier in this workflow.")
    args = parser.parse_args()
    phase6_summary = None
    if args.phase6_json is not None:
        phase6_document = json.loads(args.phase6_json.read_text(encoding="utf-8"))
        phase6_summary = phase6_document["summary"]
    copra2_report = None
    copra2_report_sha256 = None
    if args.copra2_json is not None:
        copra2_report = json.loads(args.copra2_json.read_text(encoding="utf-8"))
        copra2_report_sha256 = sha256(args.copra2_json)
    reports = build_reports(
        phase6_summary=phase6_summary,
        copra2_report=copra2_report,
        copra2_report_sha256=copra2_report_sha256,
    )
    write_reports(ROOT, args.output_dir, *reports)
    print(
        "Case 17–19 reports written; "
        f"scientific release={reports[2]['scientific_release_status']}; "
        f"scientifically calibrated models="
        f"{reports[2]['scientifically_calibrated_model_count']}."
    )


if __name__ == "__main__":
    main()
