"""Source-preserving ingestion and validation for the the registered NOAA cave isotope series.

This module reads the repository's NOAA text exports and cleaned CSVs without
modifying either file. Raw isotope values are retained; age conversion is explicit.
"""
from __future__ import annotations

import csv
import hashlib
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


NOAA_DOI = "10.25921/73x9-kn53"


@dataclass(frozen=True)
class CaveSource:
    source_id: str
    site: str
    noaa_path: str
    clean_path: str
    age_column: str
    age_unit: str
    years_per_age_unit: float
    isotope_column: str
    uncertainty_column: str
    uncertainty_unit: str
    age_model_method_status: str | None = None
    age_model_method_source: str | None = None
    reported_u_th_horizon_count: int | None = None
    noaa_age_model_method_field_status: str | None = None
    age_uncertainty_status: str | None = None
    chronology_ensemble_status: str | None = None
    age_unit_source_status: str | None = None
    age_unit_source_url: str | None = None
    repository_file_header_status: str | None = None
    source_copy_integrity_status: str | None = None


SOURCES = (
    CaveSource(
        "KESANG_KS06A_D18O", "Kesang Cave",
        "data/kesang2016ks06a-hiso-noaa.txt", "clean_ks06a.csv",
        "age_calkaBP", "cal ka BP", 1000.0, "d18OcarbVPDB",
        "age_corr_2s_ka", "ka (2σ)",
    ),
    CaveSource(
        "KESANG_KS08_D18O", "Kesang Cave",
        "data/kesang2016ks08-2-hiso-noaa.txt", "clean_ks08.csv",
        "age_calkaBP", "cal ka BP", 1000.0, "d18OcarbVPDB",
        "age_corr_2s_ka", "ka (2σ)",
    ),
    CaveSource(
        "TONNELNAYA_TON1_D18O", "Tonnel'naya Cave",
        "data/tonnelnaya2016ton1iso-noaa.txt", "clean_ton1.csv",
        "age_calBP", "cal yr BP", 1.0, "d18OcarbVPDB",
        "age_corr_uncert_yr", "yr (2σ)",
    ),
    CaveSource(
        "TONNELNAYA_TON2_D18O", "Tonnel'naya Cave",
        "data/tonnelnaya2016ton2iso-noaa.txt", "clean_ton2.csv",
        "age_calBP", "cal yr BP", 1.0, "d18OcarbVPDB",
        "age_corr_uncert_yr", "yr (2σ)",
    ),
    CaveSource(
        "KESANG_KS08_6_D18O", "Kesang Cave",
        "data/kesang2016ks08-6iso-noaa.txt", "",
        "age_calBP", "cal yr BP", 1.0, "d18OcarbVPDB", "", "",
        "PUBLISHED_LINEAR_INTERPOLATION_BETWEEN_FOUR_230TH_HORIZONS",
        "Cheng et al. (2016), DOI 10.1038/srep36975",
        4, "EMPTY_IN_NOAA_EXPORT", "NOT_AVAILABLE_PER_OBSERVATION",
        "BLOCKED_NO_PER_OBSERVATION_2SIGMA_OR_CROSS_DEPTH_COVARIANCE",
        "VERIFIED_FROM_LOCAL_HEADER_COMMENT_AND_NOAA_PARENT_METADATA",
        "https://www.ncei.noaa.gov/access/paleo-search/study/21350",
        "SIMPLIFIED_HEADER_WITH_AGE_UNIT_COMMENT",
        "NOT_BYTE_COMPARED_TO_NOAA_ORIGINAL",
    ),
)

