"""Site-coordinate provenance enrichment for downloadable site-aware CSV files.

The helper never guesses coordinates. It joins rows only by a stable registry ID
or a unique exact site name and labels the registry's coordinate source status.
"""
from __future__ import annotations

import csv
import io
from typing import Any

from uzpac.site_registry import load_site_registry


PROVENANCE_COLUMNS = (
    "canonical_site_id",
    "site_latitude",
    "site_longitude",
    "coordinate_crs",
    "coordinate_units",
    "coordinate_source",
    "coordinate_status",
    "coordinate_precision_m",
)


def _normalized_header(value: str) -> str:
    return str(value or "").strip().casefold().replace(" ", "_")


def _resolve_site(row: dict[str, Any], id_columns: list[str],
                  name_column: str | None, by_legacy_id: dict[int, dict[str, Any]],
                  by_canonical_id: dict[str, dict[str, Any]],
                  by_name: dict[str, list[dict[str, Any]]]) -> dict[str, Any] | None:
    for id_column in id_columns:
        raw_id = str(row.get(id_column, "")).strip()
        if not raw_id:
            continue
        if raw_id in by_canonical_id:
            return by_canonical_id[raw_id]
        try:
            numeric_id = int(raw_id)
        except (TypeError, ValueError):
            numeric_id = None
        if numeric_id is not None and numeric_id in by_legacy_id:
            return by_legacy_id[numeric_id]
    raw_name = str(row.get(name_column, "")).strip() if name_column else ""
    matches = by_name.get(raw_name.casefold(), []) if raw_name else []
    return matches[0] if len(matches) == 1 else None


def enrich_site_csv_with_coordinates(csv_text: str) -> str:
    """Append canonical site coordinates/provenance to site-aware CSV rows.

    Non-site CSV files are returned byte-for-byte as text. Existing source
    columns are preserved; standardized site_* columns are added separately.
    """
    if not isinstance(csv_text, str) or not csv_text.strip():
        return csv_text
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return csv_text

    headers = list(reader.fieldnames)
    normalized = {_normalized_header(name): name for name in headers}
    id_columns = [normalized[key] for key in
                  ("canonical_site_id", "site_id", "legacy_master_site_id", "id")
                  if key in normalized]
    name_column = next((normalized[key] for key in
                        ("site_name", "name", "site", "site_label")
                        if key in normalized), None)
    if not id_columns and not name_column:
        return csv_text

    sites, _ = load_site_registry()
    by_legacy_id = {int(site["legacy_master_site_id"]): site for site in sites}
    by_canonical_id = {str(site["site_id"]): site for site in sites}
    by_name: dict[str, list[dict[str, Any]]] = {}
    for site in sites:
        by_name.setdefault(str(site.get("name", "")).strip().casefold(), []).append(site)

    output = io.StringIO(newline="")
    output_headers = headers + [column for column in PROVENANCE_COLUMNS if column not in headers]
    writer = csv.DictWriter(output, fieldnames=output_headers, extrasaction="ignore")
    writer.writeheader()
    for row in reader:
        site = _resolve_site(
            row, id_columns, name_column, by_legacy_id, by_canonical_id, by_name
        )
        enriched = dict(row)
        if site:
            values = {
                "canonical_site_id": site.get("site_id", ""),
                "site_latitude": site.get("lat", ""),
                "site_longitude": site.get("lon", ""),
                "coordinate_crs": "EPSG:4326",
                "coordinate_units": "decimal_degrees",
                "coordinate_source": site.get("source") or "canonical_site_registry",
                "coordinate_status": "registry_recorded_source_not_independently_verified",
                "coordinate_precision_m": "",
            }
        else:
            values = {
                "canonical_site_id": "",
                "site_latitude": "",
                "site_longitude": "",
                "coordinate_crs": "EPSG:4326",
                "coordinate_units": "decimal_degrees",
                "coordinate_source": "",
                "coordinate_status": "missing_or_unmatched_site_identity",
                "coordinate_precision_m": "",
            }
        for key, value in values.items():
            if not str(enriched.get(key, "") or "").strip():
                enriched[key] = value
        writer.writerow(enriched)
    return output.getvalue()
