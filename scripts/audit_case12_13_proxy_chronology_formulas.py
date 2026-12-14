#!/usr/bin/env python3
"""Read-only Case 12–13 audit of proxy provenance, chronology and formula registry."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INPUTS = (
    "data/dataset_registry.json",
    "data/formula_registry.json",
    "data/calibration_registry.json",
    "docs/phase1_data_audit_2026-12-12.md",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(root: Path, relative: str) -> dict[str, Any]:
    path = root / relative
    if not path.is_file():
        raise FileNotFoundError(f"Required audit input is missing: {relative}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {relative}")
    return value


def classify_dataset(dataset: dict[str, Any]) -> tuple[str, list[str]]:
    dataset_id = str(dataset.get("dataset_id", ""))
    status = str(dataset.get("status", ""))
    issues = [str(item) for item in dataset.get("known_issues", [])]
    if dataset_id in {"UZPAC-KS06A-D18O", "UZPAC-KS08-D18O", "UZPAC-TON1-PROXY", "UZPAC-TON2-PROXY", "UZPAC-TON1-D13C", "UZPAC-TON2-D13C"}:
        return "PARTIALLY_VERIFIED", [
            "The registered NOAA source-value match is exact for the listed cleaned series.",
            "Chronology uncertainty is linked only for a minority of rows; no full age-model posterior propagation is registered.",
            "Source-value identity does not establish a climate transfer calibration.",
            *([ "TON1 δ13C: 3791/3791 exact NOAA isotope-value matches; 4 age/value matches are ambiguous, 29 source rows lack finite age or isotope value, 22 clean ages repeat, and 26/3791 observations have a unique exact-depth chronology-uncertainty link." ] if dataset_id == "UZPAC-TON1-D13C" else []),
            *([ "TON2 δ13C: 2467/2467 exact NOAA isotope-value matches; 22 source rows lack finite age or isotope value, 9 clean ages repeat, and 46/2467 observations have a unique exact-depth chronology-uncertainty link." ] if dataset_id == "UZPAC-TON2-D13C" else []),
            *issues,
        ]
    if dataset_id == "UZPAC-TREE-RING-KYRG":
        return "NOT_VERIFIED", [
            "Site/species/source metadata, elevation, chronology quality and standardisation require source-level review.",
            "The pre-standardised composite is not by itself a validated temperature or precipitation reconstruction.",
            *issues,
        ]
    if dataset_id == "UZPAC-GULIYA-ICE":
        return "PARTIALLY_VERIFIED", [
            "A source-specific parser and decadal δ18O metadata are registered.",
            "Exact age-interval convention, chronology uncertainty and climate interpretation remain under review.",
            "Decadal δ18O is not an annual local temperature series.",
            *issues,
        ]
    if dataset_id == "UZPAC-SOLAR-TSI":
        return "PARTIALLY_VERIFIED", [
            "The parser preserves source rows and reads the named sixth column TSI (not 1.PC) and seventh column TSIErr.",
            "The series is a 22-year difference relative to the PMOD 1986 minimum (1365.57 W/m2), not absolute irradiance or annual local climate.",
            "The cal yr BP age is retained with BP reference epoch 1950; no annual averaging or local temperature conversion is allowed.",
            "Forcing-response interpretation and chronology uncertainty remain separate validation tasks.",
            *issues,
        ]
    if dataset_id.startswith("ERA5-") or dataset_id in {
        "UZPAC-CLIMATE-DAILY", "UZPAC-CLIMATE-ANNUAL", "UZPAC-SEASONAL-BASELINE",
        "UZPAC-HYDROLOGY", "UZPAC-SOIL",
    }:
        return "NOT_VERIFIED", [
            "Modelled/reanalysis context is not direct station observation.",
            "Product lineage, extraction geometry, native units, aggregation and checksums must be traceable before calibration.",
            *issues,
        ]
    return "NOT_VERIFIED", [
        f"Registry status is {status or 'unspecified'}; this audit does not promote it automatically.",
        *issues,
    ]


def build_report(root: Path = ROOT) -> dict[str, Any]:
    root = root.resolve()
    missing = [relative for relative in INPUTS if not (root / relative).is_file()]
    if missing:
        raise FileNotFoundError(f"Required Case 12–13 inputs missing: {missing}")

    datasets = read_json(root, "data/dataset_registry.json")
    formulas = read_json(root, "data/formula_registry.json")
    calibration = read_json(root, "data/calibration_registry.json")
    dataset_rows = datasets.get("datasets")
    formula_rows = formulas.get("formulas")
    if not isinstance(dataset_rows, list) or not isinstance(formula_rows, list):
        raise ValueError("Dataset and formula registries must contain arrays.")

    dataset_audit = []
    for row in dataset_rows:
        if not isinstance(row, dict):
            continue
        classification, findings = classify_dataset(row)
        dataset_audit.append({
            "dataset_id": row.get("dataset_id"),
            "path": row.get("path"),
            "provenance_class": row.get("provenance_class"),
            "source_registry_status": row.get("status"),
            "case12_status": classification,
            "calibration_eligibility": "BLOCKED" if classification != "VERIFIED" else "REVIEW_REQUIRED",
            "findings": findings,
        })

    formula_audit = []
    for row in formula_rows:
        if not isinstance(row, dict):
            continue
        formula_audit.append({
            "formula_id": row.get("id"),
            "symbol": row.get("symbol"),
            "expression": row.get("expression"),
            "units": row.get("units"),
            "source_status": row.get("status"),
            "execution_policy": row.get("execution_policy"),
            "case13_status": row.get("status"),
            "finding": row.get("finding"),
            "requirements": row.get("case2_requirements", []),
            "scientific_use": "BLOCKED_OR_EXPLORATORY_ONLY",
        })

    dataset_counts = Counter(row["case12_status"] for row in dataset_audit)
    formula_counts = Counter(row["case13_status"] for row in formula_audit)
    input_hashes = [
        {"path": relative, "sha256": sha256(root / relative)}
        for relative in INPUTS
    ]
    return {
        "schema_version": "1.0.0",
        "audit_id": "UZPAC-CASE12-13-PROXY-CHRONOLOGY-FORMULA-AUDIT",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository": "assafnurbek-sketch/uzpaleoclim",
        "audit_mode": "READ_ONLY",
        "scientific_release_status": "BLOCKED_PENDING_SOURCE_EVIDENCE_AND_INDEPENDENT_VALIDATION",
        "dataset_registry_version": datasets.get("registry_version"),
        "formula_registry_version": formulas.get("schema_version"),
        "formula_registry_declared_count": formulas.get("formula_count"),
        "formula_registry_actual_count": len(formula_audit),
        "formula_count_matches": formulas.get("formula_count") == len(formula_audit),
        "calibration_registry_scientifically_calibrated_models": calibration.get("policy", {}).get("scientifically_calibrated_models"),
        "dataset_status_counts": dict(sorted(dataset_counts.items())),
        "formula_status_counts": dict(sorted(formula_counts.items())),
        "datasets": dataset_audit,
        "formulas": formula_audit,
        "chronology_facts_from_phase1_audit": {
            "delta18o_source_value_matches": 6443,
            "delta18o_source_value_total": 6443,
            "delta18o_unique_chronology_uncertainty_links": 85,
            "delta13c_source_value_matches": 6443,
            "delta13c_source_value_total": 6443,
            "delta13c_unique_chronology_uncertainty_links": 84,
            "interpretation": "Counts are inherited from the Phase 1 audit report. They are not recomputed by this registry-only script; unmatched uncertainty values remain unknown and are never imputed.",
        },
        "calibration_findings": {
            "scientifically_calibrated_models": calibration.get("policy", {}).get("scientifically_calibrated_models"),
            "station_observations": "No traceable station-level observation series is registered.",
            "tree_ring_experiments": "Exploratory raw-RWL and PAGES2k experiments remain distinct and are not scientifically validated.",
            "modern_cave_monitoring": "The registry reports no matched modern cave monitoring isotope series for the exact target caves.",
        },
        "formula_guardrails": [
            "Do not replace unverified coefficients with guessed values.",
            "Do not interpret speleothem δ18O or δ13C as direct local temperature or precipitation measurements.",
            "Do not use the artificial lake_p mixture as a lake proxy.",
            "Do not interpret distance-only proxy weights as proxy skill.",
            "Do not use full-record standardisation, centred future windows, edge clamping or silent zero substitution as validated reconstruction methods.",
            "Do not conflate discharge (m³/s) with precipitation depth (mm) without catchment area and time integration.",
            "Keep reanalysis/modelled products distinct from station observations.",
        ],
        "input_sha256": input_hashes,
        "limitations": [
            "This is a registry-driven audit and does not independently re-download NOAA or other source files.",
            "The 6,443/85 and 6,443/84 chronology facts are carried forward from the Phase 1 audit, not recalculated here.",
            "No missing chronology uncertainty, site metadata, instrumental observations or calibration coefficients are fabricated.",
            "VERIFIED is not assigned automatically by this script.",
            "A passing software test validates audit generation, not palaeoclimate science.",
        ],
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# UzPaC Case 12–13 — Proxy, chronology and formula audit",
        "",
        f"- Created UTC: {report['created_at_utc']}",
        f"- Mode: {report['audit_mode']}",
        f"- Scientific release: {report['scientific_release_status']}",
        f"- Dataset registry version: {report['dataset_registry_version']}",
        f"- Formula registry version: {report['formula_registry_version']}",
        f"- Formula count: {report['formula_registry_actual_count']} / declared {report['formula_registry_declared_count']}",
        "",
        "## Dataset audit",
        "",
        "| Dataset | Case 12 status | Calibration |",
        "|---|---|---|",
    ]
    for row in report["datasets"]:
        lines.append(
            f"| {row['dataset_id']} | {row['case12_status']} | {row['calibration_eligibility']} |"
        )
    lines.extend(["", "## Formula status inventory", "", "| Status | Count |", "|---|---:|"])
    for status, count in report["formula_status_counts"].items():
        lines.append(f"| {status} | {count} |")
    lines.extend([
        "",
        "## Chronology evidence carried forward",
        "",
        "- δ18O: 6,443/6,443 source-value matches; 85 unique chronology-uncertainty links.",
        "- δ13C: 6,443/6,443 source-value matches; 84 unique chronology-uncertainty links.",
        "- These counts are inherited from the Phase 1 report, not recomputed in this run.",
        "",
        "## Formula guardrails",
        "",
    ])
    lines.extend(f"- {item}" for item in report["formula_guardrails"])
    lines.extend(["", "## Limitations", ""])
    lines.extend(f"- {item}" for item in report["limitations"])
    lines.extend(["", "## Input SHA-256", ""])
    lines.extend(f"- {item['path']}: {item['sha256']}" for item in report["input_sha256"])
    return "\n".join(lines) + "\n"


def write_report(report: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "case12_13_audit.json"
    markdown_path = output_dir / "case12_13_audit.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    manifest = {
        "audit_id": report["audit_id"],
        "input_sha256": report["input_sha256"],
        "outputs": [
            {"path": path.name, "sha256": sha256(path)}
            for path in (json_path, markdown_path)
        ],
        "manifest_self_hash": "omitted to avoid recursive hashing",
    }
    (output_dir / "sha256_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts" / "case12-13")
    args = parser.parse_args()
    report = build_report()
    write_report(report, args.output_dir)
    print(
        f"Case 12–13 audit written: {len(report['datasets'])} datasets, "
        f"{len(report['formulas'])} formulas; scientific release remains BLOCKED."
    )


if __name__ == "__main__":
    main()
