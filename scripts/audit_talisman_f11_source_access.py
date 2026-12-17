#!/usr/bin/env python3
"""Audit access and structural completeness of published Talisman F11 data files.

Downloads are kept in the audit output directory, never written into the
repository data tree. A successful HTTP response is not treated as proof that
a proxy series is present: metadata-only NOAA exports are explicitly flagged.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import signal
import threading
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree

SOURCES = (
    {
        "source_id": "TALISMAN_F11_ISO_2024",
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_iso.txt",
        "filename": "tan2024-f11_iso.txt",
        "kind": "NOAA_SPELEOTHEM_PROXY",
    },
    {
        "source_id": "TALISMAN_F11_TRACE_2024",
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_trace.txt",
        "filename": "tan2024-f11_trace.txt",
        "kind": "NOAA_SPELEOTHEM_PROXY",
    },
    {
        "source_id": "TALISMAN_F11_DROUGHT_2024",
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_drought.txt",
        "filename": "tan2024-f11_drought.txt",
        "kind": "NOAA_DERIVED_INDEX",
    },
    {
        "source_id": "TALISMAN_F11_ISO_2021_PARTIAL",
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/talisman2021f11iso-noaa.txt",
        "filename": "talisman2021f11iso-noaa.txt",
        "kind": "NOAA_SPELEOTHEM_PROXY_PARTIAL_PERIOD",
    },
    {
        "source_id": "PNAS_2024_DATASET_S01",
        "url": "https://www.pnas.org/doi/suppl/10.1073/pnas.2321645121/suppl_file/pnas.2321645121.sd01.xlsx",
        "filename": "pnas.2321645121.sd01.xlsx",
        "kind": "PUBLISHED_SUPPLEMENTARY_DATA",
    },
)

def parse_noaa_structure(text: str) -> dict:
    """Parse NOAA WDS multi-line ## variable declarations and following rows."""
    lines = text.lstrip("\ufeff").splitlines()
    horizon_rows = [
        line for line in lines
        if re.match(r"^\s*#\s*F11-\S+\s", line)
    ]
    definitions = []
    definition_indexes = []
    for i, line in enumerate(lines):
        if line.startswith("## "):
            parts = line[3:].split("\t", 1)
            variable = parts[0].strip()
            definitions.append({
                "name": variable,
                "definition": parts[1].strip() if len(parts) > 1 else "",
            })
            definition_indexes.append(i)

    columns = [item["name"] for item in definitions]
    data_rows = []
    malformed_rows = 0
    if columns:
        data_start = max(definition_indexes) + 1
        for line in lines[data_start:]:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            fields = [part.strip() for part in stripped.split("\t")]
            if fields == columns:
                # NOAA files repeat the variable names as a plain tabular header.
                continue
            if len(fields) == len(columns):
                data_rows.append(fields)
            else:
                malformed_rows += 1

    age_name = next((name for name in columns if name.lower() == "age"), None)
    depth_name = next((name for name in columns if name.lower() == "depth"), None)
    def numeric_range(column_name):
        if column_name is None:
            return None
        index = columns.index(column_name)
        values = []
        for row in data_rows:
            try:
                value = float(row[index])
            except (TypeError, ValueError):
                continue
            if value == value and abs(value) != float("inf"):
                values.append(value)
        return {"min": min(values), "max": max(values)} if values else None

    return {
        "line_count": len(lines),
        "data_header_found": bool(columns),
        "data_columns": columns,
        "variable_definitions": definitions,
        "data_row_count": len(data_rows),
        "malformed_data_row_count": malformed_rows,
        "chronology_horizon_rows": len(horizon_rows),
        "age_range": numeric_range(age_name),
        "depth_range": numeric_range(depth_name),
    }

