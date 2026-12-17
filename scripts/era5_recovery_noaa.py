"""Compare recovered ERA5 days to inherited GHCN-Daily station assignments."""
import argparse
import csv
import gzip
import json
from pathlib import Path
from scripts.era5_recovery_pilot import IDS, START, END, EXPECTED, sha
from scripts.validate_ghcnd_era5_220_sites import parse_station_csv, calculate_metrics, download_bytes, NOAA_BASE
FIELDS = dict(TMAX="temperature_2m_max", TMIN="temperature_2m_min", PRCP="precipitation_sum")
def run(root, assignments):
    with assignments.open(encoding="utf-8",newline="") as f:
        rows=[r for r in csv.DictReader(f) if r["site_id"] in IDS]
    if len(rows)!=15 or {(r["site_id"],r["element"]) for r in rows}!={(s,e) for s in IDS for e in FIELDS}: raise ValueError("invalid pilot assignment snapshot")
    observations={}; sources={}; metrics=[]
    for sid in sorted({r["station_id"] for r in rows if r["station_id"]}):
        p=root/"noaa"/(sid+".csv");p.parent.mkdir(parents=True,exist_ok=True)
        url=NOAA_BASE+"/csv/by_station/"+sid+".csv"
        try:
            raw=download_bytes(url,p)
            accepted,audit=parse_station_csv(raw,sid,START,END)
            observations[sid]={(r["date"],r["element"]):r["value"] for r in accepted}
            sources[sid]=dict(url=url,sha256=sha(raw),audit=audit)
        except Exception as e:
            sources[sid]=dict(url=url,error=str(e))
    for r in rows:
        path=root/(r["site_id"]+".csv.gz")
        obs=observations.get(r["station_id"],{})
        pairs=[]
        if path.exists():
            with gzip.open(path,"rt",encoding="utf-8",newline="") as f:
                for day in csv.DictReader(f):
                    value=day[FIELDS[r["element"]]]
                    key=(day["date"],r["element"])
                    if value!="" and key in obs: pairs.append((float(value),obs[key]))
        m=calculate_metrics(pairs)
        metrics.append(dict(site_id=r["site_id"],element=r["element"],station_id=r["station_id"],
                            station_distance_km=r["station_distance_km"],coverage_pct=100*m["n"]/EXPECTED,
                            status="PAIRED_NOMINAL_DATES" if m["n"] else "NO_PAIRS",**m))
    root.mkdir(parents=True,exist_ok=True)
    (root/"noaa_validation.json").write_text(json.dumps(dict(assignment_sha256=sha(assignments.read_bytes()),
        limits="UTC ERA5 vs nominal NOAA date; observation windows, height, station representativeness and reanalysis assimilation limit interpretation. ET0 not validated.",stations=sources,metrics=metrics),indent=2))
    print(json.dumps(metrics,indent=2))
    return 0 if all(m["n"]>0 for m in metrics) else 1
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,required=True);p.add_argument("--assignments",type=Path,default=Path("reports/research/daily.csv"));a=p.parse_args()
    raise SystemExit(run(a.output,a.assignments))