D13C_SOURCES = (
    CaveSource(
        "KESANG_KS06A_D13C", "Kesang Cave",
        "data/kesang2016ks06a-hiso-noaa.txt", "clean_d13c_ks06a.csv",
        "age_calkaBP", "cal ka BP", 1000.0, "d13CcarbVPDB",
        "age_corr_2s_ka", "ka (2σ)",
    ),
    CaveSource(
        "KESANG_KS08_D13C", "Kesang Cave",
        "data/kesang2016ks08-2-hiso-noaa.txt", "clean_d13c_ks08.csv",
        "age_calkaBP", "cal ka BP", 1000.0, "d13CcarbVPDB",
        "age_corr_2s_ka", "ka (2σ)",
    ),
    CaveSource(
        "TONNELNAYA_TON1_D13C", "Tonnel'naya Cave",
        "data/tonnelnaya2016ton1iso-noaa.txt", "clean_d13c_ton1.csv",
        "age_calBP", "cal yr BP", 1.0, "d13CcarbVPDB",
        "age_corr_uncert_yr", "yr (2σ)",
    ),
    CaveSource(
        "TONNELNAYA_TON2_D13C", "Tonnel'naya Cave",
        "data/tonnelnaya2016ton2iso-noaa.txt", "clean_d13c_ton2.csv",
        "age_calBP", "cal yr BP", 1.0, "d13CcarbVPDB",
        "age_corr_uncert_yr", "yr (2σ)",
    ),
    CaveSource(
        "KESANG_KS08_6_D13C", "Kesang Cave",
        "data/kesang2016ks08-6iso-noaa.txt", "",
        "age_calBP", "cal yr BP", 1.0, "d13CcarbVPDB", "", "",
        "PUBLISHED_LINEAR_INTERPOLATION_BETWEEN_FOUR_230TH_HORIZONS",
        "Cheng et al. (2016), DOI 10.1038/srep36975",
        4, "EMPTY_IN_NOAA_EXPORT", "NOT_AVAILABLE_PER_OBSERVATION",
        "BLOCKED_NO_PER_OBSERVATION_2SIGMA_OR_CROSS_DEPTH_COVARIANCE",
        "PARTIALLY_VERIFIED_FROM_NOAA_PARENT_STUDY_METADATA",
        "https://www.ncei.noaa.gov/access/paleo-search/study/21350",
        "SIMPLIFIED_HEADER_MISSING_VARIABLE_LEVEL_AGE_DEFINITION",
        "NOT_BYTE_COMPARED_TO_NOAA_ORIGINAL",
    ),
)


@dataclass(frozen=True)
class IngestedObservation:
    source_id: str
    site: str
    age_value: float
    age_unit: str
    age_years_bp: float
    isotope_value: float
    isotope_unit: str
    depth_mm: float | None
    age_uncertainty: float | None
    age_uncertainty_unit: str | None
    uncertainty_link_status: str
    source_file: str
    source_file_sha256: str
    clean_file: str
    clean_file_sha256: str
    clean_row: int
    source_row: int | None
    source_match_status: str
    source_age_column: str
    source_isotope_column: str
    doi: str = NOAA_DOI
    value_kind: str = "measured"
    bp_reference_year: int = 1950


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str


