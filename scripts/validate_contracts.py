#!/usr/bin/env python3
"""Validate versioned UzPaC data registries and JSON Schema contracts."""
from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
PAIRS = (
    ("data/scientific_evidence_registry.json", "schemas/scientific_evidence_registry.schema.json"),
    ("schemas/module-contracts.json", "schemas/module-contract.schema.json"),
    ("data/dataset_registry.json", "schemas/dataset_registry.schema.json"),
)
SCHEMA_ONLY = (
    "schemas/proxy_measurement.schema.json",
    "schemas/archaeobotanical_sample.schema.json",
)


def main() -> int:
    errors: list[str] = []
    for data_rel, schema_rel in PAIRS:
        data_path, schema_path = ROOT / data_rel, ROOT / schema_rel
        try:
            instance = json.loads(data_path.read_text(encoding="utf-8"))
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(schema, format_checker=FormatChecker())
            for error in validator.iter_errors(instance):
                location = "/".join(str(part) for part in error.absolute_path) or "<root>"
                errors.append(f"{data_rel}:{location}: {error.message}")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"{data_rel}: {type(exc).__name__}: {exc}")

    for schema_rel in SCHEMA_ONLY:
        schema_path = ROOT / schema_rel
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(schema)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"{schema_rel}: {type(exc).__name__}: {exc}")

    if errors:
        print("\n".join(errors))
        return 1
    print(
        f"Validated {len(PAIRS)} data/schema instances and "
        f"{len(PAIRS) + len(SCHEMA_ONLY)} JSON Schemas."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
