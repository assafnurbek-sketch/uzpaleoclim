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
from scripts.build_speleothem_proxy_evidence import build_proxy_records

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
    proxy_records, proxy_manifest = build_proxy_records(root)
    f11_specs = (
        ("SPELEOTHEM_DELTA18O", "TALISMAN_F11_ISO_2024_D18O", "δ18O",
         "data/external_sources/talisman2024/tan2024-f11_iso.txt.gz"),
        ("SPELEOTHEM_DELTA13C", "TALISMAN_F11_ISO_2024_D13C", "δ13C",
         "data/external_sources/talisman2024/tan2024-f11_iso.txt.gz"),
        ("SPELEOTHEM_SR_CA", "TALISMAN_F11_TRACE_2024_SR_CA", "Sr/Ca",
         "data/external_sources/talisman2024/tan2024-f11_trace.txt.gz"),
    )
    for proxy_id, source_id, proxy_label, source_file in f11_specs:
        rows = [
            row for row in proxy_records
            if row["core_id"] == "F11" and row["proxy_id"] == proxy_id
        ]
        if not rows:
            continue
        statuses = [row["age_uncertainty_status"] for row in rows]
        results.append({
            "source_id": source_id,
            "site": "Talisman Cave, Kyrgyzstan",
            "proxy": proxy_label,
            "noaa_file": source_file,
            "clean_file": None,
            "sample_count": len(rows),
            "chronology_horizon_count": 33,
            "reported_u_th_horizon_count": 33,
            "hiatus_boundary_count": 0,
            "status_counts": {
                "DIRECT_DATED_HORIZON": statuses.count("SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH"),
                "BRACKETED_NO_UNCERTAINTY_PROPAGATION": statuses.count("BRACKETED_NO_UNCERTAINTY_PROPAGATION"),
                "OUTSIDE_DATED_HORIZON_RANGE": statuses.count("OUTSIDE_DATED_HORIZON_RANGE"),
            },
            "assessments": [],
            "sample_depth_link_status": "CLASSIFIED_FROM_ARCHIVED_NOAA_RAW_SOURCE",
            "age_model_method_status": "PUBLISHED_COPRA_AGE_MODEL_REPORTED_NOT_IMPORTED",
            "age_model_method_source": "https://doi.org/10.1073/pnas.2321645121",
            "noaa_age_model_method_field_status": "NOT_RECORDED_IN_NOAA_EXPORT; PUBLICATION_REPORTS_COPRA",
            "age_uncertainty_status": "SOURCE_REPORTED_MARGINAL_2SIGMA_AT_EXACT_DATED_HORIZONS_ONLY",
            "age_unit_verification_status": "VERIFIED_FROM_NOAA_SOURCE_HEADER_AND_STUDY_METADATA",
            "age_unit_source_url": "https://www.ncei.noaa.gov/access/paleo-search/study/39720",
            "repository_file_header_status": "NOAA_TEMPLATE_HEADER_VERIFIED",
            "source_copy_integrity_status": "RAW_BYTES_AND_GZIP_ROUNDTRIP_SHA256_VERIFIED",
            "note": (
                "33 exact-depth matches carry source-reported marginal 2σ values. "
                "Bracketed observations receive no interpolated age or uncertainty; "
                "outside-range observations remain unlinked. The full COPRA posterior "
                "and cross-depth covariance were not imported."
            ),
        })
    source_manifest = json.loads(
        (root / "data/external_sources/talisman2024/source_manifest.json").read_text(encoding="utf-8")
    )
    drought_source = next(
        item for item in source_manifest["source_files"]
        if item["source_id"] == "TALISMAN_F11_DROUGHT_2024"
    )
    return {"audit": "NOAA cave isotope sample-depth to U-Th chronology evidence resolution",
        "status": "EVIDENCE_CLASSIFIED_NOT_IMPUTED", "datasets": results,
        "derived_series_exclusions": [{
            "source_id": "TALISMAN_F11_DROUGHT_2024",
            "observation_count": drought_source["observation_count"],
            "status": "DERIVED_PCA_INDEX_NO_DEPTH_COLUMN_NOT_AN_INDEPENDENT_RAW_PROXY",
        }],
        "proxy_evidence_series_count": len(proxy_manifest["series"]),
        "scientific_policy": [
            "Only unique exact sample-depth/date-horizon matches inherit source-reported marginal 2σ.",
            "Bracketed samples receive no interpolated age or uncertainty.",
            "Hiatus boundaries are explicit; brackets crossing hiatuses are not continuous-growth assumptions.",
            "The inspected NOAA Age_Model_Method field is blank; no posterior or cross-depth covariance is inferred.",
            "Talisman F11: 33 exact-depth horizon matches per raw proxy series; bracketed and outside-range observations receive no imputed age or uncertainty.",
            "The full COPRA posterior is not imported; the published drought/PCA index is derived and excluded from raw proxy chronology matching.",
        "KS08-6: the publication reports four 230Th dates and linear interpolation, but the inspected NOAA isotope export has no structured dated-horizon table or per-observation 2σ column; its 46 rows per isotope remain unlinked and receive no imputed uncertainty.",
            "Read-only: source ages, isotope values and reconstruction outputs are unchanged."]}

def render(report: dict[str, Any]) -> str:
    lines = ["# Chronology evidence resolution", "", f"**Status:** {report['status']}", "",
        "| Dataset | Samples | Direct horizon | Bracketed only | Outside range | Hiatus crossing | No structured horizon table |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for item in report["datasets"]:
        c = item.get("status_counts", {})
        lines.append(f"| {item['source_id']} | {item.get('sample_count',0)} | {c.get('DIRECT_DATED_HORIZON',0)} | {c.get('BRACKETED_NO_UNCERTAINTY_PROPAGATION',0)} | {c.get('OUTSIDE_DATED_HORIZON_RANGE',0)} | {c.get('BRACKET_CROSSES_HIATUS',0)} | {c.get('NO_STRUCTURED_HORIZON_TABLE_IN_NOAA_EXPORT',0)} |")
    lines += ["", "## Derived series excluded from depth-horizon matching", ""]
    for item in report.get("derived_series_exclusions", []):
        lines.append(
            f"- {item['source_id']}: {item['observation_count']} observations; {item['status']}."
        )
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
