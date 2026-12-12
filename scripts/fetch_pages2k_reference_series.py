#!/usr/bin/env python3
"""Fetch the fixed NOAA PAGES2k v2.0.0 Kyrgyz tree-ring reference files."""
from __future__ import annotations

import argparse
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from .run_phase3_tree_ring_calibration import http_get, sha256_bytes
except ImportError:  # Direct execution from the scripts/ directory.
    from run_phase3_tree_ring_calibration import http_get, sha256_bytes

BASE_URL = (
    "https://www.ncei.noaa.gov/pub/data/paleo/pages2k/"
    "pages2k-temperature-v2-2017/data-version-2.0.0/"
)
RECORDS = {
    "KYRG002": "Asi-KYRG002.Esper.2007",
    "KYRG003": "Asi-KYRG003.Esper.2007",
    "KYRG004": "Asi-KYRG004.Esper.2007",
    "KYRG005": "Asi-KYRG005.Esper.2007",
    "KYRG007": "Asi-KYRG007.Esper.2007",
    "KYRG008": "Asi-KYRG008.Shiyatov.2013",
    "KYRG009": "Asi-KYRG009.Shiyatov.2013",
    "KYRG010": "Asi-KYRG010.Shiyatov.2013",
    "KYRG011": "Asi-KYRG011.Shiyatov.2013",
    "KYRG012": "Asi-KYRG012.Solomina.2013",
    "KYRG013": "Asi-KYRG013.Solomina.2013",
    "KYRG014": "Asi-KYRG014.Solomina.2013",
    "KYRG015": "Asi-KYRG015.Solomina.2013",
}


def fetch_records(output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    records: dict[str, Any] = {}
    for site_id, stem in RECORDS.items():
        record_dir = output_dir / site_id
        record_dir.mkdir(parents=True, exist_ok=True)
        records[site_id] = {}
        for suffix in ("txt", "lpd"):
            filename = f"{stem}.{suffix}"
            url = BASE_URL + filename
            raw = http_get(url)
            destination = record_dir / filename
            destination.write_bytes(raw)
            record_info: dict[str, Any] = {
                "filename": filename,
                "url": url,
                "bytes": len(raw),
                "sha256": sha256_bytes(raw),
            }
            if suffix == "lpd":
                record_info["container_format"] = (
                    "zip" if zipfile.is_zipfile(destination) else "text_or_json"
                )
            records[site_id][suffix] = record_info
            print(f"Fetched PAGES2k {site_id} {suffix}: {len(raw)} bytes", flush=True)
            if site_id == "KYRG012" and suffix == "txt":
                preview = raw.decode("utf-8", errors="replace").splitlines()[:24]
                print("PAGES2K_KYRG012_TXT_PREVIEW_BEGIN", flush=True)
                print("\n".join(preview), flush=True)
                print("PAGES2K_KYRG012_TXT_PREVIEW_END", flush=True)

    manifest = {
        "dataset": "PAGES2k temperature database v2.0.0",
        "base_url": BASE_URL,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "records": records,
        "note": (
            "Reference files only. No series has been parsed, transformed, or used "
            "for calibration by this fetch step."
        ),
    }
    (output_dir / "pages2k_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"PAGES2k reference fetch complete: {len(records)} records, "
        f"{2 * len(records)} source files.",
        flush=True,
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    fetch_records(Path(args.output_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
