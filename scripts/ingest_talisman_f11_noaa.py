#!/usr/bin/env python3
"""Download and preserve the original NOAA Talisman F11 files without resampling.

The three NOAA files are intentionally stored independently: their time coverage
and proxy meaning differ. No chronology interpolation or climate conversion occurs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SOURCES = {
    "tan2024-f11_iso.txt": {
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_iso.txt",
        "collection": "F11_iso",
        "first_year": 7774,
        "last_year": 656,
        "requires_chronology_table": True,
    },
    "tan2024-f11_trace.txt": {
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_trace.txt",
        "collection": "F11_trace",
        "first_year": 7763,
        "last_year": 717,
        "requires_chronology_table": True,
    },
    "tan2024-f11_drought.txt": {
        "url": "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_drought.txt",
        "collection": "F11_drought",
        "first_year": 7760,
        "last_year": 716,
        "requires_chronology_table": False,
    },
}

class SourceValidationError(ValueError):
    """Raised when a downloaded NOAA file does not match its registered source."""


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def inspect_noaa_text(text: str) -> dict[str, Any]:
    """Extract only explicit NOAA header metadata; never infer missing fields."""
    def value(pattern: str) -> str | None:
        match = re.search(pattern, text, flags=re.MULTILINE)
        return match.group(1).strip() if match else None

    chronology_header = re.search(r"^#\s* samp_id\s+.*$", text, flags=re.MULTILINE)
    chronology_rows = []
    if chronology_header:
        tail = text[chronology_header.end():]
        for line in tail.splitlines():
            if re.match(r"^#\s*F11-", line):
                chronology_rows.append(line.lstrip("# ").strip())
            elif chronology_rows and line.startswith("#"):
                break

    variable_lines = [
        line.lstrip("# ").strip()
        for line in text.splitlines()
        if line.startswith("##")
    ]
    return {
        "collection_name": value(r"^#\s*Collection_Name:\s*(.+)$"),
        "first_year": value(r"^#\s*First_Year:\s*(.+)$"),
        "last_year": value(r"^#\s*Last_Year:\s*(.+)$"),
        "time_unit": value(r"^#\s*Time_Unit:\s*(.+)$"),
        "dataset_doi": value(r"^#\s*Dataset_DOI:\s*(.+)$"),
        "chronology_header_present": chronology_header is not None,
        "chronology_row_count": len(chronology_rows),
        "chronology_rows": chronology_rows,
        "variable_definition_lines": variable_lines,
    }


def validate_source(filename: str, text: str) -> dict[str, Any]:
    expected = SOURCES[filename]
    metadata = inspect_noaa_text(text)
    if metadata["collection_name"] != expected["collection"]:
        raise SourceValidationError(
            f"{filename}: expected collection {expected['collection']!r}, "
            f"got {metadata['collection_name']!r}"
        )
    if metadata["first_year"] != str(expected["first_year"]):
        raise SourceValidationError(f"{filename}: unexpected First_Year")
    if metadata["last_year"] != str(expected["last_year"]):
        raise SourceValidationError(f"{filename}: unexpected Last_Year")
    if metadata["time_unit"] != "calendar year before present":
        raise SourceValidationError(f"{filename}: unexpected or missing Time_Unit")
    if metadata["dataset_doi"] != "10.25921/wasd-k028":
        raise SourceValidationError(f"{filename}: unexpected Dataset_DOI")
    if expected["requires_chronology_table"]:
        if not metadata["chronology_header_present"]:
            raise SourceValidationError(f"{filename}: NOAA chronology table missing")
        if metadata["chronology_row_count"] != 33:
            raise SourceValidationError(
                f"{filename}: expected 33 F11 U-Th dated horizons, "
                f"found {metadata['chronology_row_count']}"
            )
    return metadata


def fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "UzPaC-source-ingestion/1.0"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"NOAA returned HTTP {response.status} for {url}")
        return response.read()


def ingest(output_dir: Path, downloader=fetch) -> dict[str, Any]:
    """Fetch all sources, validate all first, then write originals and manifest."""
    fetched: dict[str, bytes] = {}
    inspected: dict[str, dict[str, Any]] = {}
    for filename, source in SOURCES.items():
        content = downloader(source["url"])
        text = content.decode("utf-8-sig")
        inspected[filename] = validate_source(filename, text)
        fetched[filename] = content

    output_dir.mkdir(parents=True, exist_ok=True)
    file_records = []
    for filename, content in fetched.items():
        destination = output_dir / filename
        if destination.exists() and destination.read_bytes() != content:
            raise FileExistsError(
                f"Refusing to overwrite different existing source file: {destination}"
            )
        if not destination.exists():
            destination.write_bytes(content)
        file_records.append({
            "filename": filename,
            "source_url": SOURCES[filename]["url"],
            "sha256": sha256_bytes(content),
            "bytes": len(content),
            "metadata": {
                key: value for key, value in inspected[filename].items()
                if key != "chronology_rows"
            },
        })

    manifest = {
        "manifest_id": "UZPAC-TALISMAN-F11-NOAA-RAW-001",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_doi": "10.25921/wasd-k028",
        "publication_doi": "10.1073/pnas.2321645121",
        "license": "CC0 1.0 (NOAA catalog metadata)",
        "preservation": "Original NOAA text bytes retained; no row edits, resampling, interpolation, or climate conversion.",
        "chronology_limit": (
            "The NOAA files expose 33 dated-horizon ages and marginal 2σ values. "
            "They do not provide the coherent COPRA age-model posterior/covariance."
        ),
        "files": file_records,
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/raw/talisman_f11"),
        help="Directory for untouched NOAA source files and their manifest.",
    )
    args = parser.parse_args()
    try:
        manifest = ingest(args.output_dir)
    except (OSError, UnicodeError, urllib.error.URLError, SourceValidationError) as exc:
        print(f"F11 import failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"Imported {len(manifest['files'])} NOAA source files to {args.output_dir}; "
        "original files preserved without transformation."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