def inspect_xlsx(path: Path) -> dict:
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            workbook = archive.read("xl/workbook.xml")
        root = ElementTree.fromstring(workbook)
        sheets = [
            node.attrib.get("name")
            for node in root.iter()
            if node.tag.endswith("}sheet")
        ]
        return {"valid_xlsx_container": True, "sheet_names": sheets, "zip_members": len(names)}
    except Exception as exc:
        return {"valid_xlsx_container": False, "xlsx_error": str(exc)}

def fetch_source(source: dict, output_dir: Path) -> dict:
    result = {**source, "http_status": None, "download_status": "FETCH_FAILED"}
    try:
        request = urllib.request.Request(
            source["url"],
            headers={"User-Agent": "UzPaC-source-access-audit/1.0"},
        )
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = response.read()
            result["http_status"] = response.status
            result["content_type"] = response.headers.get("Content-Type")
            result["content_length_header"] = response.headers.get("Content-Length")
        result["byte_count"] = len(payload)
        result["sha256"] = hashlib.sha256(payload).hexdigest()
        if not payload:
            result["download_status"] = "EMPTY_RESPONSE"
            return result
        target = output_dir / source["filename"]
        target.write_bytes(payload)
        result["local_artifact_path"] = target.name
        if source["filename"].endswith(".txt"):
            text = payload.decode("utf-8-sig", errors="replace")
            result.update(parse_noaa_structure(text))
            if result["data_row_count"] > 0:
                result["download_status"] = "RAW_DATA_PRESENT"
            elif result["data_header_found"]:
                result["download_status"] = "VARIABLE_METADATA_WITHOUT_DATA_ROWS"
            else:
                result["download_status"] = "METADATA_OR_CHRONOLOGY_ONLY"
        elif source["filename"].endswith(".xlsx"):
            result.update(inspect_xlsx(target))
            result["download_status"] = (
                "SUPPLEMENTARY_WORKBOOK_PRESENT"
                if result["valid_xlsx_container"]
                else "INVALID_OR_NON_XLSX_RESPONSE"
            )
        return result
    except urllib.error.HTTPError as exc:
        result["http_status"] = exc.code
        result["error"] = str(exc)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def verify_archived_sources(repository_root: Path) -> list[dict]:
    """Verify repository archives against the committed NOAA source manifest.

    This is deliberately separate from live HTTP retrieval: an unavailable
    upstream endpoint must not make an already archived source appear absent.
    """
    manifest_path = repository_root / "data/external_sources/talisman2024/source_manifest.json"
    if not manifest_path.is_file():
        return [{
            "status": "MANIFEST_MISSING",
            "manifest_path": str(manifest_path),
        }]

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    results = []
    for source in manifest.get("source_files", []):
        relative_path = source.get("repository_path")
        record = {
            "source_id": source.get("source_id"),
            "repository_path": relative_path,
            "status": "ARCHIVE_MISSING",
        }
        if not relative_path:
            record["status"] = "MANIFEST_PATH_MISSING"
            results.append(record)
            continue

        archive_path = repository_root / relative_path
        if not archive_path.is_file():
            results.append(record)
            continue

        payload = archive_path.read_bytes()
        archive_sha = hashlib.sha256(payload).hexdigest()
        record.update({
            "archive_byte_count": len(payload),
            "archive_byte_count_matches": len(payload) == source.get("repository_byte_count"),
            "archive_sha256": archive_sha,
            "archive_sha256_matches": archive_sha == source.get("repository_sha256"),
        })
        try:
            if source.get("repository_compression", "").lower().startswith("gzip"):
                raw_payload = gzip.decompress(payload)
            else:
                raw_payload = payload
        except (OSError, EOFError, zlib.error) as exc:
            record.update({
                "status": "ARCHIVE_DECOMPRESSION_FAILED",
                "error": f"{type(exc).__name__}: {exc}",
            })
            results.append(record)
            continue

        raw_sha = hashlib.sha256(raw_payload).hexdigest()
        record.update({
            "raw_byte_count": len(raw_payload),
            "raw_sha256": raw_sha,
            "raw_byte_count_matches": len(raw_payload) == source.get("raw_byte_count"),
            "raw_sha256_matches": raw_sha == source.get("raw_sha256"),
        })
        checks = (
            record["archive_sha256_matches"]
            and record["raw_byte_count_matches"]
            and record["raw_sha256_matches"]
        )
        record["status"] = "ARCHIVED_HASH_VERIFIED" if checks else "ARCHIVE_INTEGRITY_MISMATCH"
        results.append(record)
    return results

