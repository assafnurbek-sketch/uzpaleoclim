"""Exploratory daily spatial estimates, never a replacement for NOAA observations."""
import csv
import gzip
import json
from array import array
from datetime import date, timedelta
from math import nan, isfinite
from pathlib import Path
from scripts.station_selection import START, END, DAYS, ELEMENTS, sha256_file, parse_station_csv
from scripts.validate_ghcnd_era5_220_sites import calculate_metrics

DATES = [(START + timedelta(days=i)).isoformat() for i in range(DAYS)]
INDEX = {d:i for i,d in enumerate(DATES)}
BLOCKS = [(y, min(y+9, END.year)) for y in range(1950, 2026, 10)]


def weights(distances):
    raw = [1 / max(1.0, d)**2 for d in distances]
    return [v/sum(raw) for v in raw]


def check_block(target, a, b, w, start, stop, rain):
    # Fixed geometry, no target values or ERA5 used to construct predictions.
    pairs, baseline = [], []
    for i in range(start, stop):
        x, y, z = target[i], a[i], b[i]
        if isfinite(x) and isfinite(y) and isfinite(z):
            if rain and (y>0)!=(z>0):
                continue
            pairs.append((w[0]*y+w[1]*z, x))
            baseline.append((y, x))
    model = calculate_metrics(pairs)
    nearest = calculate_metrics(baseline)
    wet = sum(x > 0 for _, x in pairs) if rain else None
    passed = (len(pairs) >= 365 and (not rain or wet >= 30)
              and model["rmse"] < nearest["rmse"] and model["mae"] <= nearest["mae"])
    return dict(model=model, nearest=nearest, wet_days=wet, passed=passed)


def estimate(element, ids, distances, data):
    if len(set(ids)) != len(ids) or not ids:
        raise ValueError("Invalid source list")
    observed = data[ids[0], element]
    result = dict(ids=ids, km=distances, blocks=[], status="INSUFFICIENT_STATIONS")
    blend, gaps = array("d", [nan])*DAYS, array("d", [nan])*DAYS
    if len(ids) != 3:
        return observed, blend, gaps, result
    a, b = [data[s,element] for s in ids[1:]]
    all_w, w = weights(distances), weights(distances[1:])
    result.update(status="EXPLORATORY", three_weights=all_w, gap_weights=w)
    rain = element == "PRCP"
    for lo, hi in BLOCKS:
        start, stop = INDEX[f"{lo}-01-01"], INDEX[f"{hi}-12-31"]+1
        check = check_block(observed, a, b, w, start, stop, rain)
        result["blocks"].append(dict(start=lo,end=hi,**check))
        for i in range(start, stop):
            x, y, z = observed[i], a[i], b[i]
            if not (isfinite(y) and isfinite(z)):
                continue
            if isfinite(x):
                blend[i] = all_w[0]*x + all_w[1]*y + all_w[2]*z
            elif check["passed"] and (not rain or (y>0)==(z>0)):
                gaps[i] = w[0]*y + w[1]*z
    return observed, blend, gaps, result


def enforce_order(low, high):
    rejected = 0
    for i in range(DAYS):
        if low[1][i] > high[1][i]:
            low[1][i] = high[1][i] = nan
            rejected += 1
        a = low[0][i] if isfinite(low[0][i]) else low[2][i]
        b = high[0][i] if isfinite(high[0][i]) else high[2][i]
        if a > b:
            low[2][i] = high[2][i] = nan
            rejected += 1
    return rejected


def main(root=Path("station-audit")):
    manifest = json.loads((root/"manifest.json").read_text())
    if manifest["summary"]["failures"] or manifest["summary"]["proposed"] != 660:
        raise ValueError("Incomplete station audit")
    with (root/"recommendations.csv").open() as stream:
        recs = list(csv.DictReader(stream))
    with (root/"candidates.csv").open() as stream:
        km = {(r["site_id"],r["element"],r["station"]):float(r["km"]) for r in csv.DictReader(stream)}
    groups = {}
    for r in recs:
        ids = [r[k] for k in ("primary","reserve_1","reserve_2") if r[k]]
        if r["status"] != "PROPOSED" or not r["primary"]:
            raise ValueError("Missing assignment")
        groups.setdefault(r["site_id"], {})[r["element"]] = ids
    if len(recs)!=660 or len(groups)!=220 or any(set(g)!=set(ELEMENTS) for g in groups.values()):
        raise ValueError("Incomplete or duplicate site/element")
    data = {}
    for sid in sorted({s for group in groups.values() for ids in group.values() for s in ids}):
        p = root/"raw"/(sid+".csv")
        if sha256_file(p) != manifest["sources"][p.name]["sha256"]:
            raise ValueError("Station hash mismatch: "+sid)
        rows, _ = parse_station_csv(p.read_bytes(), sid, START, END)
        for e in ELEMENTS:
            data[sid,e] = array("d",[nan])*DAYS
        for row in rows:
            data[sid,row["element"]][INDEX[row["date"]]] = row["value"]
    out = root/"ensemble"
    out.mkdir(exist_ok=True)
    audit = {}
    counts = dict(triples=0, three_station_values=0, gap_estimates=0, passed_blocks=0)
    for site, group in sorted(groups.items()):
        results = {}
        for e, ids in group.items():
            ordered = ids[:1]+sorted(ids[1:],key=lambda s:(km[site,e,s],s))
            results[e] = estimate(e, ordered, [km[site,e,s] for s in ordered], data)
        conflicts = enforce_order(results["TMIN"],results["TMAX"])
        filename = out/(site+".csv.gz")
        with gzip.open(filename,"wt",newline="",compresslevel=2) as stream:
            writer = csv.writer(stream)
            writer.writerow(["date"]+[e+"_"+k for e in ELEMENTS for k in ("observed","blend3","gap2")])
            columns = [c for e in ELEMENTS for c in results[e][:3]]
            for d, values in zip(DATES, zip(*columns)):
                writer.writerow([d]+[round(x,4) if isfinite(x) else "" for x in values])
        audit[site] = dict(conflicts=conflicts, sha256=sha256_file(filename))
        for e,(obs,blend,gaps,report) in results.items():
            report.update(observed=sum(map(isfinite,obs)), blend3=sum(map(isfinite,blend)),
                          gap2=sum(map(isfinite,gaps)))
            audit[site][e] = report
            counts["triples"] += int(len(report["ids"])==3)
            counts["three_station_values"] += report["blend3"]
            counts["gap_estimates"] += report["gap2"]
            counts["passed_blocks"] += sum(b["passed"] for b in report["blocks"])
        if site.endswith("_030"):
            print(site, {e:(r[3]["observed"],r[3]["blend3"],r[3]["gap2"]) for e,r in results.items()})
    files = {f:sha256_file(root/f) for f in ("manifest.json","candidates.csv","recommendations.csv")}
    (out/"validation.json").write_text(json.dumps(dict(status="EXPLORATORY_ONLY",inputs=files,
        summary=counts,sites=audit),allow_nan=False))
    print("ensemble summary", counts)


if __name__ == "__main__":
    main()