def _finite_number(value: Any) -> float | None:
    if value is None or str(value).strip() in {"", "NA", "na", "N/A", "null"}:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _read_noaa(path: Path, spec: CaveSource) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    data_header_index = next(
        (i for i, line in enumerate(lines)
         if line.split("\t")[0].strip() == "depth_mm"
         and spec.age_column in line.split("\t")),
        None,
    )
    if data_header_index is None:
        raise ValueError(f"NOAA data header not found: {spec.age_column}")

    chronology_header_index = next(
        (i for i, line in enumerate(lines)
         if line.startswith("# ") and line[2:].split("\t")[0] == "samp_id"
         and "depth_top_mm" in line),
        None,
    )
    chronology: list[dict[str, Any]] = []
    if chronology_header_index is not None:
        chronology_header = lines[chronology_header_index][2:]
        chronology_lines = [chronology_header]
        for line in lines[chronology_header_index + 1:data_header_index]:
            if line.startswith("# ") and not line.startswith("#---"):
                chronology_lines.append(line[2:])
        chronology = list(csv.DictReader(chronology_lines, delimiter="\t"))

    data_lines = [lines[data_header_index]]
    for line in lines[data_header_index + 1:]:
        if line.strip() and not line.startswith("#"):
            data_lines.append(line)
    observations = list(csv.DictReader(data_lines, delimiter="\t"))
    age_definition = next(
        (line.lower() for line in lines if line.startswith("## " + spec.age_column + "\t")),
        "",
    )
    time_unit_comment = next(
        (line.lower() for line in lines if line.lower().startswith("# time unit:")),
        "",
    )
    if spec.age_unit == "cal ka BP":
        age_units_verified = (
            "calendar kiloyear before present" in age_definition
            or ("time unit:" in time_unit_comment and "cal ka bp" in time_unit_comment and "1950 ce" in time_unit_comment)
        )
    elif spec.age_unit == "cal yr BP":
        age_units_verified = (
            "calendar year before present" in age_definition
            or ("time unit:" in time_unit_comment and "cal yr bp" in time_unit_comment and "1950 ce" in time_unit_comment)
        )
    else:
        age_units_verified = False
    return observations, chronology, age_units_verified


def _uncertainty_by_depth(
    chronology: list[dict[str, Any]], spec: CaveSource
) -> tuple[dict[float, float], bool]:
    matches: dict[float, list[float]] = {}
    has_uncertainty_column = bool(chronology and spec.uncertainty_column in chronology[0])
    if not has_uncertainty_column:
        return {}, False
    for row in chronology:
        # Match chronology_evidence.build_horizons(): unused dates and hiatus
        # boundaries are not dated horizons and must not transfer uncertainty.
        if str(row.get("date_used") or "").strip().lower() == "no":
            continue
        if str(row.get("date_type") or "").strip().lower() == "hiatus":
            continue
        depth = _finite_number(row.get("depth_top_mm"))
        uncertainty = _finite_number(row.get(spec.uncertainty_column))
        if depth is not None and uncertainty is not None:
            matches.setdefault(depth, []).append(uncertainty)
    unique = {depth: values[0] for depth, values in matches.items() if len(values) == 1}
    return unique, True


