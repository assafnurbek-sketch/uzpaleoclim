#!/usr/bin/env python3
"""Read-only inventory and quality audit for the UzPaC dataset registry."""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = ROOT / "data" / "dataset_registry.json"
SITE_PATH = ROOT / "data" / "master_220_sites.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_sites(path: Path = SITE_PATH) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    sites = payload.get("sites")
    if not isinstance(sites, list):
        raise ValueError("Site registry must contain a 'sites' array.")

    ids = [str(site.get("site_id", "")) for site in sites]
    if any(not value for value in ids):
        raise ValueError("Every site must have a non-empty site_id.")
    duplicate_ids = sorted({value for value in ids if ids.count(value) > 1})

    invalid_coordinates = []
    missing_regions = 0
    names: dict[str, list[str]] = defaultdict(list)
    for site in sites:
        site_id = str(site.get("site_id", ""))
        try:
            lat, lon = float(site["lat"]), float(site["lon"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("coordinate outside geographic range")
        except (KeyError, TypeError, ValueError):
            invalid_coordinates.append(site_id)

        if not str(site.get("region", "")).strip():
            missing_regions += 1
        name = str(site.get("name", "")).strip()
        if name:
            names[name].append(site_id)

    duplicate_names = {
        name: site_ids for name, site_ids in sorted(names.items()) if len(site_ids) > 1
    }
    return {
        "declared_count": payload.get("count"),
        "record_count": len(sites),
        "unique_site_ids": len(set(ids)),
        "duplicate_site_ids": duplicate_ids,
        "invalid_coordinates": invalid_coordinates,
        "missing_region_count": missing_regions,
        "duplicate_name_groups": duplicate_names,
    }


def audit_dataset_files(registry: dict[str, Any], root: Path = ROOT) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for dataset in registry.get("datasets", []):
        raw_path = str(dataset.get("path", ""))
        filesystem_path = raw_path.split(":", 1)[0]
        matches = sorted(Path(item) for item in glob.glob(str(root / filesystem_path)))
        item: dict[str, Any] = {
            "dataset_id": dataset.get("dataset_id"),
            "path": raw_path,
            "status": dataset.get("status"),
            "files": [],
        }

        for path in matches:
            if not path.is_file():
                continue
            entry: dict[str, Any] = {
                "file": str(path.relative_to(root)),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            if path.suffix.lower() == ".csv":
                try:
                    with path.open("r", encoding="utf-8-sig", newline="") as stream:
                        reader = csv.DictReader(stream)
                        entry["columns"] = reader.fieldnames or []
                        entry["data_rows"] = sum(1 for _ in reader)
                except (OSError, UnicodeDecodeError, csv.Error) as exc:
                    entry["read_error"] = str(exc)
            elif path.suffix.lower() == ".json":
                try:
                    json.loads(path.read_text(encoding="utf-8"))
                    entry["json_valid"] = True
                except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    entry["json_valid"] = False
                    entry["read_error"] = str(exc)
            item["files"].append(entry)

        item["found_file_count"] = len(item["files"])
        item["found"] = bool(item["files"])
        results.append(item)
    return results


def build_report(root: Path = ROOT) -> dict[str, Any]:
    registry_path = root / "data" / "dataset_registry.json"
    site_path = root / "data" / "master_220_sites.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    sites = audit_sites(site_path)
    files = audit_dataset_files(registry, root)

    hard_errors = []
    if sites["declared_count"] != sites["record_count"]:
        hard_errors.append("Declared site count does not match the site records.")
    if sites["duplicate_site_ids"]:
        hard_errors.append("Duplicate site_id values were found.")
    if sites["invalid_coordinates"]:
        hard_errors.append("Invalid or missing geographic coordinates were found.")

    return {
        "audit_version": "0.1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "registry_version": registry.get("registry_version"),
        "site_audit": sites,
        "dataset_file_audit": files,
        "hard_errors": hard_errors,
        "warnings": [
            "Missing optional cache files are reported but are not created by this read-only audit.",
            "Repeated site names are review items, not automatically treated as duplicate site records.",
            "This audit checks structure and file integrity; it does not certify chronology, units, licensing or scientific validity.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional JSON report path.")
    parser.add_argument("--strict", action="store_true", help="Return non-zero if hard data errors exist.")
    args = parser.parse_args()

    try:
        report = build_report()
    except (OSError, ValueError, KeyError) as exc:
        print(f"Data audit could not complete: {exc}", file=sys.stderr)
        return 2

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\\n", encoding="utf-8")
    print(rendered)
    return 1 if args.strict and report["hard_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
