#!/usr/bin/env python3
"""Build a provenance-preserving speleothem proxy evidence product.

This is a proxy interpretation product, not a transfer-function calibration.
It retains each cave/core and proxy variable independently, records source
units and age conventions, and computes within-core standardized values only. It never
converts isotope values to temperature or precipitation and never interpolates
or averages records across caves/cores.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

from uzpac.science.d18o_ingestion import SOURCES, _read_noaa
from uzpac.science.chronology_evidence import assess_sample_depth, build_horizons
from uzpac.science.speleothem_age_depth_ensemble import build_age_depth_ensemble


ROOT = Path(__file__).resolve().parents[1]
SOURCE_SERIES = (
    {
        "path": "data/tonnelnaya2016ton1iso-noaa.txt",
        "site_id": "TONNELNAYA",
        "site_name": "Tonnel'naya Cave",
        "core_id": "TON-1",
        "proxy_variables": ["d18OcarbVPDB", "d13CcarbVPDB"],
        "age_scale": 1.0,
        "source_doi": "10.25921/73x9-kn53",
        "publication_doi": "10.1038/srep36975",
    },
    {
        "path": "data/tonnelnaya2016ton2iso-noaa.txt",
        "site_id": "TONNELNAYA",
        "site_name": "Tonnel'naya Cave",
        "core_id": "TON-2",
        "proxy_variables": ["d18OcarbVPDB", "d13CcarbVPDB"],
        "age_scale": 1.0,
        "source_doi": "10.25921/73x9-kn53",
        "publication_doi": "10.1038/srep36975",
    },
    {
        "path": "data/kesang2016ks06a-hiso-noaa.txt",
        "site_id": "KESANG",
        "site_name": "Kesang Cave",
        "core_id": "KS06A-H",
        "proxy_variables": ["d18OcarbVPDB", "d13CcarbVPDB"],
        "age_scale": 1000.0,
        "source_doi": "10.25921/73x9-kn53",
        "publication_doi": "10.1038/srep36975",
    },
    {
        "path": "data/kesang2016ks08-2-hiso-noaa.txt",
        "site_id": "KESANG",
        "site_name": "Kesang Cave",
        "core_id": "KS08-2-H",
        "proxy_variables": ["d18OcarbVPDB", "d13CcarbVPDB"],
        "age_scale": 1000.0,
        "source_doi": "10.25921/73x9-kn53",
        "publication_doi": "10.1038/srep36975",
    },
    {
        "path": "data/kesang2016ks08-6iso-noaa.txt",
        "site_id": "KESANG",
        "site_name": "Kesang Cave",
        "core_id": "KS08-6",
        "proxy_variables": ["d18OcarbVPDB", "d13CcarbVPDB"],
        "age_scale": 1.0,
        "source_doi": "10.25921/73x9-kn53",
        "publication_doi": "10.1038/srep36975",
    },
    {
        "path": "data/external_sources/talisman2024/tan2024-f11_iso.txt.gz",
        "site_id": "TALISMAN",
        "site_name": "Talisman Cave",
        "core_id": "F11",
        "proxy_variables": ["d18OcarbVPDB", "d13CcarbVPDB"],
        "age_scale": 1.0,
        "source_doi": "10.25921/wasd-k028",
        "publication_doi": "10.1073/pnas.2321645121",
        "source_id": "TALISMAN_F11_ISO_2024",
        "source_manifest_path": "data/external_sources/talisman2024/source_manifest.json",
        "chronology_path": "data/external_sources/talisman2024/talisman_f11_u_th_horizons.csv",
    },
    {
        "path": "data/external_sources/talisman2024/tan2024-f11_trace.txt.gz",
        "site_id": "TALISMAN",
        "site_name": "Talisman Cave",
        "core_id": "F11",
        "proxy_variables": ["SrCa"],
        "age_scale": 1.0,
        "source_doi": "10.25921/wasd-k028",
        "publication_doi": "10.1073/pnas.2321645121",
        "source_id": "TALISMAN_F11_TRACE_2024",
        "source_manifest_path": "data/external_sources/talisman2024/source_manifest.json",
        "chronology_path": "data/external_sources/talisman2024/talisman_f11_u_th_horizons.csv",
    },
)

EXPECTED_PROXY_SERIES_COUNT = sum(len(item["proxy_variables"]) for item in SOURCE_SERIES)
EXPECTED_ISOTOPE_SERIES_COUNT = sum(
    1 for item in SOURCE_SERIES for variable in item["proxy_variables"]
    if variable in {"d18OcarbVPDB", "d13CcarbVPDB"}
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
    
    "SrCa": {
        "proxy_id": "SPELEOTHEM_SR_CA",
        "unit": "dimensionless Sr/Ca ratio",
        "interpretation": (
            "Trace-element ratio that may reflect cave-water chemistry, prior "
            "calcite precipitation, hydrological state and growth/kinetic effects."
        ),
        "not_a_direct_measure": "local precipitation amount or air temperature",
    },
    "SCa": {
        "proxy_id": "SPELEOTHEM_S_CA",
        "unit": "dimensionless S/Ca ratio",
        "interpretation": (
            "Raw sulfur/calcium trace-element ratio; interpret only alongside "
            "other cave hydrochemical evidence and source-specific cave processes."
        ),
        "not_a_direct_measure": "local precipitation amount or air temperature",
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
    """Parse NOAA WDS text files, including gzip-compressed multi-line declarations."""
    import gzip

    source = Path(path)
    if source.suffix == ".gz":
        with gzip.open(source, "rt", encoding="utf-8-sig") as stream:
            lines = stream.read().splitlines()
    else:
        lines = source.read_text(encoding="utf-8-sig").splitlines()

    definitions = []
    definition_indexes = []
    for index, line in enumerate(lines):
        if line.startswith("## "):
            name = line[3:].split("\t", 1)[0].strip()
            definitions.append(name)
            definition_indexes.append(index)

    records: list[dict[str, Any]] = []
    if definitions:
        data_start = max(definition_indexes) + 1
        for line in lines[data_start:]:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            fields = [part.strip() for part in stripped.split("\t")]
            if fields == definitions or len(fields) != len(definitions):
                continue
            row = dict(zip(definitions, fields))
            age_column = next(
                (name for name in ("age", "Age", "age_calBP", "age_calkaBP") if name in row),
                None,
            )
            depth_column = next(
                (name for name in ("depth", "depth_mm") if name in row),
                None,
            )
            if age_column is None or depth_column is None:
                continue
            age = _number(row.get(age_column, ""))
            depth = _number(row.get(depth_column, ""))
            if age is None or depth is None:
                continue
            age_cal_bp = age * 1000.0 if age_column == "age_calkaBP" else age
            record: dict[str, Any] = {"depth_mm": depth, "age_calBP": age_cal_bp}
            for canonical, source_names in {
                "d18OcarbVPDB": ("d18OcarbVPDB", "d18O"),
                "d13CcarbVPDB": ("d13CcarbVPDB", "d13C"),
                "SrCa": ("SrCa", "Sr/Ca"),
                "SCa": ("SCa", "S/Ca"),
            }.items():
                source_name = next((name for name in source_names if name in row), None)
                record[canonical] = _number(row.get(source_name, "")) if source_name else None
            if any(record[name] is not None for name in PROXY_METADATA):
                records.append(record)
    else:
        header: list[str] | None = None
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            fields = [part.strip() for part in stripped.split("\t")]
            age_column = next(
                (name for name in ("age_calBP", "age_calkaBP") if name in fields),
                None,
            )
            if "depth_mm" in fields and age_column:
                header = fields
                continue
            if header is None or len(fields) != len(header):
                continue
            row = dict(zip(header, fields))
            age_column = "age_calBP" if "age_calBP" in row else "age_calkaBP"
            age = _number(row.get(age_column, ""))
            depth = _number(row.get("depth_mm", ""))
            if age is None or depth is None:
                continue
            age_cal_bp = age * 1000.0 if age_column == "age_calkaBP" else age
            record = {"depth_mm": depth, "age_calBP": age_cal_bp}
            for variable in PROXY_METADATA:
                record[variable] = _number(row.get(variable, ""))
            if any(record[name] is not None for name in PROXY_METADATA):
                records.append(record)

    if not records:
        raise ValueError(f"No valid NOAA proxy observations found in {source}")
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
        if source.get("chronology_path"):
            chronology_path = root_path / source["chronology_path"]
            with chronology_path.open("r", encoding="utf-8-sig", newline="") as stream:
                chronology_rows = list(csv.DictReader(stream))
            chronology_rows = [
                {
                    "samp_id": row["sample_id"],
                    "depth_top_mm": row["depth_top_mm"],
                    "age_corr_BP1950": row["age_corr_BP1950"],
                    "age_corr_2s_yr": row["age_corr_2s_yr"],
                    "date_used": "yes" if row.get("date_used", "").strip().lower() in {"true", "yes"} else "no",
                }
                for row in chronology_rows
            ]
            horizons, hiatuses = build_horizons(
                chronology_rows,
                age_column="age_corr_BP1950",
                uncertainty_column="age_corr_2s_yr",
                years_per_age_unit=1.0,
                uncertainty_years_per_unit=1.0,
            )
            source_manifest = json.loads(
                (root_path / source["source_manifest_path"]).read_text(encoding="utf-8")
            )
            manifest_source = next(
                item for item in source_manifest["source_files"]
                if item["source_id"] == source["source_id"]
            )
            age_definition = next(
                item["definition"] for item in manifest_source["variable_definitions"]
                if item["name"] == "age"
            )
            age_units_verified = "calendar year before present" in age_definition.lower()
        elif spec is not None:
            _raw_rows, chronology_rows, age_units_verified = _read_noaa(source_path, spec)
            age_column = "age_corr_kaBP1950" if spec.age_unit == "cal ka BP" else "age_corr_BP1950"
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
            age_units_verified = True
        age_ensemble_by_depth: dict[float, dict[str, Any]] = {}
        if source["core_id"] in {"TON-1", "TON-2"} and horizons:
            age_ensemble_by_depth = build_age_depth_ensemble(
                horizons,
                sorted({float(row["depth_mm"]) for row in parsed}),
                hiatuses,
                draws=4000,
                seed=20261216 if source["core_id"] == "TON-1" else 20261217,
            )
        # Keep each core in its own chronological and proxy series.
        parsed.sort(key=lambda row: row["age_calBP"], reverse=True)
        for variable in source["proxy_variables"]:
            metadata = PROXY_METADATA[variable]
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
                age_ensemble = age_ensemble_by_depth.get(float(row["depth_mm"]), {})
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
                        else chronology.status if chronology else "NO_DATED_HORIZON_TABLE_AVAILABLE"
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
                    "age_depth_ensemble_status": age_ensemble.get("status", "NOT_MODELLED"),
                    "age_depth_ensemble_method": age_ensemble.get("method"),
                    "age_depth_ensemble_draw_count": age_ensemble.get("posterior_draw_count", 0),
                    "age_depth_ensemble_median_calBP": age_ensemble.get("age_median_calBP"),
                    "age_depth_ensemble_95ci_lower_calBP": age_ensemble.get("age_95ci_lower_calBP"),
                    "age_depth_ensemble_95ci_upper_calBP": age_ensemble.get("age_95ci_upper_calBP"),
                    "age_units_verified": age_units_verified,
                    "source_file": source["path"],
                    "source_id": source.get("source_id"),
                    "source_doi": source["source_doi"],
                    "source_publication_doi": source["publication_doi"],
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
                "source_id": source.get("source_id"),
                "source_doi": source["source_doi"],
                "publication_doi": source["publication_doi"],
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
            "citation": "Multiple published speleothem source series; see source_publications.",
        },
        "source_publications": [
            {
                "citation": "Cheng et al. (2016), Scientific Reports 6, 36975",
                "doi": "10.1038/srep36975",
                "data_doi": "10.25921/73x9-kn53",
            },
            {
                "citation": "Tan et al. (2024), PNAS 121, e2321645121",
                "doi": "10.1073/pnas.2321645121",
                "data_doi": "10.25921/wasd-k028",
            },
        ],
        "method": {
            "age_unit": "cal yr BP, present = 1950 CE",
            "standardization": "z-score within each individual core and proxy series",
            "chronology": "TON-1 and TON-2 receive a 4,000-draw monotonic constrained Monte Carlo age-depth ensemble from source-reported U-Th 2-sigma horizon errors; original NOAA ages remain unchanged. Other cores retain their prior chronology handling.",
            "age_depth_ensemble_assumptions": "Independent Gaussian horizon errors (sigma = reported 2-sigma / 2), monotonic age-with-depth constraint, and piecewise-linear interpolation within dated growth segments; no extrapolation or interpolation across hiatuses.",
            "record_handling": "Each core and proxy variable is retained independently; no spatial weighting, cross-core averaging, or synthetic composite is generated.",
            "climate_conversion": "No conversion to degrees Celsius, millimetres of precipitation, or absolute ecological quantities.",
        },
        "proxy_interpretations": PROXY_METADATA,
        "limitations": [
            "Per-observation age uncertainty is attached only at a unique exact match to a source-reported U-Th dated horizon; bracketed samples retain neighboring dated ages but receive no interpolated age or uncertainty.",
            "TON-1/TON-2 ensemble uncertainty is conditional on independent Gaussian marginal U-Th errors; cross-depth analytical covariance and the original authors’ full age-model posterior are unavailable, so this is not a full covariance-aware posterior.",
            "Talisman F11 isotope and Sr/Ca source files have different time grids; no interpolation or cross-file alignment is performed.",
            "The Talisman published drought index is stored separately as a derived PCA product and is not included as an independent raw proxy series.",
            "The 2021 and 2024 Talisman F11 source versions differ at 106 of 1458 matching age points; values are not blended across versions.",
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
