"""Research-only station recommendations. Never writes production assignments."""
import csv
import json
from datetime import date, datetime, timezone
from pathlib import Path
from scripts.audit_ghcnd_220_site_inventory import (
    ELEMENTS, INVENTORY_URL, MAX_RADIUS_KM, REGISTRY, haversine_km, overlap,
    parse_inventory, parse_sites, sha256_file,
)
from scripts.validate_ghcnd_era5_220_sites import (
    NOAA_BASE, STATION_METADATA_URL, download_bytes, parse_station_csv,
    parse_station_metadata,
)

START, END = date(1950, 1, 1), date(2025, 12, 31)
DAYS = (END - START).days + 1
BASELINE = Path("reports/research/daily.csv")


def profile(dates):
    days = sorted({date.fromisoformat(d) for d in dates})
    if not days:
        return dict(days=0, coverage=0, gap=DAYS, first=None, last=None, months=0)
    if days[0] < START or days[-1] > END:
        raise ValueError("outside study period")
    gaps = [(days[0]-START).days, (END-days[-1]).days]
    gaps.extend((b-a).days-1 for a, b in zip(days, days[1:]))
    return dict(days=len(days), coverage=len(days)/DAYS, gap=max(gaps),
                first=str(days[0]), last=str(days[-1]),
                months=len({(d.year, d.month) for d in days}))


def shortlist(site, stations, element):
    candidates = []
    for sid, station in stations.items():
        if not overlap(station["elements"].get(element))[2]:
            continue
        distance = haversine_km(float(site["lat"]), float(site["lon"]),
                                station["latitude"], station["longitude"])
        if distance <= MAX_RADIUS_KM:
            candidates.append((distance, sid))
    return sorted(candidates)[:3]


def score(stats, distance, scale):
    return stats["coverage"] * (1-stats["gap"]/DAYS) / (1+distance/scale)


def rank(options, profiles, element, scale=25):
    if any((sid, element) not in profiles for _, sid in options):
        return None  # missing file cannot be treated as a measured zero
    valid = [(d, sid) for d, sid in options if profiles[sid, element]["days"]]
    return sorted(valid, key=lambda x: (
        -score(profiles[x[1], element], x[0], scale), x[0], x[1]))


def main():
    root = Path("station-audit")
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    sources, failures, profiles = {}, {}, {}

    def fetch(url, name):
        path = raw / name
        payload = download_bytes(url, path)
        sources[name] = dict(url=url, sha256=sha256_file(path),
                             read_utc=datetime.now(timezone.utc).isoformat())
        return payload

    sites = parse_sites(REGISTRY)
    with BASELINE.open(encoding="utf-8", newline="") as stream:
        old = list(csv.DictReader(stream))
    baseline = {(r["site_id"], r["element"]): r["station_id"] for r in old}
    keys = {(s["site_id"], e) for s in sites for e in ELEMENTS}
    if set(baseline) != keys or len(old) != len(keys):
        raise ValueError("baseline keys missing or duplicated")
    fetch(INVENTORY_URL, "inventory.txt")
    stations = parse_inventory(raw / "inventory.txt")
    # Latitude prefilter wider than the full 250 km radius.
    south = min(float(s["lat"]) for s in sites)-3
    north = max(float(s["lat"]) for s in sites)+3
    pool = {k:v for k,v in stations.items() if south <= v["latitude"] <= north}
    choices = {(s["site_id"], e): shortlist(s, pool, e) for s in sites for e in ELEMENTS}
    ids = {sid for options in choices.values() for _, sid in options}
    ids.update(filter(None, baseline.values()))
    names = parse_station_metadata(fetch(STATION_METADATA_URL, "stations.txt"), ids)
    print("Station files requested:", len(ids), flush=True)
    for sid in sorted(ids):
        try:
            filename = sid + ".csv"
            payload = fetch(f"{NOAA_BASE}/csv/by_station/{filename}", filename)
            rows, audit = parse_station_csv(payload, sid, START, END)
            if not rows or audit["counters"].get("unexpected_station_id_rows"):
                raise ValueError("no accepted observations or station mismatch")
            sources[filename]["qc"] = audit
            for element in ELEMENTS:
                profiles[sid, element] = profile(r["date"] for r in rows if r["element"] == element)
        except Exception as exc:
            failures[sid] = str(exc)
            print("Unavailable", sid, exc, flush=True)

    results, details = [], []
    for site in sites:
        for element in ELEMENTS:
            key = site["site_id"], element
            options = choices[key]
            previous = baseline[key]
            ordered = rank(options, profiles, element)
            prior = profiles.get((previous, element), {})
            status = ("SOURCE_INCOMPLETE" if ordered is None or (previous and not prior)
                      else "NO_VALID_CANDIDATE" if not ordered else "PROPOSED")
            primary = ordered[0][1] if status == "PROPOSED" else ""
            alternatives = [sid for _, sid in ordered[1:]] if primary else []
            winners = [(rank(options, profiles, element, scale)[0][1]) for scale in (10, 50)] if primary else []
            stats = profiles.get((primary, element), {})
            row = dict(site_id=key[0], name=site["name"], element=element,
                       coordinate_status=site.get("classification_status", "unresolved"),
                       status=status, previous=previous, previous_days=prior.get("days"),
                       primary=primary, reserve_1=next(iter(alternatives), ""),
                       reserve_2=alternatives[1] if len(alternatives)>1 else "",
                       km=round(ordered[0][0], 3) if primary else None,
                       qc_days=stats.get("days"), longest_gap=stats.get("gap"),
                       sensitive=any(w != primary for w in winners) if primary else None)
            results.append(row)
            if key[0].endswith("_030"):
                print(row)
            for position, (distance, sid) in enumerate(options, 1):
                p = profiles.get((sid, element))
                details.append(dict(site_id=key[0], element=element, proximity=position,
                                    station=sid, station_name=names.get(sid, {}).get("name"),
                                    km=round(distance, 3), score=score(p, distance, 25) if p else None,
                                    **(p if p is not None else dict.fromkeys(profile([])))))
    for name, rows in [("recommendations", results), ("candidates", details)]:
        with (root / (name+".csv")).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ["site_id"])
            writer.writeheader()
            writer.writerows(rows)
    summary = dict(total=len(results), proposed=sum(r["status"]=="PROPOSED" for r in results),
                   changes=sum(bool(r["primary"]) and r["primary"]!=r["previous"] for r in results),
                   sensitive=sum(bool(r["sensitive"]) for r in results), failures=failures)
    print(summary)
    (root/"manifest.json").write_text(json.dumps(dict(summary=summary, sources=sources,
        registry_sha256=sha256_file(REGISTRY), baseline_sha256=sha256_file(BASELINE),
        period=[str(START), str(END)], scales_km=[10, 25, 50], research_only=True), indent=2))
    return int(bool(failures) or summary["proposed"] != 660)


if __name__ == "__main__":
    raise SystemExit(main())
