"""Evidence-led dataset, formula, runtime, ML and Bayesian status report."""
from __future__ import annotations

import csv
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


def _numeric_csv_range(path: Path, column: str) -> tuple[float, float] | None:
    """Read a finite numeric extent from an existing CSV column without editing it."""
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if column not in (reader.fieldnames or []):
                return None
            values: list[float] = []
            for row in reader:
                try:
                    value = float(row.get(column, ""))
                except (TypeError, ValueError):
                    continue
                if value == value and abs(value) != float("inf"):
                    values.append(value)
            return (min(values), max(values)) if values else None
    except OSError:
        return None


def _historical_year_label(astronomical_year: float) -> str:
    """Format astronomical year numbers as historical BCE/CE labels without year zero."""
    if astronomical_year <= 0:
        return f"{1 - astronomical_year:g} BCE"
    return f"{astronomical_year:g} CE"


def _period_from_file_audits(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Expose declared file time axes as observed extents, never as validation."""
    extents: list[tuple[str, str, str]] = []
    cadences: list[float] = []
    for row in rows:
        for axis_name, axis in row.get("time_axes", {}).items():
            first, last = axis.get("first"), axis.get("last")
            if first is not None and last is not None:
                extents.append((str(first), str(last), str(axis_name)))
                cadence = axis.get("median_step_days")
                if isinstance(cadence, (int, float)):
                    cadences.append(float(cadence))
        header = row.get("header", [])
        first_row, last_row = row.get("first_row"), row.get("last_row")
        if not isinstance(header, list) or not isinstance(first_row, list) or not isinstance(last_row, list):
            continue
        lowered = [str(value).strip().casefold() for value in header]
        for candidate in ("year_ce", "calendar_year", "year", "date", "datetime", "time"):
            if candidate in lowered:
                index = lowered.index(candidate)
                if index < len(first_row) and index < len(last_row):
                    first, last = str(first_row[index]).strip(), str(last_row[index]).strip()
                    if first and last:
                        extents.append((min(first, last), max(first, last), candidate))
                break
    if not extents:
        return None
    starts = [item[0] for item in extents]
    ends = [item[1] for item in extents]
    result: dict[str, Any] = {
        "observed_file_start": min(starts),
        "observed_file_end": max(ends),
        "time_axis_fields": sorted({item[2] for item in extents}),
        "period_status": "FILE_TIME_AXIS_EXPOSED_NOT_SOURCE_VALIDATED",
    }
    if cadences:
        result["median_step_days_range"] = [min(cadences), max(cadences)]
    return result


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
    source_path = str(item.get("source_file", "")).strip()
    if source_path and ":" not in source_path:
        source_matches = sorted(glob.glob(str(ROOT / source_path), recursive=True))
    else:
        source_matches = []
    matches = sorted(set(matches + source_matches))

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
            "coverage", "temporal_resolution", "coverage_start_ce",
            "coverage_end_ce", "age_model_method", "chronology_status",
            "age_uncertainty_status", "age_unit_verification_status",
            "age_unit_source_url", "repository_file_header_status",
            "source_copy_integrity_status",
        ) if item.get(key) is not None
    }
    coverage_start = item.get("coverage_start_ce")
    coverage_end = item.get("coverage_end_ce")
    if (
        isinstance(coverage_start, (int, float))
        and isinstance(coverage_end, (int, float))
        and coverage_start <= coverage_end
    ):
        period_fields.update({
            "historical_calendar_range": {
                "older": _historical_year_label(float(coverage_start)),
                "younger": _historical_year_label(float(coverage_end)),
            },
            "calendar_convention": "Historical BCE/CE numbering; no year zero.",
            "period_basis": "SOURCE_REGISTERED_NOMINAL_AGE_EXTENT",
            "period_status": "NOMINAL_SOURCE_AGE_EXTENT_NOT_UNCERTAINTY_VALIDATED",
            "age_model_method_status": (
                "PUBLISHED_LINEAR_INTERPOLATION_BETWEEN_FOUR_230TH_HORIZONS"
                if item.get("age_model_method") else "NOT_DOCUMENTED"
            ),
        })
    age_column = item.get("age_column")
    years_per_unit = item.get("years_per_unit")
    clean_csv = next((
        Path(path) for path in matches
        if Path(path).suffix.casefold() == ".csv"
        and Path(path).name == Path(raw_path).name
    ), None)
    if age_column and clean_csv is not None:
        # The cleaned repository series standardizes its time column as age_bp;
        # age_column records the corresponding column name in the published source.
        age_range = _numeric_csv_range(clean_csv, "age_bp")
        try:
            if years_per_unit is not None:
                scale = float(years_per_unit)
            else:
                declared_unit = str(item.get("time_unit", "")).casefold()
                scale = 1000.0 if "ka" in declared_unit else (1.0 if "yr" in declared_unit or "year" in declared_unit else 0.0)
            bp_reference = int(item.get("bp_reference_year", 1950))
        except (TypeError, ValueError):
            scale = 0.0
            bp_reference = 1950
        if age_range is not None and scale > 0:
            min_age, max_age = age_range
            astronomical_min = bp_reference - max_age * scale
            astronomical_max = bp_reference - min_age * scale
            period_fields.update({
                "observed_age_min": min_age,
                "observed_age_max": max_age,
                "time_unit": item.get("time_unit", "NOT_RECORDED"),
                "bp_reference_year": bp_reference,
                "astronomical_year_min": astronomical_min,
                "astronomical_year_max": astronomical_max,
                "historical_calendar_range": {
                    "older": _historical_year_label(astronomical_min),
                    "younger": _historical_year_label(astronomical_max),
                },
                "calendar_convention": "Historical BCE/CE numbering; no year zero.",
                "period_basis": "RANGE_DERIVED_FROM_EXISTING_CLEAN_CSV_AGE_VALUES",
                "period_status": "OBSERVED_FILE_EXTENT_NOT_CHRONOLOGY_VALIDATION",
            })
    if not period_fields:
        period_fields = _period_from_file_audits(audit_rows) or {
            "status": "PERIOD_NOT_DOCUMENTED_OR_DERIVABLE_FROM_INSPECTED_FILE"
        }

    return {
        "dataset_id": item.get("dataset_id"),
        "path": raw_path or None,
        "matched_file_count": len(matches),
        "matched_files_preview": [str(Path(p).relative_to(ROOT)) for p in matches[:8]],
        "registered_data_path": raw_path or None,
        "registered_source_file": source_path or None,
        "source_file_match_count": len(source_matches),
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
    runtime_test_methods = {
        "ISO-005": ["test_iso005_preserves_archive_identity_and_raw_values"],
        "ISO-006": ["test_iso006_interpolates_only_inside_verified_anchor_range"],
        "AGRO-001": ["test_agro001_requires_matching_units_and_time_support"],
        "HOL-001": ["test_hol001_keeps_archive_centering_separate"],
        "AGRO-003": ["test_agro003_requires_actual_daily_input_not_synthetic_cycle"],
        "TR-004": ["test_tr004_requires_complete_1959_1980_calibration_period"],
    }
    runtime = [{
        "formula_id": formula_id,
        "formula_name": next((item.get("symbol") for item in formula_entries if item.get("id") == formula_id), None),
        "handler": getattr(_HANDLERS.get(formula_id), "__name__", None),
        "handler_registered": formula_id in _HANDLERS,
        "exploratory_allowlisted": formula_id in EXPLORATORY_ALLOWLIST,
        "test_file": "tests/test_exploratory_execution.py",
        "test_methods": runtime_test_methods.get(formula_id, []),
        "test_mapping_status": "MAPPED_TO_FORMULA_SPECIFIC_UNIT_TEST" if runtime_test_methods.get(formula_id) else "TEST_MAPPING_MISSING",
        "unit_regression_suite": "FORMULA_SPECIFIC_TESTS_MAPPED; CI_EXECUTION_STATUS_REPORTED_SEPARATELY",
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
            "total_bytes": phase1_audit.get("total_bytes"),
            "format_counts": phase1_audit.get("format_counts", {}),
            "parse_failure_count": phase1_audit.get("parse_failure_count"),
            "parse_failures": phase1_audit.get("parse_failures", []),
            "not_verified_file_count": phase1_audit.get("not_verified_file_count"),
            "files": phase1_audit.get("files", []),
            "archaeological_site_registry": phase1_audit.get("archaeological_site_registry"),
            "dataset_registry": phase1_audit.get("dataset_registry"),
            "d18o_source_audit": phase1_audit.get("d18o_source_audit"),
            "d13c_source_audit": phase1_audit.get("d13c_source_audit"),
            "tree_ring_sources": phase1_audit.get("tree_ring_sources"),
            "era5_findings": phase1_audit.get("era5_findings"),
        },
        "formula_summary": {
            "registered_count": len(formulas),
            "classification_basis": "Registry status, execution_policy and case2_gate rule-based triage; not independent peer review.",
            "scientific_review_note": "TASDIQLANGAN requires explicit SCIENTIFICALLY_VERIFIED status and APPROVED_AFTER_INDEPENDENT_REVIEW gate. Software tests alone cannot promote a formula.",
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
            "test_mapping_missing": [item["formula_id"] for item in runtime if item["test_mapping_status"] != "MAPPED_TO_FORMULA_SPECIFIC_UNIT_TEST"],
            "test_execution_status": "See the linked GitHub Actions workflow for the commit; report does not infer a CI pass from test-file presence.",
        },
        "runtime_implementations": runtime,
        "ml": {
            "status": "BLOCKED_NO_VERIFIED_TRAINING_MATRIX",
            "training_matrix_created": False,
            "training_matrix_artifact": None,
            "matrix_readiness": "BLOCKED_NO_VERIFIED_TARGET_FEATURE_ALIGNMENT",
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
            "posterior_artifact_created": False,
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
