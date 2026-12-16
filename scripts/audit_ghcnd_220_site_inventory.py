#!/usr/bin/env python3
"""Screen all canonical UzPaC sites against NOAA GHCN-Daily station inventory.

Archive-availability screen only: no daily observations, ERA5 comparison,
station representativeness, or site-climate validation is claimed.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "uzb_archaeological_sites.json"
INVENTORY_URL = "https://noaa-ghcn-pds.s3.amazonaws.com/ghcnd-inventory.txt"
ELEMENTS = ("TMAX", "TMIN", "PRCP")
PERIOD_START, PERIOD_END, MAX_RADIUS_KM = 1950, 2025, 250.0
EARTH_RADIUS_KM = 6371.0088

def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))

def parse_inventory(path):
    stations = {}
    with path.open("r", encoding="ascii") as stream:
        for line_number, line in enumerate(stream, 1):
            if len(line) < 45:
                continue
            try:
                sid = line[0:11].strip()
                lat, lon = float(line[12:20]), float(line[21:30])
                element = line[31:35].strip()
                first, last = int(line[36:40]), int(line[41:45])
            except (ValueError, IndexError):
                continue
            if not sid or element not in ELEMENTS:
                continue
            station = stations.setdefault(sid, {"station_id":sid, "latitude":lat,
                "longitude":lon, "elements":{}})
            if abs(station["latitude"]-lat)>1e-5 or abs(station["longitude"]-lon)>1e-5:
                raise ValueError(f"Conflicting coordinates for {sid} at inventory line {line_number}")
            station["elements"][element] = {"first_year":first, "last_year":last}
    return stations

def parse_sites(path):
    sites = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(sites, list) or len(sites) != 220:
        raise ValueError(f"Expected 220 canonical sites; found {len(sites) if isinstance(sites,list) else 'non-list'}")
    seen=set()
    for site in sites:
        sid=site.get("site_id")
        if not isinstance(sid,str) or sid in seen:
            raise ValueError(f"Missing or duplicate site_id: {sid!r}")
        seen.add(sid)
        lat,lon=float(site["lat"]),float(site["lon"])
        if not (-90<=lat<=90 and -180<=lon<=180):
            raise ValueError(f"Invalid coordinates for {sid}")
    return sites

def overlap(period):
    if not period: return None,None,0
    start=max(PERIOD_START,period["first_year"])
    end=min(PERIOD_END,period["last_year"])
    return start,end,max(0,end-start+1)

def inventory_screen(sites, stations):
    rows=[]
    for site in sites:
        candidates=[]
        for station in stations.values():
            distance=haversine_km(float(site["lat"]),float(site["lon"]),
                                  station["latitude"],station["longitude"])
            if distance<=MAX_RADIUS_KM:
                candidates.append((distance,station))
        candidates.sort(key=lambda x:(x[0],x[1]["station_id"]))
        best={}
        for element in ELEMENTS:
            choices=[]
            for distance,station in candidates:
                period=station["elements"].get(element)
                if period:
                    start,end,years=overlap(period)
                    choices.append((distance,station,start,end,years))
            best[element]=choices[0] if choices else None
        common=[]
        for distance,station in candidates:
            if all(e in station["elements"] for e in ELEMENTS):
                spans=[overlap(station["elements"][e]) for e in ELEMENTS]
                if all(s[0] is not None for s in spans):
                    start=max(s[0] for s in spans); end=min(s[1] for s in spans)
                    years=max(0,end-start+1)
                else: start=end=None; years=0
                common.append((distance,station,start,end,years))
        common.sort(key=lambda x:(x[0],x[1]["station_id"]))
        nearest=candidates[0] if candidates else None
        common_best=common[0] if common else None
        if not candidates: status="NO_GHCN_STATION_WITHIN_250KM"
        elif not any(x and x[4]>0 for x in best.values()): status="NO_RELEVANT_ELEMENT_PERIOD_OVERLAP_1950_2025"
        elif nearest[0]<=50: status="ARCHIVE_CANDIDATE_WITHIN_50KM"
        elif nearest[0]<=100: status="ARCHIVE_CANDIDATE_50_100KM"
        else: status="ARCHIVE_CANDIDATE_100_250KM"
        row={
            "site_id":site["site_id"],"site_name":site.get("name",""),
            "country_code":site.get("country_code",""),"region_id":site.get("region_id") or "",
            "classification_status":site.get("classification_status","unresolved"),
            "latitude":site["lat"],"longitude":site["lon"],
            "nearest_ghcnd_station_id":nearest[1]["station_id"] if nearest else "",
            "nearest_ghcnd_distance_km":round(nearest[0],3) if nearest else "",
            "nearest_station_has_tmax_tmin_prcp":bool(nearest and all(e in nearest[1]["elements"] for e in ELEMENTS)),
            "nearest_common_station_id":common_best[1]["station_id"] if common_best else "",
            "nearest_common_station_distance_km":round(common_best[0],3) if common_best else "",
            "common_station_overlap_start":common_best[2] if common_best else "",
            "common_station_overlap_end":common_best[3] if common_best else "",
            "common_station_overlap_years":common_best[4] if common_best else 0,
            "archive_screen_status":status,
        }
        for element in ELEMENTS:
            item=best[element]
            row[f"{element.lower()}_station_id"]=item[1]["station_id"] if item else ""
            row[f"{element.lower()}_distance_km"]=round(item[0],3) if item else ""
            row[f"{element.lower()}_inventory_start_year"]=item[2] if item and item[2] is not None else ""
            row[f"{element.lower()}_inventory_end_year"]=item[3] if item and item[3] is not None else ""
            row[f"{element.lower()}_overlap_years_1950_2025"]=item[4] if item else 0
        row["interpretation"]="Inventory candidate only; daily records, quality flags, completeness, homogeneity, ERA5 pairing and representativeness are not assessed."
        rows.append(row)
    return rows

def write_outputs(rows, inventory_path, out):
    out.mkdir(parents=True,exist_ok=True)
    csv_path=out/"ghcnd_220_site_inventory_coverage.csv"
    with csv_path.open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    counts={}
    for row in rows: counts[row["archive_screen_status"]]=counts.get(row["archive_screen_status"],0)+1
    summary={"schema_version":"1.0.0","dataset_id":"UZPAC-GHCND-220-SITE-INVENTORY-SCREEN",
        "site_count":len(rows),"period_screened":{"start_year":PERIOD_START,"end_year":PERIOD_END},
        "max_station_radius_km":MAX_RADIUS_KM,"status_counts":counts,
        "scientific_status":"ARCHIVE_AVAILABILITY_SCREEN_ONLY_NOT_SITE_VALIDATION",
        "limitations":["Inventory years are nominal station-element ranges, not daily completeness.",
        "No daily station files or quality flags are assessed.","No ERA5 comparison metrics are calculated.",
        "Nearest-station distance does not establish climatic representativeness.",
        "Site coordinates and archaeological identities are inherited from the current registry and are not re-verified."]}
    summary_path=out/"ghcnd_220_site_inventory_summary.json"
    summary_path.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    report=["# UzPaC — GHCN-Daily archive coverage screen for 220 archaeological sites","",
        f"- Sites screened: {len(rows)}",f"- Inventory period intersected: {PERIOD_START}–{PERIOD_END}",
        f"- Maximum station search radius: {MAX_RADIUS_KM:g} km",
        "- Source: NOAA GHCN-Daily station inventory (ghcnd-inventory.txt)",
        "- Status: archive-availability screen only; NOT station validation.","","## Status counts",""]
    report += [f"- {key}: {value}" for key,value in sorted(counts.items())]
    report += ["","## Interpretation and limitations","",
        "The inventory reports nominal station-element first/last years. It does not establish daily completeness, quality-control acceptance, homogeneity, or alignment with ERA5 daily windows. The CSV reports nearest inventory candidates; element-specific nearest candidates may be different stations.",
        "No station values are transferred to archaeological sites. No ERA5 comparison, bias/MAE/RMSE/correlation, site calibration, or ET0 validation is produced. Full validation requires station daily files, quality flags, observation windows, elevation/distance representativeness, and matched ERA5 series.",
        "Canonical coordinates and archaeological identities are inherited as supplied and are not independently verified.","","## Outputs",
        "- ghcnd_220_site_inventory_coverage.csv — one row per site with nearest candidates and per-element inventory periods.",
        "- ghcnd_220_site_inventory_summary.json — counts and machine-readable scope.",
        "- ghcnd_220_site_inventory_report.md — methodology and limitations."]
    report_path=out/"ghcnd_220_site_inventory_report.md"
    report_path.write_text("\n".join(report)+"\n",encoding="utf-8")
    outputs=[csv_path,summary_path,report_path]
    manifest={"schema_version":"1.0.0","dataset_id":"UZPAC-GHCND-220-SITE-INVENTORY-SCREEN",
        "generated_at_utc":datetime.now(timezone.utc).isoformat(),
        "source":{"url":INVENTORY_URL,"file":inventory_path.name,"sha256":sha256_file(inventory_path),"bytes":inventory_path.stat().st_size},
        "outputs":{p.name:{"sha256":sha256_file(p),"bytes":p.stat().st_size} for p in outputs},
        "site_count":len(rows),"status_counts":counts,
        "scientific_status":"ARCHIVE_AVAILABILITY_SCREEN_ONLY_NOT_SITE_VALIDATION"}
    (out/"ghcnd_220_site_inventory_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def download_inventory(path):
    request=Request(INVENTORY_URL,headers={"User-Agent":"UzPaC-GHCND-coverage/1.0"})
    with urlopen(request,timeout=120) as response,path.open("wb") as stream:
        while True:
            chunk=response.read(1024*1024)
            if not chunk: break
            stream.write(chunk)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry",type=Path,default=REGISTRY)
    parser.add_argument("--inventory",type=Path)
    parser.add_argument("--output-dir",type=Path,default=ROOT/"artifacts"/"ghcnd-220-site-screen")
    args=parser.parse_args()
    inventory=args.inventory or args.output_dir/"ghcnd-inventory.txt"
    if not inventory.exists():
        inventory.parent.mkdir(parents=True,exist_ok=True); download_inventory(inventory)
    sites=parse_sites(args.registry); stations=parse_inventory(inventory)
    if not stations: raise RuntimeError("NOAA GHCN inventory has no supported TMAX/TMIN/PRCP stations.")
    rows=inventory_screen(sites,stations); write_outputs(rows,inventory,args.output_dir)
    summary=json.loads((args.output_dir/"ghcnd_220_site_inventory_summary.json").read_text())
    print(json.dumps({"site_count":len(rows),"station_count":len(stations),"status_counts":summary["status_counts"]},ensure_ascii=False))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
