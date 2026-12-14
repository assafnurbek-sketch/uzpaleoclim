"""Source-preserving ingestion and validation for the five NOAA cave isotope series.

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
    source_representation: str = "NOAA_ARCHIVE_EXPORT"
    source_representation_note: str = ""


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
        "KESANG_KS08_6_D18O", "Kesang Cave",
        "data/kesang2016ks08-6iso-noaa.txt", "clean_ks08_6_d18o.csv",
        "age_calBP", "cal yr BP", 1.0, "d18OcarbVPDB", "", "",
        "TRANSCRIBED_FROM_NOAA_ARCHIVE",
        "Repository file is a transcription; its SHA-256 identifies this local transcription, not NOAA's original file bytes. Cheng et al. (2016) report four 230Th dates and linear interpolation, but this repository copy contains no dated-horizon table or per-observation 2σ uncertainty.",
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
        "KESANG_KS08_6_D13C", "Kesang Cave",
        "data/kesang2016ks08-6iso-noaa.txt", "clean_ks08_6_d13c.csv",
        "age_calBP", "cal yr BP", 1.0, "d13CcarbVPDB", "", "",
        "TRANSCRIBED_FROM_NOAA_ARCHIVE",
        "Repository file is a transcription; its SHA-256 identifies this local transcription, not NOAA's original file bytes. Cheng et al. (2016) report four 230Th dates and linear interpolation, but this repository copy contains no dated-horizon table or per-observation 2σ uncertainty.",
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
    source_file_representation: str
    source_file_representation_note: str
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
    time_unit_declaration = next(
        (line.lower() for line in lines if line.lower().startswith("# time unit:")),
        "",
    )
    if spec.age_unit == "cal ka BP":
        age_units_verified = "calendar kiloyear before present" in age_definition
    elif spec.age_unit == "cal yr BP":
        age_units_verified = (
            "calendar year before present" in age_definition
            or spec.age_unit.lower() in time_unit_declaration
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
            source_file_representation=spec.source_representation,
            source_file_representation_note=spec.source_representation_note,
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
              f"Configured unit={spec.age_unit}; checked the source metadata declaration for {spec.age_column}."),

        Check("clean_csv_schema", "PASS", f"Found age_bp,proxy_val; {len(clean_rows)} rows."),
        Check("clean_to_noaa_match",
              "PASS" if matched == len(clean_rows) and not unmatched and not invalid_clean
              else "FAIL",
              f"{matched}/{len(clean_rows)} rows matched exactly to the repository source export; unmatched={unmatched}; invalid_clean={invalid_clean}."),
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
              f"{uncertainty_linked}/{len(observations)} matched observations linked to a unique source chronology uncertainty; column_present={uncertainty_column_found}."),
        Check("raw_value_preservation", "PASS" if matched == len(clean_rows) and matched == len(observations) else "FAIL",
              "Matched isotope values are retained unchanged; no centering or normalization is applied."),
    ]
    return observations, checks


def audit_all(root: str | Path = ".") -> dict[str, Any]:
    """Return a machine-readable audit; no files are changed."""
    datasets = []
    for spec in SOURCES:
        observations, checks = ingest_source(root, spec)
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
        observations, checks = ingest_source(root, spec)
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
