#!/usr/bin/env python3
"""Run RF/GBR/GPR exploratory benchmarks on source-verified PAGES2k/ERA5 overlap.

ERA5 is gridded reanalysis, not a station observation. Results are diagnostics
for modern overlap only and never approve a millennial proxy transfer function.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from uzpac.science.ml_benchmark import benchmark_exploratory_models

TARGETS = {
    "era5_temperature_jja_c": ("degC", "June-August mean air temperature"),
    "era5_temperature_may_sep_c": ("degC", "May-September mean air temperature"),
    "era5_precipitation_jja_mm": ("mm", "June-August precipitation total"),
    "era5_precipitation_may_sep_mm": ("mm", "May-September precipitation total"),
}
MIN_YEARS = 36


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def load_site_target_series(path: Path) -> dict[tuple[str, str], dict[int, tuple[float, float]]]:
    """Load exact annual proxy/target pairs; duplicates are errors, gaps are retained."""
    grouped: dict[tuple[str, str], dict[int, tuple[float, float]]] = defaultdict(dict)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"proxy_id", "year_CE", "proxy_value", *TARGETS}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(f"Input CSV is missing required columns: {sorted(required)}")
        for row in reader:
            proxy_id = (row.get("proxy_id") or "").strip()
            try:
                year = int(row["year_CE"])
            except (TypeError, ValueError):
                continue
            proxy_value = number(row.get("proxy_value"))
            if not proxy_id or proxy_value is None:
                continue
            for target in TARGETS:
                target_value = number(row.get(target))
                if target_value is None:
                    continue
                key = (proxy_id, target)
                if year in grouped[key]:
                    raise ValueError(f"Duplicate year {year} for {proxy_id}/{target}")
                grouped[key][year] = (proxy_value, target_value)
    return dict(grouped)


def contiguous_pairs(series: dict[int, tuple[float, float]]) -> tuple[list[int], list[float], list[float]] | None:
    years = sorted(series)
    if len(years) < MIN_YEARS:
        return None
    if any(right != left + 1 for left, right in zip(years, years[1:])):
        return None
    return years, [series[y][0] for y in years], [series[y][1] for y in years]


def build_report(input_csv: Path, source_commit: str = "UNKNOWN") -> dict[str, Any]:
    grouped = load_site_target_series(input_csv)
    records: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for (site_id, target_name), series in sorted(grouped.items()):
        paired = contiguous_pairs(series)
        if paired is None:
            skipped.append({
                "site_id": site_id,
                "target": target_name,
                "status": "NOT_RUN",
                "reason": "Fewer than 35 complete consecutive annual proxy/reanalysis pairs; no gap filling.",
                "available_pair_count": len(series),
            })
            continue
        years, proxy_values, target_values = paired
        unit, target_label = TARGETS[target_name]
        lat = None
        lon = None
        # The input CSV contains the extracted ERA5 grid coordinates per site.
        with input_csv.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("proxy_id") == site_id:
                    try:
                        lat, lon = float(row["climate_grid_latitude"]), float(row["climate_grid_longitude"])
                    except (TypeError, ValueError):
                        pass
                    break
        target_metadata = {
            "source_id": "ERA5-0.25-degree-reanalysis",
            "unit": unit,
            "spatial_support": f"ERA5 0.25-degree grid cell {lat},{lon}",
            "temporal_support": target_label + "; annual values",
            "provenance_status": "VERIFIED",
            "calibration_status": "ELIGIBLE_FOR_EXPLORATORY_MODELING",
        }
        feature = {
            "id": f"PAGES2k-{site_id}",
            "source_id": "PAGES2k-v2.0.0-Kyrgyz-tree-ring",
            "unit": "dimensionless standardized tree-ring width index (trsgi)",
            "spatial_support": f"published tree-ring chronology {site_id}",
            "temporal_support": "annual standardized chronology",
            "provenance_status": "VERIFIED",
            "calibration_status": "ELIGIBLE_FOR_EXPLORATORY_MODELING",
            "values": proxy_values,
        }
        result = benchmark_exploratory_models(
            years=years,
            target_values=target_values,
            target_metadata=target_metadata,
            features=[feature],
            min_train_years=20,
            block_years=5,
            step_years=5,
            embargo_years=1,
            min_folds=3,
            random_state=42,
        )
        records.append({
            "site_id": site_id,
            "target": target_name,
            "period_ce": [years[0], years[-1]],
            "validation_design": "expanding-window chronological blocked cross-validation; 5-year test blocks; one-year embargo; training-only baselines",
            "proxy_source": "PAGES2k v2.0.0 standardized Kyrgyz tree-ring chronology",
            "target_source": "ERA5 0.25-degree gridded reanalysis; not station observations",
            "grid": {"latitude": lat, "longitude": lon},
            **result,
        })
    return {
        "schema_version": "1.0.0",
        "report_id": "UZPAC-REAL-DATA-RF-GBR-GPR-EXPLORATORY-BENCHMARK",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_commit": source_commit,
        "input_file": input_csv.name,
        "input_sha256": sha256_file(input_csv),
        "data_provenance": "PAGES2k v2.0.0 published standardized tree-ring series paired with ERA5 reanalysis overlap",
        "models": ["random_forest", "gradient_boosting", "gaussian_process"],
        "model_run_count": sum(len(item.get("models", {})) for item in records),
        "site_target_record_count": len(records),
        "skipped": skipped,
        "records": records,
        "scientifically_validated_model_count": 0,
        "scientific_release_status": "BLOCKED",
        "claim_level": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        "limitations": [
            "ERA5 is gridded reanalysis, not direct station observation.",
            "The overlap tests modern high-frequency proxy response only; it does not validate a millennial transfer function.",
            "A single proxy feature per site is used; no cross-site pooling or synthetic observation is introduced.",
            "Gaussian-process intervals are model-based and uncalibrated unless separately verified.",
            "Only source-verified, exact annual pairs are used; missing years are not imputed.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", required=True, type=Path)
    parser.add_argument("--output-json", required=True, type=Path)
    parser.add_argument("--source-commit", default="UNKNOWN")
    args = parser.parse_args()
    report = build_report(args.input_csv, args.source_commit)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "site_target_record_count": report["site_target_record_count"],
        "model_run_count": report["model_run_count"],
        "skipped_count": len(report["skipped"]),
        "scientific_release_status": report["scientific_release_status"],
    }, sort_keys=True))
    return 0 if report["model_run_count"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
