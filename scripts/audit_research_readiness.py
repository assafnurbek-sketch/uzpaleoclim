"""Recompute post-merge research readiness from staged snapshots, not new observations."""
import argparse
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ELEMENTS = {"TMAX", "TMIN", "PRCP"}
DAYS = 27759

def read_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))

def coverage(rows, site_ids):
    grouped = defaultdict(dict)
    for row in rows:
        site, element = row["site_id"], row["element"]
        if site not in site_ids or element not in ELEMENTS or element in grouped[site]:
            raise ValueError("Unexpected or duplicate site/element")
        grid, paired, station = (int(row[k]) for k in ("grid_days", "n", "station_days"))
        if not 0 <= paired <= min(grid, station) or not 0 <= grid <= DAYS or not 0 <= station <= DAYS:
            raise ValueError("Invalid day counts")
        grouped[site][element] = (grid, paired)
    if set(grouped) != site_ids or any(set(g) != ELEMENTS for g in grouped.values()):
        raise ValueError("Incomplete site/element inventory")
    counts = Counter()
    sites = {}
    for site, values in sorted(grouped.items()):
        grids = [v[0] for v in values.values()]
        pairs = [v[1] for v in values.values()]
        state = "complete" if min(grids) == DAYS else "partial" if max(grids) else "missing"
        counts[state] += 1
        counts["paired_any"] += int(any(pairs))
        counts["paired_all"] += int(all(pairs))
        sites[site] = {"grid_status": state, "paired_elements": sorted(k for k, v in values.items() if v[1] > 0),
                       "grid_days": {k: v[0] for k, v in sorted(values.items())},
                       "paired_days": {k: v[1] for k, v in sorted(values.items())}}
    return {"site_count": len(site_ids), "grid_expected_days": DAYS,
            "counts": {k: counts[k] for k in ("complete", "partial", "missing", "paired_any", "paired_all")},
            "sites": sites}

def benchmark(rows):
    if not rows:
        raise ValueError("No held-out predictions")
    years = [float(r["start"]) for r in rows]
    if not all(math.isfinite(y) for y in years) or any(b <= a for a, b in zip(years, years[1:])):
        raise ValueError("Non-increasing evaluation periods")
    observed = [float(r["observed_index"]) for r in rows]
    metrics = {}
    for key in ("estimate", "mean", "persistence"):
        errors = [float(r[key]) - y for r, y in zip(rows, observed)]
        if not all(math.isfinite(e) for e in errors):
            raise ValueError("Nonfinite prediction or observation")
        mse = math.fsum(e*e for e in errors)/len(errors)
        metrics[key] = {"rmse": math.sqrt(mse), "mae": math.fsum(abs(e) for e in errors)/len(errors),
                        "bias": math.fsum(errors)/len(errors), "mse": mse}
    skill = {key: 1-metrics["estimate"]["mse"]/metrics[key]["mse"] if metrics[key]["mse"] else None
             for key in ("mean", "persistence")}
    return {"n": len(rows), "metrics_in_source_index_units": metrics,
            "mse_skill_vs_baseline": skill,
            "status": "EXPLORATORY_NOT_VALIDATED",
            "limitations": ["Recomputes saved predictions; does not retrain the model.",
                            "F2 and F11 share a cave; contemporaneous predictors are not a forward forecast.",
                            "Persistence is the last available training bin, not necessarily the immediately preceding century.",
                            "Chronological uncertainty and independent archive validation remain unresolved."]}

def audit(root):
    paths = {k: root / p for k, p in {
        "sites": "reports/research/sites.csv",
        "daily": "reports/research/daily.csv",
        "blocked": "reports/research/blocked.csv",
        "loess": "data/external_sources/loess2025/manifest.json"}.items()}
    sites = read_rows(paths["sites"])
    ids = {r["site_id"] for r in sites}
    if len(sites) != 220 or len(ids) != 220:
        raise ValueError("Expected 220 unique registry snapshots")
    loess = json.loads(paths["loess"].read_text(encoding="utf-8"))
    return {"input_sha256": {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in paths.items()},
            "instrumental_coverage": coverage(read_rows(paths["daily"]), ids),
            "blocked_proxy_benchmark": benchmark(read_rows(paths["blocked"])),
            "loess": {**{k: loess[k] for k in ("chronology_rows", "gis_points", "candidate_values", "distance_pairs",
                                              "nearest_within_50km", "nearest_within_100km", "karasu_bracketed", "karasu_outside")},
                      "status": "STAGED_NOT_CLIMATE_CALIBRATED",
                      "limitations": ["Manifest-derived counts, not a rescan of the raw source files.",
                                      "Publisher reports 64 profiles; 63 chronology rows and GIS points in supplied archive.",
                                      "Redistribution license and full chronology remain unverified."]}}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(audit(args.root), ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
