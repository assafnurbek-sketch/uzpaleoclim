"""Run a reproducible exploratory ML benchmark from CSV + metadata JSON."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from uzpac.science.ml_benchmark import benchmark_exploratory_models


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _number(value: str) -> float:
    if value is None or not value.strip():
        return math.nan
    try:
        return float(value)
    except ValueError:
        return math.nan


def load_benchmark_inputs(csv_path: Path, metadata_path: Path) -> dict[str, Any]:
    """Load a strict one-row-per-year matrix; missing numeric cells remain NaN."""
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    target_spec = metadata.get("target")
    feature_specs = metadata.get("features")
    if not isinstance(target_spec, dict) or not isinstance(feature_specs, list) or not feature_specs:
        raise ValueError("Metadata JSON requires one target object and a non-empty features list.")
    target_column = target_spec.get("column")
    if not isinstance(target_spec.get("metadata"), dict):
        raise ValueError("Target metadata must be an object.")
    if any(not isinstance(item, dict) or not isinstance(item.get("metadata"), dict) for item in feature_specs):
        raise ValueError("Each feature must declare a metadata object.")
    feature_columns = [item.get("column") for item in feature_specs if isinstance(item, dict)]
    if len(feature_columns) != len(feature_specs) or not isinstance(target_column, str):
        raise ValueError("Every target/feature must declare a CSV column.")
    columns = ["year", target_column, *feature_columns]
    if len(columns) != len(set(columns)):
        raise ValueError("Year, target and feature CSV columns must be unique.")

    years: list[int] = []
    target_values: list[float] = []
    feature_values: dict[str, list[float]] = {item["id"]: [] for item in feature_specs}
    if len(feature_values) != len(feature_specs) or any(not key for key in feature_values):
        raise ValueError("Every feature requires a unique non-empty id.")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or len(reader.fieldnames) != len(set(reader.fieldnames)) or any(column not in reader.fieldnames for column in columns):
            raise ValueError("CSV is missing one or more declared columns.")
        for row in reader:
            try:
                year = int(row["year"])
            except (TypeError, ValueError):
                raise ValueError("Every CSV year must be an integer calendar year.") from None
            years.append(year)
            target_values.append(_number(row[target_column]))
            for spec in feature_specs:
                feature_values[spec["id"]].append(_number(row[spec["column"]]))

    features = []
    for spec in feature_specs:
        features.append({
            "id": spec["id"],
            **spec.get("metadata", {}),
            "values": feature_values[spec["id"]],
        })
    validation = metadata.get("validation", {})
    if not isinstance(validation, dict):
        raise ValueError("Validation configuration must be an object.")
    return {
        "years": years,
        "target_values": target_values,
        "target_metadata": target_spec.get("metadata", {}),
        "features": features,
        "validation": validation,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", required=True, type=Path)
    parser.add_argument("--metadata-json", required=True, type=Path)
    parser.add_argument("--output-json", required=True, type=Path)
    parser.add_argument("--source-commit", default="UNKNOWN")
    args = parser.parse_args()

    inputs = load_benchmark_inputs(args.input_csv, args.metadata_json)
    validation = inputs.pop("validation")
    result = benchmark_exploratory_models(**inputs, **validation)
    report = {
        **result,
        "run_manifest": {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "source_commit": args.source_commit,
            "input_csv": args.input_csv.name,
            "input_csv_sha256": _sha256(args.input_csv),
            "metadata_json": args.metadata_json.name,
            "metadata_json_sha256": _sha256(args.metadata_json),
        },
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "output": str(args.output_json),
        "benchmark_executed": result["benchmark_executed"],
        "scientific_approval": result["scientific_approval"],
    }, sort_keys=True))
    return 0 if result["benchmark_executed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
