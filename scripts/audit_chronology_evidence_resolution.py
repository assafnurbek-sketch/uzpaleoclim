#!/usr/bin/env python3
"""Audit cave isotope sample depths against NOAA U-Th dated horizons, read-only."""
# ruff: noqa: E701, E702
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
from typing import Any
from uzpac.science.d18o_ingestion import D13C_SOURCES, SOURCES, _read_noaa, _finite_number
from uzpac.science.chronology_evidence import assess_dataset_depths, build_horizons

def _chronology_age_column(spec: Any) -> str:
    """Return the exact age column used by the source NOAA chronology table."""
    return "age_corr_kaBP1950" if spec.age_unit == "cal ka BP" else "age_corr_BP1950"


def _same_age_in_source_units(source_age: Any, clean_age: Any) -> bool:
    """Match clean rows to NOAA observations before converting ka BP to years BP."""
    source_value = _finite_number(source_age)
    clean_value = _finite_number(clean_age)
    return (
        source_value is not None
        and clean_value is not None
        and round(source_value, 9) == round(clean_value, 9)
    )


def run(root: Path) -> dict[str, Any]:
    results = []
    for spec in (*SOURCES, *D13C_SOURCES):
        noaa = root / spec.noaa_path
        if not noaa.is_file():
            results.append({"source_id": spec.source_id, "status": "NOAA_SOURCE_FILE_MISSING"})
            continue
        raw, chronology, _ = _read_noaa(noaa, spec)
        age_col = _chronology_age_column(spec)
        horizons, hiatuses = build_horizons(
            chronology, age_column=age_col, uncertainty_column=spec.uncertainty_column,
            years_per_age_unit=spec.years_per_age_unit,
            uncertainty_years_per_unit=1000.0 if spec.uncertainty_unit == "ka (2σ)" else 1.0)
        if not spec.clean_path:
            sample_count = sum(
                _finite_number(row.get(spec.age_column)) is not None
                and _finite_number(row.get(spec.isotope_column)) is not None
                for row in raw
            )
            results.append({
                "source_id": spec.source_id,
                "site": spec.site,
                "proxy": "d13C" if "D13C" in spec.source_id else "d18O",
                "noaa_file": spec.noaa_path,
                "clean_file": None,
                "sample_count": sample_count,
                "chronology_horizon_count": len(horizons),
                "reported_u_th_horizon_count": spec.reported_u_th_horizon_count,
                "hiatus_boundary_count": len(hiatuses),
                "status_counts": {
                    "NO_STRUCTURED_HORIZON_TABLE_IN_NOAA_EXPORT": sample_count
                },
                "assessments": [],
                "sample_depth_link_status": "NOT_ASSESSED_NO_STRUCTURED_HORIZON_TABLE_IN_NOAA_EXPORT",
                "age_model_method_status": spec.age_model_method_status,
                "age_model_method_source": spec.age_model_method_source,
                "noaa_age_model_method_field_status": spec.noaa_age_model_method_field_status,
                "age_uncertainty_status": spec.age_uncertainty_status,
                "age_unit_verification_status": spec.age_unit_source_status,
                "age_unit_source_url": spec.age_unit_source_url,
                "repository_file_header_status": spec.repository_file_header_status,
                "source_copy_integrity_status": spec.source_copy_integrity_status,
                "note": (
                    "The publication reports four 230Th dates and linear interpolation. "
                    "The repository copy has a simplified header whose Time unit comment reports "
                    "cal yr BP with BP = 1950 CE; this agrees with NOAA parent-study metadata. "
                    "The copy has not been byte-compared with the NOAA-hosted file. The inspected "
                    "repository copy has no structured "
                    "dated-horizon table or per-observation 2σ column; the 46 isotope rows are "
                    "therefore not matched to dated horizons and receive no imputed age uncertainty."
                ),
            })
            continue
        clean = root / spec.clean_path
        if not clean.is_file():
            results.append({"source_id": spec.source_id, "status": "CLEAN_FILE_MISSING"})
            continue
        with clean.open("r", encoding="utf-8-sig", newline="") as handle:
            clean_rows = list(csv.DictReader(handle))
        depths = []
        for row in clean_rows:
            age, value = _finite_number(row.get("age_bp")), _finite_number(row.get("proxy_val"))
            if age is None or value is None: continue
            candidates = [r for r in raw
                if _same_age_in_source_units(r.get(spec.age_column), age)
                and _finite_number(r.get(spec.isotope_column)) is not None
                and round(_finite_number(r.get(spec.isotope_column)), 9) == round(value, 9)]
            if len(candidates) == 1:
                depth = _finite_number(candidates[0].get("depth_mm"))
                if depth is not None: depths.append(depth)
        results.append({"source_id": spec.source_id, "site": spec.site,
            "proxy": "d13C" if "D13C" in spec.source_id else "d18O",
            "noaa_file": spec.noaa_path, "clean_file": spec.clean_path,
            "chronology_horizon_count": len(horizons), "hiatus_boundary_count": len(hiatuses),
            "horizons": [h.__dict__ for h in horizons],
            **assess_dataset_depths(depths, horizons, hiatuses)})
    return {"audit": "NOAA cave isotope sample-depth to U-Th chronology evidence resolution",
        "status": "EVIDENCE_CLASSIFIED_NOT_IMPUTED", "datasets": results,
        "scientific_policy": [
            "Only unique exact sample-depth/date-horizon matches inherit source-reported marginal 2σ.",
            "Bracketed samples receive no interpolated age or uncertainty.",
            "Hiatus boundaries are explicit; brackets crossing hiatuses are not continuous-growth assumptions.",
            "The inspected NOAA Age_Model_Method field is blank; no posterior or cross-depth covariance is inferred.",
        "KS08-6: the publication reports four 230Th dates and linear interpolation, but the inspected NOAA isotope export has no structured dated-horizon table or per-observation 2σ column; its 46 rows per isotope remain unlinked and receive no imputed uncertainty.",
            "Read-only: source ages, isotope values and reconstruction outputs are unchanged."]}

def render(report: dict[str, Any]) -> str:
    lines = ["# Chronology evidence resolution", "", f"**Status:** {report['status']}", "",
        "| Dataset | Samples | Direct horizon | Bracketed only | Outside range | Hiatus crossing | No structured horizon table |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for item in report["datasets"]:
        c = item.get("status_counts", {})
        lines.append(f"| {item['source_id']} | {item.get('sample_count',0)} | {c.get('DIRECT_DATED_HORIZON',0)} | {c.get('BRACKETED_NO_UNCERTAINTY_PROPAGATION',0)} | {c.get('OUTSIDE_DATED_HORIZON_RANGE',0)} | {c.get('BRACKET_CROSSES_HIATUS',0)} | {c.get('NO_STRUCTURED_HORIZON_TABLE_IN_NOAA_EXPORT',0)} |")
    lines += ["", "## Scientific safeguards", ""]
    lines.extend("- "+x for x in report["scientific_policy"])
    lines += ["", "Bracketed observations are not assigned invented ages or uncertainty widths. A subsequent age-depth model requires complete dating evidence and an explicit model specification.", ""]
    return "\n".join(lines)

def main() -> int:
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--json-out",type=Path,required=True); p.add_argument("--markdown-out",type=Path,required=True)
    a=p.parse_args(); report=run(a.root); a.json_out.parent.mkdir(parents=True,exist_ok=True); a.markdown_out.parent.mkdir(parents=True,exist_ok=True)
    a.json_out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    a.markdown_out.write_text(render(report),encoding="utf-8"); print(render(report),end=""); return 0
if __name__ == "__main__": raise SystemExit(main())
