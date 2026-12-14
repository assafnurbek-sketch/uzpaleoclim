#!/usr/bin/env python3
"""Inventory F11 observation rows without assigning ages or interpreting proxies."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

EXPECTED_FILES = (
    "tan2024-f11_iso.txt",
    "tan2024-f11_trace.txt",
    "tan2024-f11_drought.txt",
)


class InventoryError(ValueError):
    """Raised when source integrity or tabular structure cannot be verified."""


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def read_manifest(raw_dir: Path) -> dict[str, Any]:
    path = raw_dir / "manifest.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InventoryError(f"Cannot read Case 21 source manifest: {exc}") from exc
    if manifest.get("manifest_id") != "UZPAC-TALISMAN-F11-NOAA-RAW-001":
        raise InventoryError("Unexpected or missing F11 source manifest identifier")
    records = manifest.get("files")
    if not isinstance(records, list):
        raise InventoryError("Manifest files field must be a list")
    by_name = {item.get("filename"): item for item in records if isinstance(item, dict)}
    if set(by_name) != set(EXPECTED_FILES):
        raise InventoryError("Manifest must register exactly the three expected F11 files")
    return {"manifest": manifest, "records": by_name}


def inspect_file(path: Path, expected: dict[str, Any]) -> dict[str, Any]:
    try:
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise InventoryError(f"Cannot read source file {path.name}: {exc}") from exc

    digest = sha256_bytes(raw)
    if digest != expected.get("sha256"):
        raise InventoryError(f"SHA-256 mismatch for {path.name}; source file may have changed")
    if len(raw) != expected.get("bytes"):
        raise InventoryError(f"Byte-length mismatch for {path.name}")

    variable_lines: list[str] = []
    data_rows: list[list[str]] = []
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("##"):
            variable_lines.append(line[2:].strip())
            continue
        if line.startswith("#"):
            continue
        tokens = line.split()
        if not tokens:
            continue
        data_rows.append(tokens)

    if not data_rows:
        raise InventoryError(f"No un-commented observation rows found in {path.name}")

    widths = Counter(len(row) for row in data_rows)
    if len(widths) != 1:
        raise InventoryError(
            f"Inconsistent field counts in {path.name}: "
            + ", ".join(f"{width} fields in {count} rows" for width, count in sorted(widths.items()))
        )

    duplicates = len(data_rows) - len({tuple(row) for row in data_rows})
    return {
        "filename": path.name,
        "source_url": expected.get("source_url"),
        "sha256": digest,
        "bytes": len(raw),
        "variable_definition_count": len(variable_lines),
        "variable_definition_lines": variable_lines,
        "observation_row_count": len(data_rows),
        "fields_per_row": next(iter(widths)),
        "duplicate_exact_rows": duplicates,
        "first_row_tokens": data_rows[0],
        "last_row_tokens": data_rows[-1],
        "interpretation_status": "NOT_INTERPRETED",
        "chronology_status": "NOT_ASSIGNED_TO_OBSERVATIONS",
        "climate_conversion_status": "NOT_PERFORMED",
    }


def build_inventory(raw_dir: Path) -> dict[str, Any]:
    loaded = read_manifest(raw_dir)
    files = []
    for filename in EXPECTED_FILES:
        files.append(inspect_file(raw_dir / filename, loaded["records"][filename]))
    return {
        "inventory_id": "UZPAC-TALISMAN-F11-OBSERVATION-INVENTORY-001",
        "source_manifest_id": loaded["manifest"]["manifest_id"],
        "dataset_doi": loaded["manifest"].get("dataset_doi"),
        "publication_doi": loaded["manifest"].get("publication_doi"),
        "source_retrieved_at_utc": loaded["manifest"].get("retrieved_at_utc"),
        "files": files,
        "scientific_limits": [
            "The inventory verifies file identity and row structure only.",
            "Variable definition lines are preserved verbatim; units and proxy meanings are not inferred.",
            "Commented U-Th horizons are not assigned to observation rows.",
            "No age interpolation, age-depth model, chronology posterior, resampling, or climate conversion is performed.",
            "The drought/PCA series is kept separate from isotope and trace-element series.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw/talisman_f11"))
    parser.add_argument("--output", type=Path, default=Path("reports/case23/f11_observation_inventory.json"))
    args = parser.parse_args()
    try:
        report = build_inventory(args.raw_dir)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except (OSError, InventoryError) as exc:
        print(f"F11 observation inventory stopped safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"Inventoried {len(report['files'])} F11 source files; "
        "observation rows remain uninterpreted and unaged."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
