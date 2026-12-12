#!/usr/bin/env python3
"""Read-only inventory and structural quality audit for every file under data/.

The audit records evidence; it never edits source data and never labels a dataset
scientifically VERIFIED. Structural checks are not a substitute for source review.
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import re
import statistics
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_iso_date(value: Any) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _array_summary(values: list[Any]) -> dict[str, Any]:
    non_null = [value for value in values if value is not None]
    try:
        unique_count = len({json.dumps(value, sort_keys=True, ensure_ascii=False) for value in non_null})
    except (TypeError, ValueError):
        unique_count = len({repr(value) for value in non_null})
    return {
        "length": len(values),
        "non_null": len(non_null),
        "unique_non_null": unique_count,
        "first": values[0] if values else None,
        "last": values[-1] if values else None,
    }


def _find_arrays(value: Any, prefix: str = "") -> dict[str, list[Any]]:
    found: dict[str, list[Any]] = {}
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            if isinstance(child, list):
                found[path] = child
            else:
                found.update(_find_arrays(child, path))
    return found


def inspect_csv(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {"format": "csv", "parse_status": "PASS"}
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            sample = handle.read(8192)
            handle.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
            except csv.Error:
                dialect = csv.excel
            reader = csv.reader(handle, dialect)
            rows = 0
            header: list[str] = []
            blank_rows = 0
            duplicate_rows = 0
            seen_rows: set[tuple[str, ...]] = set()
            first_data: list[str] | None = None
            last_data: list[str] | None = None
            column_nonempty: list[int] = []
            for row_index, row in enumerate(reader):
                if row_index == 0:
                    header = [cell.strip() for cell in row]
                    column_nonempty = [0] * len(header)
                    continue
                if not row or not any(cell.strip() for cell in row):
                    blank_rows += 1
                    continue
                rows += 1
                normalized = tuple(cell.strip() for cell in row)
                if normalized in seen_rows:
                    duplicate_rows += 1
                else:
                    seen_rows.add(normalized)
                if first_data is None:
                    first_data = row
                last_data = row
                for index, cell in enumerate(row[:len(column_nonempty)]):
                    if cell.strip():
                        column_nonempty[index] += 1
            result.update({
                "delimiter": getattr(dialect, "delimiter", ","),
                "header": header,
                "row_count": rows,
                "blank_rows": blank_rows,
                "duplicate_rows": duplicate_rows,
                "first_row": first_data,
                "last_row": last_data,
                "column_nonempty_counts": dict(zip(header, column_nonempty)),
                "header_only": bool(header) and rows == 0,
            })
            if not header:
                result["parse_status"] = "EMPTY_OR_NO_HEADER"
            elif rows == 0:
                result["parse_status"] = "HEADER_ONLY"
    except (UnicodeDecodeError, csv.Error, OSError) as exc:
        result.update({"parse_status": "FAIL", "error": str(exc)})
    return result


def inspect_json(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {"format": "json", "parse_status": "PASS"}
    try:
        with path.open("r", encoding="utf-8-sig") as handle:
            payload = json.load(handle)
        arrays = _find_arrays(payload)
        summaries = {key: _array_summary(value) for key, value in arrays.items()}
        time_axes = {}
        for key, values in arrays.items():
            if key.rsplit(".", 1)[-1].lower() not in {"time", "date", "datetime", "year"}:
                continue
            parsed = [_parse_iso_date(value) for value in values]
            parsed = [value for value in parsed if value is not None]
            if len(parsed) >= 2:
                steps = [(right - left).days for left, right in zip(parsed, parsed[1:])]
                positive_steps = [step for step in steps if step > 0]
                time_axes[key] = {
                    "valid_date_count": len(parsed),
                    "first": parsed[0].isoformat(),
                    "last": parsed[-1].isoformat(),
                    "median_step_days": statistics.median(positive_steps) if positive_steps else None,
                    "unique_step_days": sorted(set(positive_steps))[:20],
                }
        result.update({
            "root_type": type(payload).__name__,
            "array_summaries": summaries,
            "array_count": len(arrays),
            "time_axes": time_axes,
        })
        repeated = []
        for key, values in arrays.items():
            if len(values) >= 24:
                non_null = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
                unique = len(set(non_null))
                if len(non_null) >= 24 and unique <= 4:
                    repeated.append({"array": key, "length": len(values), "unique_numeric_values": unique})
        result["low_cardinality_numeric_arrays"] = repeated
        if not payload:
            result["parse_status"] = "EMPTY_JSON"
    except (UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
        result.update({"parse_status": "FAIL", "error": str(exc)})
    return result


def inspect_text(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
            lines = [next(handle, "") for _ in range(120)]
        metadata_lines = [line.strip() for line in lines if line.lstrip().startswith(("#", "##"))]
        metadata = {}
        for line in metadata_lines:
            match = re.match(r"^#\s*([A-Za-z0-9_]+):\s*(.*?)\s*$", line)
            if match:
                metadata[match.group(1)] = match.group(2)
        return {
            "format": "text",
            "parse_status": "PASS",
            "line_sample_count": len([line for line in lines if line]),
            "metadata": metadata,
            "metadata_line_sample": metadata_lines[:20],
        }
    except OSError as exc:
        return {"format": "text", "parse_status": "FAIL", "error": str(exc)}


def inspect_file(path: Path, data_root: Path) -> dict[str, Any]:
    relative = path.relative_to(data_root.parent).as_posix()
    size = path.stat().st_size
    suffix = path.suffix.lower()
    if suffix == ".csv":
        content = inspect_csv(path)
    elif suffix == ".json":
        content = inspect_json(path)
    elif suffix in {".txt", ".tsv", ".dat", ".rwl"}:
        content = inspect_text(path)
    else:
        content = {"format": suffix.lstrip(".") or "unknown", "parse_status": "NOT_PARSED"}

    sidecar_candidates = [
        path.with_name(path.name + ".provenance.json"),
        path.with_suffix(".provenance.json"),
    ]
    sidecar = next((candidate for candidate in sidecar_candidates if candidate.is_file()), None)

    flags: list[str] = []
    if size == 0:
        flags.append("zero_byte_file")
    if content.get("parse_status") in {"FAIL", "EMPTY_OR_NO_HEADER", "HEADER_ONLY", "EMPTY_JSON"}:
        flags.append("structural_data_issue")
    if content.get("low_cardinality_numeric_arrays"):
        flags.append("long_numeric_arrays_with_at_most_four_values")
    if relative.startswith("data/era5_master_") and content.get("header_only"):
        flags.append("legacy_era5_master_header_only")
    if relative.startswith(("data/era5_safe_daily_", "data/era5_local_seasonal_", "data/era5_local_master_")) and suffix == ".json":
        time_axes = content.get("time_axes", {})
        if time_axes:
            cadence = next(iter(time_axes.values())).get("median_step_days")
            if cadence is not None and cadence > 1.5:
                flags.append("temporal_axis_not_daily")
            else:
                flags.append("safe_daily_temporal_axis_requires_review")
    if relative.startswith("data/") and suffix in {".csv", ".json"} and sidecar is None:
        flags.append("no_matching_provenance_sidecar")

    status = "NOT_VERIFIED" if (
        "structural_data_issue" in flags
        or "zero_byte_file" in flags
        or "temporal_axis_not_daily" in flags
    ) else "PARTIALLY_VERIFIED"
    return {
        "path": relative,
        "size_bytes": size,
        "sha256": sha256_file(path),
        "provenance_sidecar": sidecar.relative_to(data_root.parent).as_posix() if sidecar else None,
        "audit_status": status,
        "flags": flags,
        **content,
    }


def _summarize_d18o(root: Path) -> dict[str, Any] | None:
    try:
        from uzpac.science.d18o_ingestion import audit_all
        report = audit_all(root)
    except (ImportError, OSError, ValueError):
        return None
    datasets = []
    for dataset in report.get("datasets", []):
        checks = {item["name"]: item["status"] for item in dataset.get("checks", [])}
        datasets.append({
            "source_id": dataset["source"]["source_id"],
            "observations": dataset["observation_count"],
            "checks": checks,
        })
    return {
        "overall_status": report.get("overall_status"),
        "datasets": datasets,
        "total_observations": sum(item["observations"] for item in datasets),
    }


def _summarize_d13c(root: Path) -> dict[str, Any] | None:
    try:
        from uzpac.science.d18o_ingestion import audit_d13c_all
        report = audit_d13c_all(root)
    except (ImportError, OSError, ValueError):
        return None
    datasets = []
    for dataset in report.get("datasets", []):
        checks = {item["name"]: item["status"] for item in dataset.get("checks", [])}
        datasets.append({
            "source_id": dataset["source"]["source_id"],
            "observations": dataset["observation_count"],
            "checks": checks,
        })
    return {
        "overall_status": report.get("overall_status"),
        "datasets": datasets,
        "total_observations": sum(item["observations"] for item in datasets),
    }


def _summarize_dataset_registry(root: Path) -> dict[str, Any] | None:
    path = root / "data" / "dataset_registry.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        entries = payload.get("datasets", []) if isinstance(payload, dict) else []
        ids = [entry.get("dataset_id") for entry in entries if isinstance(entry, dict)]
        duplicate_ids = sorted(key for key, count in Counter(ids).items() if key and count > 1)
        reviewed = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            dataset_path = entry.get("path", "")
            match_count = None if not dataset_path or ":" in dataset_path else len(glob.glob(str(root / dataset_path), recursive=True))
            reviewed.append({
                "dataset_id": entry.get("dataset_id"),
                "path": dataset_path,
                "declared_status": entry.get("status"),
                "path_match_count": match_count,
            })
        return {
            "entry_count": len(entries),
            "duplicate_dataset_ids": duplicate_ids,
            "entries": reviewed,
            "status": "PARTIALLY_VERIFIED",
            "note": "Registry consistency and path presence only; declared statuses are retained as source metadata, not independently certified.",
        }
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "NOT_VERIFIED", "reason": str(exc)}


def _summarize_tree_ring_sources(files: list[dict[str, Any]]) -> dict[str, Any] | None:
    sources = [
        item for item in files
        if item["path"].startswith("data/treerings/") and item["path"].endswith(".txt")
    ]
    if not sources:
        return None
    metadata = [item.get("metadata", {}) for item in sources]
    coordinates = [
        (item.get("Northernmost_Latitude"), item.get("Easternmost_Longitude"))
        for item in metadata
        if item.get("Northernmost_Latitude") and item.get("Easternmost_Longitude")
    ]
    coordinate_counts = Counter(coordinates)
    return {
        "raw_source_file_count": len(sources),
        "publication_dois": sorted({item.get("DOI") for item in metadata if item.get("DOI")}),
        "time_units": sorted({item.get("Time_Unit") for item in metadata if item.get("Time_Unit")}),
        "species": sorted({item.get("Species_Name") for item in metadata if item.get("Species_Name")}),
        "missing_elevation_count": sum(
            not item.get("Elevation_m") or item.get("Elevation_m") == "None"
            for item in metadata
        ),
        "repeated_coordinate_groups": [
            {"latitude": lat, "longitude": lon, "source_count": count}
            for (lat, lon), count in coordinate_counts.items() if count > 1
        ],
        "sites": [
            {
                "file": item["path"],
                "site": item.get("metadata", {}).get("Site_Name"),
                "first_year": item.get("metadata", {}).get("First_Year"),
                "last_year": item.get("metadata", {}).get("Last_Year"),
                "latitude": item.get("metadata", {}).get("Northernmost_Latitude"),
                "longitude": item.get("metadata", {}).get("Easternmost_Longitude"),
                "elevation_m": item.get("metadata", {}).get("Elevation_m"),
                "doi": item.get("metadata", {}).get("DOI"),
            }
            for item in sources
        ],
        "status": "PARTIALLY_VERIFIED",
        "note": "NOAA source metadata extracted; chronology quality, detrending, sampling design and regional representativeness require specialist review.",
    }


def _summarize_site_registry(root: Path) -> dict[str, Any] | None:
    path = root / "data" / "master_220_sites.json"
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        sites = payload.get("sites", []) if isinstance(payload, dict) else []
        if not isinstance(sites, list):
            return {"status": "NOT_VERIFIED", "reason": "sites is not an array"}
        required = ("region", "period_start_ce", "period_end_ce", "geo_unit")
        missing = {key: sum(not site.get(key) for site in sites if isinstance(site, dict)) for key in required}
        names = [site.get("name") for site in sites if isinstance(site, dict)]
        duplicate_names = sorted(name for name, count in Counter(names).items() if name and count > 1)
        return {
            "site_count": len(sites),
            "missing_required_fields": missing,
            "duplicate_names": duplicate_names,
            "status": "PARTIALLY_VERIFIED" if any(missing.values()) or duplicate_names else "NOT_VERIFIED",
            "note": "Completeness and duplicate-name screening only; not an archaeological chronology or identity validation.",
        }
    except (OSError, json.JSONDecodeError) as exc:
        return {"status": "NOT_VERIFIED", "reason": str(exc)}


def _era5_findings(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    safe_daily = [item for item in files if item["path"].startswith("data/era5_safe_daily_")]
    local_seasonal = [item for item in files if item["path"].startswith("data/era5_local_seasonal_")]
    master = [item for item in files if item["path"].startswith("data/era5_master_") and item["path"].endswith(".csv")]
    local_master = [item for item in files if item["path"].startswith("data/era5_local_master_")]

    header_only = [item["path"] for item in master if item.get("header_only")]
    if master:
        findings.append({
            "dataset_group": "era5_master_csv",
            "file_count": len(master),
            "header_only_count": len(header_only),
            "header_only_files": header_only,
            "status": "NOT_VERIFIED" if header_only else "PARTIALLY_VERIFIED",
            "interpretation": "Header-only files contain no observations and must not enter calibration or training.",
        })

    low_cardinality = []
    for item in safe_daily + local_master + local_seasonal:
        if item.get("low_cardinality_numeric_arrays"):
            low_cardinality.append({
                "path": item["path"],
                "arrays": item["low_cardinality_numeric_arrays"],
            })
    safe_daily_non_daily = [
        {"path": item["path"], "time_axes": item.get("time_axes", {})}
        for item in safe_daily
        if "temporal_axis_not_daily" in item.get("flags", [])
    ]
    if safe_daily:
        findings.append({
            "dataset_group": "era5_safe_daily_json",
            "file_count": len(safe_daily),
            "low_cardinality_files": len([item for item in safe_daily if item.get("low_cardinality_numeric_arrays")]),
            "non_daily_time_axis_files": len(safe_daily_non_daily),
            "examples": low_cardinality[:20],
            "non_daily_examples": safe_daily_non_daily[:10],
            "status": "NOT_VERIFIED" if low_cardinality or safe_daily_non_daily else "PARTIALLY_VERIFIED",
            "interpretation": "A filename is not evidence of daily cadence. Inspect actual time axis and data resolution before use.",
        })
    if local_seasonal:
        local_seasonal_low = [item for item in local_seasonal if item.get("low_cardinality_numeric_arrays")]
        local_seasonal_non_daily = [item for item in local_seasonal if "temporal_axis_not_daily" in item.get("flags", [])]
        findings.append({
            "dataset_group": "era5_local_seasonal_json",
            "file_count": len(local_seasonal),
            "low_cardinality_files": len(local_seasonal_low),
            "non_daily_time_axis_files": len(local_seasonal_non_daily),
            "examples": [{"path": item["path"], "arrays": item["low_cardinality_numeric_arrays"]} for item in local_seasonal_low[:20]],
            "non_daily_examples": [{"path": item["path"], "time_axes": item.get("time_axes", {})} for item in local_seasonal_non_daily[:10]],
            "status": "NOT_VERIFIED" if local_seasonal_low or local_seasonal_non_daily else "PARTIALLY_VERIFIED",
            "interpretation": "These files carry a daily-named nested axis but monthly date steps and low-cardinality values; do not treat them as daily instrumental observations.",
        })
    if local_master:
        local_master_low = [item for item in local_master if item.get("low_cardinality_numeric_arrays")]
        local_master_non_daily = [item for item in local_master if "temporal_axis_not_daily" in item.get("flags", [])]
        findings.append({
            "dataset_group": "era5_local_master_json",
            "file_count": len(local_master),
            "low_cardinality_files": len(local_master_low),
            "non_daily_time_axis_files": len(local_master_non_daily),
            "examples": [{"path": item["path"], "arrays": item["low_cardinality_numeric_arrays"]} for item in local_master_low[:20]],
            "non_daily_examples": [{"path": item["path"], "time_axes": item.get("time_axes", {})} for item in local_master_non_daily[:10]],
            "status": "NOT_VERIFIED" if local_master_low or local_master_non_daily else "PARTIALLY_VERIFIED",
            "interpretation": "These legacy values are monthly, low-cardinality cache data and are not eligible for annual calibration or ML training.",
        })
    return findings


def build_report(root: str | Path = ".") -> dict[str, Any]:
    root = Path(root).resolve()
    data_root = root / "data"
    if not data_root.is_dir():
        raise FileNotFoundError(f"Data directory not found: {data_root}")
    paths = sorted(path for path in data_root.rglob("*") if path.is_file())
    files = [inspect_file(path, data_root) for path in paths]
    parse_failures = [item["path"] for item in files if item.get("parse_status") == "FAIL"]
    not_verified = [item["path"] for item in files if item["audit_status"] == "NOT_VERIFIED"]
    return {
        "audit_name": "UzPaC Phase 1 — data and chronology inventory",
        "audit_version": "1.0.0",
        "read_only": True,
        "scientific_verification_claimed": False,
        "policy": "No file receives VERIFIED from structural automation. Preserve source files; unresolved data are excluded from scientific use until reviewed.",
        "repository_root": ".",
        "data_file_count": len(files),
        "total_bytes": sum(item["size_bytes"] for item in files),
        "format_counts": dict(Counter(item["format"] for item in files)),
        "parse_failure_count": len(parse_failures),
        "not_verified_file_count": len(not_verified),
        "parse_failures": parse_failures,
        "era5_findings": _era5_findings(files),
        "d18o_source_audit": _summarize_d18o(root),
        "d13c_source_audit": _summarize_d13c(root),
        "tree_ring_sources": _summarize_tree_ring_sources(files),
        "dataset_registry": _summarize_dataset_registry(root),
        "archaeological_site_registry": _summarize_site_registry(root),
        "files": files,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# UzPaC 1-bosqich: ma’lumotlar va xronologiya auditi",
        "",
        "**Audit turi:** read-only inventarizatsiya va strukturaviy sifat tekshiruvi  ",
        "**Ilmiy validatsiya holati:** yakunlanmagan; avtomatik tekshiruv hech bir ma’lumotni ilmiy VERIFIED deb e’lon qilmaydi.",
        "",
        "## Umumiy inventarizatsiya",
        "",
        f"- data/ fayllari: **{report['data_file_count']}**",
        f"- Umumiy hajm: **{report['total_bytes']:,} bytes**",
        f"- Formatlar: {json.dumps(report['format_counts'], ensure_ascii=False, sort_keys=True)}",
        f"- Parse xatolari: **{report['parse_failure_count']}**",
        f"- Strukturaviy jihatdan NOT_VERIFIED fayllar: **{report['not_verified_file_count']}**",
        "",
        "## ERA5 guruhlari",
        "",
    ]
    for finding in report["era5_findings"]:
        lines.extend([
            f"### {finding['dataset_group']}",
            "",
            f"- Fayllar: {finding['file_count']}",
            f"- Holat: **{finding['status']}**",
            f"- Izoh: {finding['interpretation']}",
        ])
        if "header_only_count" in finding:
            lines.append(f"- Faqat sarlavhadan iborat fayllar: {finding['header_only_count']}")
        if "low_cardinality_files" in finding:
            lines.append(f"- 4 yoki undan kam noyob sonli qiymatli fayllar: {finding['low_cardinality_files']}")
        lines.append("")
    d18o = report.get("d18o_source_audit")
    if d18o:
        lines.extend([
            "## Speleotema δ18O manba auditi",
            "",
            f"- Umumiy holat: **{d18o['overall_status']}**",
            f"- Jami kuzatuvlar: **{d18o['total_observations']}**",
            "",
            "| Dataset | Kuzatuvlar | Manba mosligi | Yosh birligi | Noaniqlik |",
            "|---|---:|---|---|---|",
        ])
        for item in d18o["datasets"]:
            checks = item["checks"]
            lines.append(
                f"| {item['source_id']} | {item['observations']} | "
                f"{checks.get('clean_to_noaa_match', 'NOT CHECKED')} | "
                f"{checks.get('age_units', 'NOT CHECKED')} | "
                f"{checks.get('age_uncertainty', 'NOT CHECKED')} |"
            )
        lines.append("")
    d13c = report.get("d13c_source_audit")
    if d13c:
        lines.extend([
            "## Speleotema δ13C manba auditi",
            "",
            f"- Umumiy holat: **{d13c['overall_status']}**",
            f"- Jami kuzatuvlar: **{d13c['total_observations']}**",
            "",
            "| Dataset | Kuzatuvlar | Manba mosligi | Yosh birligi | Noaniqlik |",
            "|---|---:|---|---|---|",
        ])
        for item in d13c["datasets"]:
            checks = item["checks"]
            lines.append(
                f"| {item['source_id']} | {item['observations']} | "
                f"{checks.get('clean_to_noaa_match', 'NOT CHECKED')} | "
                f"{checks.get('age_units', 'NOT CHECKED')} | "
                f"{checks.get('age_uncertainty', 'NOT CHECKED')} |"
            )
        lines.append("")
    registry = report.get("dataset_registry")
    if registry:
        missing_registry_paths = [item for item in registry["entries"] if item["path_match_count"] == 0]
        lines.extend([
            "## Dataset registry",
            "",
            f"- Ro‘yxatdagi datasetlar: **{registry['entry_count']}**",
            f"- Takrorlangan dataset ID: {json.dumps(registry['duplicate_dataset_ids'], ensure_ascii=False)}",
            f"- Topilmagan aniq/glob yo‘llar: {json.dumps(missing_registry_paths, ensure_ascii=False)}",
            f"- Holat: **{registry['status']}**",
            "",
        ])
    tree_rings = report.get("tree_ring_sources")
    if tree_rings:
        lines.extend([
            "## Daraxt halqalari manbalari",
            "",
            f"- NOAA xom fayllari: **{tree_rings['raw_source_file_count']}**",
            f"- DOI: {', '.join(tree_rings['publication_dois'])}",
            f"- Balandlik ko‘rsatilmagan fayllar: **{tree_rings['missing_elevation_count']}**",
            f"- Bir xil koordinatali guruhlar: {json.dumps(tree_rings['repeated_coordinate_groups'], ensure_ascii=False)}",
            f"- Holat: **{tree_rings['status']}**",
            "",
        ])
    sites = report.get("archaeological_site_registry")
    if sites:
        lines.extend([
            "## Arxeologik saytlar reyestri",
            "",
            f"- Saytlar soni: **{sites.get('site_count', 0)}**",
            f"- Yetishmayotgan maydonlar: {json.dumps(sites.get('missing_required_fields', {}), ensure_ascii=False)}",
            f"- Takrorlangan nomlar: {json.dumps(sites.get('duplicate_names', []), ensure_ascii=False)}",
            f"- Holat: **{sites.get('status')}**",
            f"- Izoh: {sites.get('note', sites.get('reason', ''))}",
            "",
        ])
    lines.extend([
        "## Fayllar bo‘yicha inventarizatsiya",
        "",
        "| Fayl | Hajm (B) | SHA-256 | Holat | Belgilar |",
        "|---|---:|---|---|---|",
    ])
    for item in report["files"]:
        flags = ", ".join(item["flags"]) or "—"
        lines.append(
            f"| {item['path']} | {item['size_bytes']} | {item['sha256'][:16]}… | "
            f"{item['audit_status']} | {flags} |"
        )
    lines.extend([
        "",
        "## Talqin va cheklovlar",
        "",
        "- SHA-256 fayl yaxlitligini qayta tekshirish uchun beriladi; u manbaning ilmiy ishonchliligini tasdiqlamaydi.",
        "- CSV/JSON parse, qatorlar soni, takrorlar va qiymatlar xilma-xilligi faqat strukturaviy dalildir.",
        "- ERA5 nomidagi faylning o‘zi uning haqiqatan kunlik yoki kuzatuv ma’lumoti ekanini isbotlamaydi.",
        "- δ18O auditidagi 100% manba qiymati mosligi xronologik noaniqlik to‘liq bog‘langanini anglatmaydi.",
        "- NOT_VERIFIED fayllar o‘chirilmaydi; ularni ilmiy hisoblashdan chetda saqlash va alohida tekshirish kerak.",
        "- Arxeologik o‘simlik qoldiqlari inson tanlovi, xo‘jalik va saqlanish omillaridan ajratilmasdan to‘g‘ridan-to‘g‘ri iqlim o‘lchovi sifatida ishlatilmaydi.",
        "",
        "## Takrorlash",
        "",
        "~~~bash",
        "python scripts/audit_phase1_data.py --json-out results/phase1_data_audit.json --markdown-out docs/phase1_data_audit.md",
        "~~~",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--json-out", help="Write machine-readable report")
    parser.add_argument("--markdown-out", help="Write Markdown report")
    args = parser.parse_args()
    report = build_report(args.root)
    markdown = render_markdown(report)
    print(markdown, end="")
    if args.json_out:
        output = Path(args.json_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.markdown_out:
        output = Path(args.markdown_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(markdown, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