def ingest_source(root: str | Path, spec: CaveSource) -> tuple[list[IngestedObservation], list[Check]]:
    """Read one NOAA source and its cleaned CSV; preserve observed values and provenance."""
    root = Path(root)
    noaa_path = root / spec.noaa_path
    clean_path = root / spec.clean_path
    if not noaa_path.is_file() or not clean_path.is_file():
        missing = [str(p) for p in (noaa_path, clean_path) if not p.is_file()]
        return [], [Check("source_files", "FAIL", "Missing: " + ", ".join(missing))]

    source_file_sha256 = hashlib.sha256(noaa_path.read_bytes()).hexdigest()
    clean_file_sha256 = hashlib.sha256(clean_path.read_bytes()).hexdigest()
    raw_rows, chronology, age_units_verified = _read_noaa(noaa_path, spec)
    uncertainty_by_depth, uncertainty_column_found = _uncertainty_by_depth(chronology, spec)

    raw_index: dict[tuple[float, float], list[dict[str, Any]]] = {}
    valid_raw = 0
    invalid_raw = 0
    for row_number, row in enumerate(raw_rows, start=1):
        age = _finite_number(row.get(spec.age_column))
        value = _finite_number(row.get(spec.isotope_column))
        if age is None or value is None:
            invalid_raw += 1
            continue
        depth = _finite_number(row.get("depth_mm"))
        key = (round(age, 9), round(value, 9))
        raw_index.setdefault(key, []).append({
            "age": age, "value": value, "depth": depth, "row": row_number,
        })
        valid_raw += 1

    clean_rows: list[dict[str, str]] = []
    with clean_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not {"age_bp", "proxy_val"}.issubset(set(reader.fieldnames or [])):
            return [], [Check("clean_csv_schema", "FAIL", "Expected age_bp,proxy_val columns.")]
        clean_rows = list(reader)

    observations: list[IngestedObservation] = []
    matched = 0
    invalid_clean = 0
    unmatched = 0
    duplicate_ages: set[float] = set()
    seen_ages: set[float] = set()
    uncertainty_linked = 0
    ambiguous_matches = 0
    for row_number, row in enumerate(clean_rows, start=2):
        age = _finite_number(row.get("age_bp"))
        value = _finite_number(row.get("proxy_val"))
        if age is None or value is None:
            invalid_clean += 1
            continue
        age_key = round(age, 9)
        if age_key in seen_ages:
            duplicate_ages.add(age_key)
        seen_ages.add(age_key)

        match_key = (round(age, 9), round(value, 9))
        candidates = raw_index.get(match_key, [])
        if not candidates:
            unmatched += 1
            continue
        matched += 1
        source = candidates[0] if len(candidates) == 1 else None
        if source is None:
            ambiguous_matches += 1
        depth = source["depth"] if source is not None else None
        uncertainty = uncertainty_by_depth.get(depth) if depth is not None else None
        if uncertainty is not None:
            uncertainty_linked += 1
        observations.append(IngestedObservation(
            source_id=spec.source_id,
            site=spec.site,
            age_value=age,
            age_unit=spec.age_unit,
            age_years_bp=age * spec.years_per_age_unit,
            isotope_value=value,
            isotope_unit="‰ VPDB",
            depth_mm=depth,
            age_uncertainty=uncertainty,
            age_uncertainty_unit=spec.uncertainty_unit if uncertainty is not None else None,
            uncertainty_link_status="linked_by_exact_depth" if uncertainty is not None else "not_linked",
            source_file=spec.noaa_path,
            source_file_sha256=source_file_sha256,
            clean_file=spec.clean_path,
            clean_file_sha256=clean_file_sha256,
            clean_row=row_number,
            source_row=source["row"] if source is not None else None,
            source_match_status="unique_exact_match" if source is not None else "ambiguous_duplicate_exact_match",
            source_age_column=spec.age_column,
            source_isotope_column=spec.isotope_column,
        ))

    checks = [
        Check("noaa_schema", "PASS", f"Found {spec.age_column} and {spec.isotope_column}; {valid_raw} usable rows."),
        Check("age_units",
              "PASS" if age_units_verified else "NOT VERIFIED",
              f"Configured unit={spec.age_unit}; checked NOAA variable definition for {spec.age_column}."),

        Check("clean_csv_schema", "PASS", f"Found age_bp,proxy_val; {len(clean_rows)} rows."),
        Check("clean_to_noaa_match",
              "PASS" if matched == len(clean_rows) and not unmatched and not invalid_clean
              else "FAIL",
              f"{matched}/{len(clean_rows)} rows matched exactly; unmatched={unmatched}; invalid_clean={invalid_clean}."),
        Check("ambiguous_noaa_matches",
              "PASS" if ambiguous_matches == 0 else "NOT VERIFIED",
              f"{ambiguous_matches} cleaned rows have duplicate exact NOAA age/value matches; isotope values match, but a unique source row/depth cannot be assigned."),
        Check("invalid_noaa_rows",
              "PASS" if invalid_raw == 0 else "NOT VERIFIED",
              f"{invalid_raw} NOAA rows lacked a finite age or isotope value; these were not converted to zero."),
        Check("duplicate_clean_ages",
              "PASS" if not duplicate_ages else "NOT VERIFIED",
              f"{len(duplicate_ages)} repeated clean ages detected."),
        Check("age_uncertainty",
              "PASS" if uncertainty_linked == len(observations) and observations
              else "NOT VERIFIED",
              f"{uncertainty_linked}/{len(observations)} matched observations linked to a unique NOAA chronology uncertainty; column_present={uncertainty_column_found}."),
        Check("raw_value_preservation", "PASS" if matched == len(clean_rows) and matched == len(observations) else "FAIL",
              "Matched isotope values are retained unchanged; no centering or normalization is applied."),
    ]
    return observations, checks


