#!/usr/bin/env python3
"""Discover scholarly source candidates; never auto-accept sources or GIS boundaries."""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "data" / "oasis_source_radar.json"
USER_AGENT = "UzPaC-ResearchSourceRadar/1.0 (academic metadata discovery; contact: project repository)"


def request_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            retryable = exc.code == 429 or 500 <= exc.code < 600
            if not retryable or attempt == 3:
                raise
            retry_after = exc.headers.get("Retry-After")
            try:
                delay = float(retry_after) if retry_after else 2 ** attempt
            except ValueError:
                delay = 2 ** attempt
            time.sleep(min(max(delay, 1.0), 30.0))
    raise RuntimeError("Metadata request exhausted retry attempts.")

def clean_text(value: Any) -> str:
    if isinstance(value, list):
        return "; ".join(clean_text(item) for item in value if item)
    if isinstance(value, dict):
        return str(value.get("name") or value.get("display_name") or "")
    return re.sub(r"\s+", " ", str(value or "")).strip()


def canonical_source_key(record: dict[str, Any]) -> str:
    source_id = clean_text(record.get("source_id")).lower().strip()
    url = clean_text(record.get("url")).lower().strip()
    title = clean_text(record.get("title")).lower().strip()
    if source_id.startswith("doi:"):
        source_id = source_id[4:].strip()
    source_id = re.sub(r"^https?://(dx\.)?doi\.org/", "", source_id)
    if source_id:
        return source_id
    if url:
        doi_url = re.sub(r"^https?://(dx\.)?doi\.org/", "", url)
        return doi_url or url
    return "title:" + title if title else ""

def crossref_candidates(query: str, rows: int) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({
        "query.bibliographic": query,
        "rows": rows,
        "select": "DOI,title,author,published,container-title,URL,type",
    })
    payload = request_json("https://api.crossref.org/works?" + params)
    records = []
    for item in payload.get("message", {}).get("items", []):
        published = item.get("published", {}).get("date-parts", [[]])
        authors = [author.get("family") or author.get("name") for author in item.get("author", [])]
        records.append({
            "provider": "crossref",
            "source_id": "doi:" + clean_text(item.get("DOI")) if item.get("DOI") else clean_text(item.get("URL")),
            "title": clean_text(item.get("title")),
            "authors": clean_text(authors),
            "year": published[0][0] if published and published[0] else None,
            "container_title": clean_text(item.get("container-title")),
            "url": clean_text(item.get("URL")),
            "source_type": clean_text(item.get("type")),
            "matched_query": query,
            "review_status": "discovered_candidate_not_verified",
        })
    return records


def openalex_candidates(query: str, rows: int) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({
        "search": query,
        "per-page": rows,
        "select": "id,doi,title,publication_year,authorships,primary_location",
    })
    payload = request_json("https://api.openalex.org/works?" + params)
    records = []
    for item in payload.get("results", []):
        authors = [
            author.get("author", {}).get("display_name")
            for author in item.get("authorships", [])
        ]
        location = item.get("primary_location") or {}
        landing = location.get("landing_page_url") or item.get("doi") or item.get("id")
        records.append({
            "provider": "openalex",
            "source_id": clean_text(item.get("doi") or item.get("id")),
            "title": clean_text(item.get("title")),
            "authors": clean_text(authors),
            "year": item.get("publication_year"),
            "container_title": clean_text((location.get("source") or {}).get("display_name")),
            "url": clean_text(landing),
            "matched_query": query,
            "review_status": "discovered_candidate_not_verified",
        })
    return records



def datacite_candidates(query: str, rows: int) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"query": query, "page[size]": rows})
    payload = request_json("https://api.datacite.org/dois?" + params)
    records = []
    for item in payload.get("data", []):
        attributes = item.get("attributes", {})
        titles = attributes.get("titles", [])
        creators = attributes.get("creators", [])
        records.append({
            "provider": "datacite",
            "source_id": "doi:" + clean_text(attributes.get("doi")),
            "title": clean_text(titles[0].get("title")) if titles else "",
            "authors": clean_text([creator.get("name") for creator in creators]),
            "year": attributes.get("publicationYear"),
            "container_title": clean_text(attributes.get("publisher")),
            "url": clean_text(attributes.get("url") or attributes.get("doi")),
            "source_type": clean_text((attributes.get("types") or {}).get("resourceTypeGeneral")),
            "matched_query": query,
            "review_status": "discovered_candidate_not_verified",
        })
    return records


def deduplicate(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique: dict[str, dict[str, Any]] = {}
    for record in records:
        key = canonical_source_key(record)
        if not key:
            continue
        if key in unique:
            item = unique[key]
            item["matched_queries"] = sorted(
                set(item.get("matched_queries", []) + [record.get("matched_query")]) - {None}
            )
            item["providers"] = sorted(
                set(item.get("providers", [item["provider"]]) + [record["provider"]])
            )
        else:
            record["matched_queries"] = [record.pop("matched_query")]
            record["providers"] = [record["provider"]]
            unique[key] = record
    return list(unique.values())


def run_radar(
    config: dict[str, Any], providers: list[str], pause: float = 0.25
) -> dict[str, Any]:
    candidates = []
    errors = []
    provider_config = {item["id"]: item for item in config.get("providers", [])}
    for provider in providers:
        settings = provider_config.get(provider, {})
        rows = int(settings.get("max_results_per_query", 12))
        for query in config.get("search_topics", []):
            try:
                if provider == "crossref":
                    candidates.extend(crossref_candidates(query, rows))
                elif provider == "openalex":
                    candidates.extend(openalex_candidates(query, rows))
                elif provider == "datacite":
                    candidates.extend(datacite_candidates(query, rows))
                else:
                    errors.append({
                        "provider": provider,
                        "query": query,
                        "error": "unsupported provider",
                    })
                time.sleep(pause)
            except Exception as exc:  # Record API failures rather than silently dropping them.
                errors.append({
                    "provider": provider,
                    "query": query,
                    "error": f"{type(exc).__name__}: {exc}",
                })
    unique = deduplicate(candidates)
    return {
        "radar_id": config.get("radar_id"),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(unique),
        "candidates": unique,
        "query_errors": errors,
        "scientific_status": "discovery_only_no_source_or_boundary_auto_accepted",
        "review_required": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "artifacts" / "oasis-source-radar.json",
    )
    parser.add_argument(
        "--providers",
        nargs="+",
        choices=("crossref", "openalex", "datacite"),
        default=("crossref", "openalex", "datacite"),
    )
    args = parser.parse_args()
    with CONFIG.open(encoding="utf-8") as stream:
        config = json.load(stream)
    result = run_radar(config, args.providers)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Discovered {result['candidate_count']} candidates; "
        f"{len(result['query_errors'])} query errors; none auto-accepted."
    )
    return 0 if result["candidate_count"] or not result["query_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
