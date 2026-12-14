#!/usr/bin/env python3
"""Audit access and structural completeness of published Talisman F11 data files.

Downloads are kept in the audit output directory, never written into the
repository data tree. A successful HTTP response is not treated as proof that
a proxy series is present: metadata-only NOAA exports are explicitly flagged.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.error
import urllib.request
import zipfile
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
    lines = text.lstrip("\ufeff").splitlines()
    horizon_rows = [
        line for line in lines
        if re.match(r"^\s*#\s*F11-\S+\s", line)
    ]
    header_index = None
    header = None
    for i, line in enumerate(lines):
        candidate = line.strip()
        if candidate.startswith("##"):
            candidate = candidate.lstrip("#").strip()
        elif candidate.startswith("#"):
            continue
        fields = [part.strip() for part in candidate.split("\t")]
        if "depth_mm" in fields and ({"age_calBP", "age_calkaBP"} & set(fields)):
            header_index, header = i, fields
            break
    data_rows = 0
    if header_index is not None and header is not None:
        for line in lines[header_index + 1:]:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if len(stripped.split("\t")) == len(header):
                data_rows += 1
    return {
        "line_count": len(lines),
        "data_header_found": header is not None,
        "data_columns": header or [],
        "data_row_count": data_rows,
        "chronology_horizon_rows": len(horizon_rows),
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

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="artifacts/case21_source_access")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    records = [fetch_source(source, output_dir) for source in SOURCES]
    statuses = [item["download_status"] for item in records]
    if any(status in {"RAW_DATA_PRESENT", "SUPPLEMENTARY_WORKBOOK_PRESENT"} for status in statuses):
        overall = "SOURCE_MATERIAL_RETRIEVED_REQUIRES_CONTENT_REVIEW"
    elif any(status == "METADATA_OR_CHRONOLOGY_ONLY" for status in statuses):
        overall = "NO_COMPLETE_PROXY_SERIES_RETRIEVED"
    else:
        overall = "SOURCE_ACCESS_BLOCKED"
    report = {
        "audit_id": "UZPAC-CASE21-TALISMAN-F11-SOURCE-ACCESS",
        "status": overall,
        "policy": "No proxy values, chronology values, uncertainty intervals or derived indices are created by this access audit.",
        "sources": records,
    }
    (output_dir / "case21_source_access_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "status": overall,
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