def audit_raw_source(
    root: str | Path, spec: CaveSource
) -> tuple[list[IngestedObservation], list[Check]]:
    """Audit a NOAA source that has no separate cleaned derivative.

    Raw measurements are retained as source-only observations. This does not
    claim a clean-file match or create any age uncertainty.
    """
    root = Path(root)
    noaa_path = root / spec.noaa_path
    if not noaa_path.is_file():
        return [], [Check("source_files", "FAIL", f"Missing: {noaa_path}")]

    source_file_sha256 = hashlib.sha256(noaa_path.read_bytes()).hexdigest()
    raw_rows, chronology, age_units_verified = _read_noaa(noaa_path, spec)
    observations: list[IngestedObservation] = []
    invalid_rows = 0
    for row_number, row in enumerate(raw_rows, start=1):
        age = _finite_number(row.get(spec.age_column))
        value = _finite_number(row.get(spec.isotope_column))
        if age is None or value is None:
            invalid_rows += 1
            continue
        observations.append(IngestedObservation(
            source_id=spec.source_id,
            site=spec.site,
            age_value=age,
            age_unit=spec.age_unit,
            age_years_bp=age * spec.years_per_age_unit,
            isotope_value=value,
            isotope_unit="‰ VPDB",
            depth_mm=_finite_number(row.get("depth_mm")),
            age_uncertainty=None,
            age_uncertainty_unit=None,
            uncertainty_link_status="not_linked",
            source_file=spec.noaa_path,
            source_file_sha256=source_file_sha256,
            clean_file="",
            clean_file_sha256="",
            clean_row=0,
            source_row=row_number,
            source_match_status="RAW_SOURCE_ONLY_NO_CLEAN_DERIVATIVE",
            source_age_column=spec.age_column,
            source_isotope_column=spec.isotope_column,
        ))

    required_columns = {"depth_mm", spec.age_column, spec.isotope_column}
    header_line = next(
        (line for line in noaa_path.read_text(encoding="utf-8-sig").splitlines()
         if line.split("\t")[0].strip() == "depth_mm"),
        "",
    )
    header_columns = set(header_line.split("\t"))
    schema_ok = required_columns.issubset(header_columns)
    expected_rows = 46
    ages = [item.age_years_bp for item in observations]
    depths = [item.depth_mm for item in observations if item.depth_mm is not None]
    ages_ordered = all(left <= right for left, right in zip(ages, ages[1:]))
    depths_complete = len(depths) == len(observations)
    depths_ordered = depths_complete and all(left <= right for left, right in zip(depths, depths[1:]))
    duplicate_age_count = len(ages) - len(set(ages))
    age_unit_status = (
        "PASS" if age_units_verified else
        "PARTIALLY VERIFIED" if spec.age_unit_source_status else
        "FAIL"
    )
    age_unit_detail = (
        f"Repository source header confirms {spec.age_unit}." if age_units_verified else
        f"Repository copy lacks a variable-level age-unit definition; NOAA parent-study metadata reports {spec.age_unit} with BP referenced to 1950 CE ({spec.age_unit_source_url})."
        if spec.age_unit_source_status else
        "Age unit is not verified in the repository source."
    )
    checks = [
        Check("source_files", "PASS", "Repository copy present; no separate clean derivative is registered."),
        Check("noaa_schema", "PASS" if schema_ok else "FAIL",
              "Required data columns present; metadata header is simplified." if schema_ok else f"Missing required columns: {sorted(required_columns - header_columns)}"),
        Check("age_units", age_unit_status, age_unit_detail),
        Check("source_copy_integrity", "NOT VERIFIED",
              "The repository copy has not been byte-compared with the NOAA-hosted source; SHA-256 records only this repository file."),
        Check("raw_observation_rows", "PASS" if len(raw_rows) == expected_rows and invalid_rows == 0 else "FAIL",
              f"Parsed {len(raw_rows)} rows; {len(observations)} valid; {invalid_rows} invalid."),
        Check("age_order", "PASS" if ages_ordered else "FAIL",
              "Published age_calBP values are monotonic with source row order."),
        Check("depth_completeness", "PASS" if depths_complete else "FAIL",
              f"Depth values present for {len(depths)} of {len(observations)} valid observations."),
        Check("depth_order", "PASS" if depths_ordered else "FAIL",
              "Published depth_mm values are monotonic with source row order."),
        Check("duplicate_ages", "PASS" if duplicate_age_count == 0 else "FAIL",
              f"Duplicate age values: {duplicate_age_count}."),
        Check("source_value_preservation", "NOT APPLICABLE",
              "No cleaned derivative exists; raw source values are read without modification or source-match claims."),
        Check("age_model_method", "PARTIALLY VERIFIED",
              spec.age_model_method_status or "No publication method recorded."),
        Check("noaa_age_model_method_field", "NOT VERIFIED",
              "Age_Model_Method field is empty in the inspected NOAA export; publication method is recorded separately."),
        Check("age_uncertainty", "NOT VERIFIED",
              "No per-observation 2σ uncertainty column or structured U-Th horizon table is present in this NOAA isotope export."),
    ]
    if chronology:
        checks.append(Check("chronology_table", "PRESENT", f"{len(chronology)} source chronology rows parsed."))
    else:
        checks.append(Check("chronology_table", "NOT VERIFIED", "No structured dated-horizon table parsed from this NOAA export."))

    return observations, checks


