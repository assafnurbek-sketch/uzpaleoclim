"""Evidence-led dataset, formula, runtime, ML and Bayesian status report."""
from __future__ import annotations

import glob
import json
from pathlib import Path
from typing import Any

from uzpac.science.exploratory_execution import (
    EXPLORATORY_ALLOWLIST,
    IMPLEMENTED_FORMULAS,
    _HANDLERS,
)

ROOT = Path(__file__).resolve().parents[2]


def _load(relative: str) -> dict[str, Any]:
    path = (ROOT / relative).resolve()
    if ROOT not in path.parents or not path.is_file():
        raise ValueError(f"Required registry is unavailable: {relative}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Registry must contain a JSON object: {relative}")
    return value


def _dataset_review(
    item: dict[str, Any],
    file_audits: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    declared = str(item.get("status", "STATUS_NOT_RECORDED"))
    raw_path = str(item.get("path", "")).strip()
    if not raw_path:
        matches: list[str] = []
    elif ":" in raw_path or raw_path.startswith("CI artifact:"):
        matches = []
    else:
        matches = sorted(glob.glob(str(ROOT / raw_path), recursive=True))

    lowered = declared.casefold()
    if any(token in lowered for token in (
        "not_verified", "not_eligible", "invalid_or_stale", "candidate_source_not_yet_ingested",
        "source_metadata_review_required", "reference_and_units_required",
        "source_specific_metadata_required",
    )):
        review_status = "NOT_VERIFIED"
    elif "partially_verified" in lowered or "published_evidence_inventory" in lowered:
        review_status = "PARTIALLY_VERIFIED"
    elif "exact_noaa_match" in lowered or "noaa_named_column" in lowered or "noaa_metadata_parser" in lowered:
        review_status = "PARTIALLY_VERIFIED"
    elif "implemented" in lowered or "inventory_present" in lowered:
        review_status = "PARTIALLY_VERIFIED"
    else:
        review_status = "NOT_VERIFIED"

    if item.get("region_id"):
        regional_link = {
            "status": "REGISTERED_REGION_LINK",
            "region_id": item["region_id"],
        }
    elif item.get("site") or item.get("site_id"):
        regional_link = {
            "status": "SITE_IDENTIFIED_REGION_NOT_CONFIRMED",
            "site": item.get("site") or item.get("site_id"),
        }
    elif item.get("domain") in {"solar_forcing", "volcanic_forcing", "volcanic_stratospheric_aerosol"}:
        regional_link = {"status": "NOT_LOCAL_REGIONAL_PROXY"}
    else:
        regional_link = {"status": "NOT_ESTABLISHED"}

    audit_rows = [
        file_audits[Path(path).relative_to(ROOT).as_posix()]
        for path in matches
        if Path(path).relative_to(ROOT).as_posix() in file_audits
    ]
    file_quality = {
        "audited_file_count": len(audit_rows),
        "not_verified_file_count": sum(1 for row in audit_rows if row.get("audit_status") == "NOT_VERIFIED"),
        "parse_failure_count": sum(1 for row in audit_rows if row.get("parse_status") == "FAIL"),
        "flags": sorted({flag for row in audit_rows for flag in row.get("flags", [])}),
        "examples": [
            {
                "path": row.get("path"),
                "audit_status": row.get("audit_status"),
                "parse_status": row.get("parse_status"),
                "flags": row.get("flags", []),
            }
            for row in audit_rows[:8]
        ],
    }
    if not audit_rows:
        file_quality["note"] = (
            "No file-level data/ scan applies to this registry path; use its source-specific audit fields."
            if matches else "No matching repository file; this may be an external CI artifact or an un-ingested candidate."
        )

    source_fields = {
        key: item[key] for key in (
            "provider", "source_url", "noaa_landing_page", "noaa_dataset_doi",
            "publication_doi", "publication_correction_doi", "doi", "citation",
            "source_file", "source_id", "retrieval_script", "attribution",
        ) if item.get(key) is not None
    }
    period_fields = {
        key: item[key] for key in (
            "temporal_coverage", "time_coverage", "nominal_coverage",
            "coverage", "time_unit", "bp_reference_year", "temporal_resolution",
        ) if item.get(key) is not None
    }
    if not period_fields:
        period_fields = {"status": "PERIOD_NOT_DOCUMENTED_IN_DATASET_REGISTRY"}

    return {
        "dataset_id": item.get("dataset_id"),
        "path": raw_path or None,
        "matched_file_count": len(matches),
        "matched_files_preview": [str(Path(p).relative_to(ROOT)) for p in matches[:8]],
        "declared_status": declared,
        "review_status": review_status,
        "provenance_class": item.get("provenance_class", "NOT_RECORDED"),
        "domain": item.get("domain", "NOT_RECORDED"),
        "source": source_fields or {"status": "SOURCE_REFERENCE_NOT_REGISTERED"},
        "period": period_fields,
        "regional_link": regional_link,
        "quality_notes": item.get("known_issues", []),
        "file_quality": file_quality,
        "limitations": item.get("limitations", []),
    }


def _formula_classification(item: dict[str, Any]) -> tuple[str, str]:
    status = str(item.get("status", "UNVERIFIED"))
    policy = str(item.get("execution_policy", "RESTRICTED"))
    gate = str(item.get("case2_gate", ""))
    if status == "SCIENTIFICALLY_VERIFIED" and gate == "APPROVED_AFTER_INDEPENDENT_REVIEW":
        return "TASDIQLANGAN", "Ilmiy tasdiq va mustaqil ko‘rib chiqish qayd etilgan."
    if policy.startswith("BLOCK") or policy.startswith("NEVER") or status.startswith("INVALID_") or status in {
        "LEAKAGE_AND_TARGET_MISALIGNMENT",
        "LEAKAGE_AND_UNCALIBRATED_TRANSFER",
        "LEAKAGE_AND_VALIDATION_LEAKAGE_RISK",
        "INVALID_MISSINGNESS_HANDLING",
        "INVALID_PHYSICAL_CHAIN_WITHOUT_CARBON_CYCLE",
        "SYNTHETIC_TEST_ONLY",
        "SYNTHETIC_SCENARIO_NOT_CLIMATE_FORECAST",
    }:
        return "BLOKLANGAN", "Ilmiy rekonstruksiya yoki tegishli da’vo uchun bloklangan; diagnostik ko‘rinishda saqlanadi."
    if (
        policy == "EXPLORATORY_ONLY"
        or status.startswith("EXPERIMENTAL")
        or status.startswith("EXPLORATORY")
        or status in {
            "UNVERIFIED_HEURISTIC", "UNVERIFIED_COMPOSITE",
            "EXPLORATORY_MODEL_UNVERIFIED_UNCERTAINTY",
            "PARTLY_VALIDATED_SOFTWARE_ONLY",
        }
    ):
        return "EKSPERIMENTAL", "Faqat yorliqlangan tajriba/tahlil; ilmiy rekonstruksiya sifatida tasdiqlanmagan."
    return "SHARTLI", "Matematik yoki metodik asosning bir qismi mavjud; kirish ma’lumoti, kalibrlash yoki mustaqil validatsiya shartlari ochiq."


def build_scientific_status_report() -> dict[str, Any]:
    datasets_registry = _load("data/dataset_registry.json")
    formula_registry = _load("data/formula_registry.json")
    calibration_registry = _load("data/calibration_registry.json")
    evidence_registry = _load("data/scientific_evidence_registry.json")

    dataset_entries = datasets_registry.get("datasets", [])
    formula_entries = formula_registry.get("formulas", [])
    if not isinstance(dataset_entries, list) or not isinstance(formula_entries, list):
        raise ValueError("Dataset or formula registry has an invalid collection.")

    # Reuse the repository's read-only Phase-1 audit so the status panel exposes
    # actual file parsing, cadence, low-cardinality and provenance-sidecar checks.
    from scripts.audit_phase1_data import build_report as build_phase1_data_audit

    phase1_audit = build_phase1_data_audit(ROOT)
    file_audits = {
        row.get("path"): row for row in phase1_audit.get("files", [])
        if isinstance(row, dict) and row.get("path")
    }
    datasets = [
        _dataset_review(item, file_audits) for item in dataset_entries
        if isinstance(item, dict)
    ]
    formulas = []
    for item in formula_entries:
        if not isinstance(item, dict):
            continue
        category, explanation = _formula_classification(item)
        formula_id = item.get("id")
        formulas.append({
            "id": formula_id,
            "symbol": item.get("symbol"),
            "expression": item.get("expression"),
            "units": item.get("units"),
            "registry_status": item.get("status"),
            "review_category": category,
            "review_explanation": explanation,
            "execution_policy": item.get("execution_policy"),
            "finding": item.get("finding"),
            "requirements": item.get("case2_requirements", []),
            "mode_permissions": item.get("mode_permissions", {}),
            "case2_gate": item.get("case2_gate"),
        })

    runtime_ids = sorted(IMPLEMENTED_FORMULAS)
    runtime = [{
        "formula_id": formula_id,
        "formula_name": next((item.get("symbol") for item in formula_entries if item.get("id") == formula_id), None),
        "handler": getattr(_HANDLERS.get(formula_id), "__name__", None),
        "handler_registered": formula_id in _HANDLERS,
        "exploratory_allowlisted": formula_id in EXPLORATORY_ALLOWLIST,
        "unit_regression_suite": "TESTS_PRESENT; CURRENT_BRANCH_CI_STATUS_REPORTED_SEPARATELY",
        "scientific_validation": "NOT_APPROVED_BY_IMPLEMENTATION",
        "result_label": "EXPERIMENTAL / NOT SCIENTIFICALLY VALIDATED",
    } for formula_id in runtime_ids]

    calibration_policy = calibration_registry.get("policy", {})
    proxy_record = next((
        item for item in calibration_registry.get("datasets", [])
        if item.get("id") == "SPELEOTHEM-DELTA18O"
    ), {})
    chronology_text = str(proxy_record.get("inspected_inventory", ""))
    return {
        "report_id": "UZPAC_SCIENTIFIC_STATUS_REVIEW_V1",
        "status": "DIAGNOSTIC_REVIEW_AVAILABLE",
        "scientific_reconstruction": False,
        "dataset_summary": {
            "registered_count": len(datasets),
            "review_status_counts": {
                key: sum(1 for item in datasets if item["review_status"] == key)
                for key in ("TASDIQLANGAN", "PARTIALLY_VERIFIED", "NOT_VERIFIED")
            },
            "regional_assignment_confirmed_count": sum(
                1 for item in datasets if item["regional_link"]["status"] == "REGISTERED_REGION_LINK"
            ),
        },
        "datasets": datasets,
        "phase1_data_audit": {
            "data_file_count": phase1_audit.get("data_file_count"),
            "parse_failure_count": phase1_audit.get("parse_failure_count"),
            "not_verified_file_count": phase1_audit.get("not_verified_file_count"),
            "dataset_registry": phase1_audit.get("dataset_registry"),
            "d18o_source_audit": phase1_audit.get("d18o_source_audit"),
            "d13c_source_audit": phase1_audit.get("d13c_source_audit"),
            "tree_ring_sources": phase1_audit.get("tree_ring_sources"),
            "era5_findings": phase1_audit.get("era5_findings"),
        },
        "formula_summary": {
            "registered_count": len(formulas),
            "review_category_counts": {
                key: sum(1 for item in formulas if item["review_category"] == key)
                for key in ("TASDIQLANGAN", "SHARTLI", "EKSPERIMENTAL", "BLOKLANGAN")
            },
            "scientifically_confirmed_count": sum(1 for item in formulas if item["review_category"] == "TASDIQLANGAN"),
        },
        "formulas": formulas,
        "runtime_summary": {
            "implemented_count": len(runtime),
            "allowlisted_count": len(EXPLORATORY_ALLOWLIST),
            "implementation_handler_mismatch": sorted(set(runtime_ids) ^ set(_HANDLERS)),
        },
        "runtime_implementations": runtime,
        "ml": {
            "status": "BLOCKED_NO_VERIFIED_TRAINING_MATRIX",
            "training_matrix_created": False,
            "scientifically_calibrated_models": calibration_policy.get("scientifically_calibrated_models", 0),
            "blockers": [
                "No verified target-plus-feature matrix with source provenance and common temporal/spatial support is registered.",
                "Legacy ERA5 cache files are not eligible: monthly cadence, low value diversity, missing provenance, or header-only content.",
                "The daily ERA5 site acquisition is a CI artifact pending independent provenance and matrix review, not a committed verified training matrix.",
                "Published cave proxy values are not direct instrumental targets and have no validated site-specific transfer function.",
            ],
            "required_dataset_fields": evidence_registry.get("required_dataset_fields", []),
            "required_method_fields": evidence_registry.get("required_method_fields", []),
        },
        "bayesian": {
            "status": "BLOCKED_INCOMPLETE_CHRONOLOGY_POSTERIOR",
            "activated": False,
            "chronology_inventory": chronology_text,
            "blockers": [
                "The chronology audit links unique age-uncertainty records for only a minority of the δ18O observations (85 of 6,443 in the inspected inventory).",
                "Per-observation age-depth posterior draws are not registered for all archive series.",
                "A documented likelihood, prior specification, model diagnostics and independent posterior predictive checks are not yet approved.",
                "No Bayesian age-model posterior will be fabricated from the available point ages or 2σ columns.",
            ],
        },
        "interpretation": (
            "This endpoint opens the evidence and diagnostic review panels. It does not bypass formula-level "
            "scientific safeguards, create missing observations, or authorize paleoclimate reconstruction."
        ),
    }