def bounded_fetch(source: dict, output_dir: Path, seconds: int = 120) -> dict:
    """Bound the whole request in Linux CI, including slow trickle responses."""
    if not hasattr(signal, "SIGALRM") or threading.current_thread() is not threading.main_thread():
        return fetch_source(source, output_dir)

    def deadline(signum, frame):
        raise TimeoutError(f"Live source exceeded {seconds}s total time")

    previous = signal.signal(signal.SIGALRM, deadline)
    try:
        signal.alarm(seconds)
        return fetch_source(source, output_dir)
    except TimeoutError as exc:
        return {**source, "http_status": None, "download_status": "FETCH_FAILED", "error": str(exc)}
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="artifacts/case21_source_access")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    records = [bounded_fetch(source, output_dir) for source in SOURCES]
    live_statuses = [item["download_status"] for item in records]
    repository_root = Path(__file__).resolve().parents[1]
    archived_sources = verify_archived_sources(repository_root)
    archive_verified = bool(archived_sources) and all(
        item.get("status") == "ARCHIVED_HASH_VERIFIED" for item in archived_sources
    )
    live_material_retrieved = any(
        status in {"RAW_DATA_PRESENT", "SUPPLEMENTARY_WORKBOOK_PRESENT"}
        for status in live_statuses
    )
    if live_material_retrieved:
        overall = "LIVE_SOURCE_MATERIAL_RETRIEVED_REQUIRES_CONTENT_REVIEW"
    elif archive_verified:
        overall = "ARCHIVED_SOURCE_VERIFIED_LIVE_ACCESS_UNAVAILABLE"
    elif any(status == "METADATA_OR_CHRONOLOGY_ONLY" for status in live_statuses):
        overall = "NO_COMPLETE_PROXY_SERIES_RETRIEVED"
    else:
        overall = "SOURCE_ACCESS_BLOCKED_AND_ARCHIVE_NOT_VERIFIED"
    report = {
        "audit_id": "UZPAC-CASE21-TALISMAN-F11-SOURCE-ACCESS",
        "status": overall,
        "live_access_status": (
            "LIVE_SOURCE_MATERIAL_RETRIEVED" if live_material_retrieved
            else "LIVE_SOURCE_ACCESS_UNAVAILABLE"
        ),
        "archive_status": (
            "ALL_ARCHIVED_SOURCES_HASH_VERIFIED" if archive_verified
            else "ARCHIVE_VERIFICATION_INCOMPLETE_OR_FAILED"
        ),
        "policy": (
            "Live HTTP retrieval and committed archive integrity are assessed separately. "
            "No proxy values, chronology values, uncertainty intervals or derived indices "
            "are created by this access audit."
        ),
        "sources": records,
        "archived_sources": archived_sources,
    }
    (output_dir / "case21_source_access_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "status": overall,
        "archive_status": report["archive_status"],
        "archived_sources": [
            {
                "source_id": item.get("source_id"),
                "status": item.get("status"),
                "archive_sha256_matches": item.get("archive_sha256_matches"),
                "raw_sha256_matches": item.get("raw_sha256_matches"),
            }
            for item in archived_sources
        ],
        "sources": [
            {
                "source_id": item["source_id"],
                "download_status": item["download_status"],
                "byte_count": item.get("byte_count"),
                "data_row_count": item.get("data_row_count"),
                "chronology_horizon_rows": item.get("chronology_horizon_rows"),
                "error": item.get("error"),
            }
            for item in records
        ],
    }, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