def audit_all(root: str | Path = ".") -> dict[str, Any]:
    """Return a machine-readable audit; no files are changed."""
    datasets = []
    for spec in SOURCES:
        observations, checks = (
            ingest_source(root, spec) if spec.clean_path
            else audit_raw_source(root, spec)
        )
        datasets.append({
            "source": asdict(spec),
            "observation_count": len(observations),
            "checks": [asdict(check) for check in checks],
            "observations": [asdict(item) for item in observations],
        })
    statuses = [check["status"] for dataset in datasets for check in dataset["checks"]]
    overall = "FAIL" if "FAIL" in statuses else (
        "NOT VERIFIED" if "NOT VERIFIED" in statuses else "PASS"
    )
    return {
        "audit": "UzPaC δ18O source-preserving ingestion audit",
        "doi": NOAA_DOI,
        "overall_status": overall,
        "interpolation_policy": (
            "All ingested rows are measured observations. Any later interpolation "
            "must be emitted as a separate value_kind='interpolated' record with "
            "bracketing observations; it must never overwrite measured values."
        ),
        "datasets": datasets,
    }



def audit_d13c_all(root: str | Path = ".") -> dict[str, Any]:
    """Run the same read-only source-preservation checks for cave δ13C series."""
    datasets = []
    for spec in D13C_SOURCES:
        observations, checks = (
            ingest_source(root, spec) if spec.clean_path
            else audit_raw_source(root, spec)
        )
        datasets.append({
            "source": asdict(spec),
            "observation_count": len(observations),
            "checks": [asdict(check) for check in checks],
            "observations": [asdict(item) for item in observations],
        })
    statuses = [check["status"] for dataset in datasets for check in dataset["checks"]]
    overall = "FAIL" if "FAIL" in statuses else (
        "NOT VERIFIED" if "NOT VERIFIED" in statuses else "PASS"
    )
    return {
        "audit": "UzPaC δ13C source-preserving ingestion audit",
        "doi": NOAA_DOI,
        "overall_status": overall,
        "interpolation_policy": (
            "All ingested rows are measured observations. Any later interpolation "
            "must be emitted as a separate value_kind='interpolated' record with "
            "bracketing observations; it must never overwrite measured values."
        ),
        "datasets": datasets,
    }
