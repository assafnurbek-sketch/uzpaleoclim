#!/usr/bin/env python3
"""Build a provenance-preserving speleothem proxy evidence product.

This is a proxy interpretation product, not a transfer-function calibration.
It retains each cave/core and isotope independently, records source units and
age conventions, and computes within-core standardized values only. It never
converts isotope values to temperature or precipitation and never interpolates
or averages records across caves/cores.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

from uzpac.science.d18o_ingestion import D13C_SOURCES, SOURCES, _read_noaa
from uzpac.science.chronology_evidence import assess_sample_depth, build_horizons


ROOT = Path(__file__).resolve().parents[1]
SOURCE_SERIES = (
    {
        "path": "data/tonnelnaya2016ton1iso-noaa.txt",
        "site_id": "TONNELNAYA",
        "site_name": "Tonnel'naya Cave",
        "core_id": "TON-1",
        "age_scale": 1.0,
        "source_doi": "10.25921/73x9-kn53",
    },
    {
        "path": "data/tonnelnaya2016ton2iso-noaa.txt",
        "site_id": "TONNELNAYA",
        "site_name": "Tonnel'naya Cave",
        "core_id": "TON-2",
        "age_scale": 1.0,
        "source_doi": "10.25921/73x9-kn53",
    },
    {
        "path": "data/kesang2016ks06a-hiso-noaa.txt",
        "site_id": "KESANG",
        "site_name": "Kesang Cave",
        "core_id": "KS06A-H",
        "age_scale": 1000.0,
        "source_doi": "10.25921/73x9-kn53",
    },
    {
        "path": "data/kesang2016ks08-2-hiso-noaa.txt",
        "site_id": "KESANG",
        "site_name": "Kesang Cave",
        "core_id": "KS08-2-H",
        "age_scale": 1000.0,
        "source_doi": "10.25921/73x9-kn53",
    },
    {
        "path": "data/kesang2016ks08-6iso-noaa.txt",
        "site_id": "KESANG",
        "site_name": "Kesang Cave",
        "core_id": "KS08-6",
        "age_scale": 1.0,
        "source_doi": "10.25921/73x9-kn53",
    },
)

PROXY_METADATA = {
    "d18OcarbVPDB": {
        "proxy_id": "SPELEOTHEM_DELTA18O",
        "unit": "per mil VPDB",
        "interpretation": (
            "Calcite oxygen-isotope signal related to precipitation-water "
            "isotopes, moisture source/trajectory and large-scale atmospheric "
            "circulation, with local hydrology and cave fractionation effects."
        ),
        "not_a_direct_measure": "local annual precipitation amount or air temperature",
    },
    "d13CcarbVPDB": {
        "proxy_id": "SPELEOTHEM_DELTA13C",
        "unit": "per mil VPDB",
        "interpretation": (
            "Local cave hydroecological signal influenced by effective "
            "infiltration, soil/vegetation productivity, drip rate, CO2 "
            "degassing and prior calcite precipitation (PCP)."
        ),
        "not_a_direct_measure": "air temperature, rainfall amount or a unique vegetation type",
    },
}


def _number(value: str) -> float | None:
    text = value.strip()
    if not text or text.upper() in {"NA", "N/A", "NULL", "-9999", "-9999.0"}:
        return None
    try:
        result = float(text)
    except ValueError:
        return None
    return result if math.isfinite(result) else None


def parse_noaa_speleothem_file(path: str | Path) -> list[dict[str, Any]]:
    """Parse the NOAA tabular data section using its declared column names."""
    source = Path(path)
    lines = source.read_text(encoding="utf-8-sig").splitlines()
    header: list[str] | None = None
    records: list[dict[str, Any]] = []
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        fields = [part.strip() for part in stripped.split("\t")]
        age_column = next((name for name in ("age_calBP", "age_calkaBP") if name in fields), None)
        if "depth_mm" in fields and age_column:
            header = fields
            continue
        if header is None:
            continue
        if len(fields) != len(header):
            continue
        row = dict(zip(header, fields))
        age_column = "age_calBP" if "age_calBP" in row else "age_calkaBP"
        age = _number(row.get(age_column, ""))
        depth = _number(row.get("depth_mm", ""))
        if age is None or depth is None:
            continue
        # NOAA uses cal yr BP in some files and cal ka BP in the Kesang H files.
        age_cal_bp = age * 1000.0 if age_column == "age_calkaBP" else age
        record: dict[str, Any] = {"depth_mm": depth, "age_calBP": age_cal_bp}
        for variable in PROXY_METADATA:
            record[variable] = _number(row.get(variable, ""))
        if record["d18OcarbVPDB"] is not None or record["d13CcarbVPDB"] is not None:
            records.append(record)
    if not records:
        raise ValueError(f"No valid NOAA isotope observations found in {source}")
    return records


def _z_scores(values: list[float]) -> list[float]:
    if len(values) < 2:
        raise ValueError("At least two observations are required for within-core standardization.")
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    sd = math.sqrt(variance)
    if sd == 0:
        raise ValueError("Cannot standardize a constant isotope series.")
    return [(value - mean) / sd for value in values]


def build_proxy_records(root: str | Path = ROOT) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    root_path = Path(root)
    output: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    for source in SOURCE_SERIES:
        source_path = root_path / source["path"]
        if not source_path.is_file():
            raise FileNotFoundError(f"Required published source file is missing: {source_path}")
        parsed = parse_noaa_speleothem_file(source_path)
        # Reuse the repository's NOAA chronology parser. Only a unique exact
        # depth-to-dated-horizon match inherits a source-reported marginal 2σ.
        core_specs = {
            "TON-1": next(item for item in SOURCES if item.source_id == "TONNELNAYA_TON1_D18O"),
            "TON-2": next(item for item in SOURCES if item.source_id == "TONNELNAYA_TON2_D18O"),
            "KS06A-H": next(item for item in SOURCES if item.source_id == "KESANG_KS06A_D18O"),
            "KS08-2-H": next(item for item in SOURCES if item.source_id == "KESANG_KS08_D18O"),
        }
        spec = core_specs.get(source["core_id"])
        if spec is not None:
            _raw_rows, chronology_rows, age_units_verified = _read_noaa(source_path, spec)
            age_column = "age_corr_kaBP" if spec.age_unit == "cal ka BP" else "age_corr_BP1950"
            horizons, hiatuses = build_horizons(
                chronology_rows,
                age_column=age_column,
                uncertainty_column=spec.uncertainty_column,
                years_per_age_unit=spec.years_per_age_unit,
                uncertainty_years_per_unit=1000.0 if spec.uncertainty_unit == "ka (2σ)" else 1.0,
            )
        else:
            # KS08-6's 46-row NOAA export has no accompanying U-Th chronology table.
            chronology_rows, horizons, hiatuses = [], [], []
            age_units_verified = True  # source declares cal yr BP in its data header
        # Keep each core in its own chronological and isotopic series.
        parsed.sort(key=lambda row: row["age_calBP"], reverse=True)
        for variable, metadata in PROXY_METADATA.items():
            present = [row for row in parsed if row[variable] is not None]
            values = [float(row[variable]) for row in present]
            if len(values) < 2:
                continue
            z_values = _z_scores(values)
            for row, z_value in zip(present, z_values):
                chronology = (
                    assess_sample_depth(row["depth_mm"], horizons, hiatuses)
                    if horizons else None
                )
                exact_horizon = (
                    chronology.lower_horizon
                    if chronology and chronology.status == "DIRECT_DATED_HORIZON"
                    else None
                )
                lower_horizon = chronology.lower_horizon if chronology else None
                upper_horizon = chronology.upper_horizon if chronology else None
                output.append({
                    "site_id": source["site_id"],
                    "site_name": source["site_name"],
                    "core_id": source["core_id"],
                    "proxy_id": metadata["proxy_id"],
                    "age_calBP": row["age_calBP"],
                    "age_reference": "1950 CE",
                    "depth_mm": row["depth_mm"],
                    "measurement_value": row[variable],
                    "measurement_unit": metadata["unit"],
                    "within_core_z": round(z_value, 8),
                    "standardization": "within_core_population_z_score",
                    "age_uncertainty_status": (
                        "SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH"
                        if exact_horizon and exact_horizon.get("uncertainty_2sigma_years") is not None
                        else chronology.status if chronology else "NO_CHRONOLOGY_HORIZONS"
                    ),
                    "age_uncertainty_2sigma_years": (
                        exact_horizon.get("uncertainty_2sigma_years") if exact_horizon else None
                    ),
                    "matched_horizon_age_calBP": (
                        exact_horizon.get("age_years_bp") if exact_horizon else None
                    ),
                    "lower_bracketing_age_calBP": (
                        lower_horizon.get("age_years_bp") if lower_horizon else None
                    ),
                    "upper_bracketing_age_calBP": (
                        upper_horizon.get("age_years_bp") if upper_horizon else None
                    ),
                    "bracketing_depth_gap_mm": chronology.depth_gap_mm if chronology else None,
                    "age_units_verified": age_units_verified,
                    "source_file": source["path"],
                    "source_doi": source["source_doi"],
                    "interpretation": metadata["interpretation"],
                    "not_a_direct_measure": metadata["not_a_direct_measure"],
                    "climate_variable_conversion": "NONE",
                    "interpolation": "NONE",
                    "cross_core_averaging": "NONE",
                })
            summaries.append({
                "site_id": source["site_id"],
                "core_id": source["core_id"],
                "proxy_id": metadata["proxy_id"],
                "source_file": source["path"],
                "n": len(present),
                "age_min_calBP": min(row["age_calBP"] for row in present),
                "age_max_calBP": max(row["age_calBP"] for row in present),
                "measurement_unit": metadata["unit"],
                "within_core_z_mean": sum(z_values) / len(z_values),
                "within_core_z_population_sd": math.sqrt(
                    sum(value * value for value in z_values) / len(z_values)
                ),
            })
    output.sort(key=lambda row: (
        row["site_id"], row["core_id"], row["proxy_id"], -row["age_calBP"]
    ))
    manifest = {
        "schema_version": "1.0.0",
        "product_id": "SPELEOTHEM_PROXY_EVIDENCE_INDICES",
        "status": "PUBLISHED_PROXY_DATA_USABLE_FOR_PALEO_INTERPRETATION",
        "calibration_status": "INSTRUMENTAL_TRANSFER_FUNCTION_PENDING",
        "source_publication": {
            "citation": "Cheng et al. (2016), Scientific Reports 6, 36975",
            "doi": "10.1038/srep36975",
            "data_doi": "10.25921/73x9-kn53",
        },
        "method": {
            "age_unit": "cal yr BP, present = 1950 CE",
            "standardization": "z-score within each individual core and isotope series",
            "chronology": "Uses published NOAA age_calBP values as supplied; no age interpolation or uncertainty reconstruction is performed.",
            "record_handling": "Each core and isotope is retained independently; no spatial weighting, cross-core averaging, or synthetic composite is generated.",
            "climate_conversion": "No conversion to degrees Celsius, millimetres of precipitation, or absolute ecological quantities.",
        },
        "proxy_interpretations": PROXY_METADATA,
        "limitations": [
            "Per-observation age uncertainty is attached only at a unique exact match to a source-reported U-Th dated horizon; bracketed samples retain neighboring dated ages but receive no interpolated age or uncertainty.",
            "Marginal 2σ horizon widths do not provide cross-depth covariance or a complete age-depth posterior; they are not sufficient by themselves for a chronology Monte Carlo ensemble.",
            "A within-core z-score is a relative standardized proxy value, not a physical climate variable and not directly comparable in absolute magnitude between cores.",
            "δ18O is interpreted as a precipitation-isotope/moisture-source and circulation signal; it is not a universal monotonic rainfall or temperature gauge.",
            "δ13C is interpreted as a local hydroecological signal affected by vegetation/soil, infiltration, drip rate, CO2 degassing and PCP; the same sign need not imply the same mechanism at every cave or interval.",
            "Modern cave monitoring and farmed-calcite observations remain unavailable for direct target-site instrumental transfer calibration.",
        ],
        "series": summaries,
        "observation_count": len(output),
        "synthetic_observations_created": False,
    }
    return output, manifest


def write_proxy_product(output_dir: str | Path, root: str | Path = ROOT) -> dict[str, Any]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    records, manifest = build_proxy_records(root)
    csv_path = destination / "speleothem_proxy_evidence_indices.csv"
    manifest_path = destination / "speleothem_proxy_evidence_manifest.json"
    fieldnames = list(records[0])
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "csv_path": str(csv_path),
        "manifest_path": str(manifest_path),
        "observation_count": len(records),
        "series_count": len(manifest["series"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default=str(ROOT / "results"))
    args = parser.parse_args()
    result = write_proxy_product(args.output_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
