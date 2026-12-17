"""Public Copernicus tiles: plan, verified cache, and VRT of available tiles only."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import time
from datetime import datetime, timezone

# Broad rectangular study envelopes, NOT national boundaries; overlap deduplicated.
REGIONS = {
    "Uzbekistan": (55, 37, 74, 46),
    "Kazakhstan": (46, 40, 88, 56),
    "Kyrgyzstan": (69, 39, 81, 44),
    "Tajikistan": (67, 36, 76, 42),
    "Turkmenistan": (52, 35, 67, 43),
    "Northern Afghanistan": (60, 34, 75, 38),
    "Western China adjoining mountains": (73, 35, 91, 50),
}
LOCAL = [(54, 36, 75, 47)]  # Uzbekistan bounding rectangle + neighboring margin
ROOT = Path(__file__).resolve().parents[1]
CACHE_LIMIT = 12 * 1024**3

def tiles(bounds):
    w,s,e,n=bounds
    if not (-180<=w<e<=180 and -90<=s<n<=90):
        raise ValueError("Invalid WGS84 bounds")
    return {(y,x) for y in range(math.floor(s),math.ceil(n)) for x in range(math.floor(w),math.ceil(e))}

def identifier(res,y,x):
    if res not in (30,90) or not (-90<=y<90 and -180<=x<180):
        raise ValueError("Invalid tile")
    return f"Copernicus_DSM_COG_{10 if res==30 else 30}_{'N' if y>=0 else 'S'}{abs(y):02d}_00_{'E' if x>=0 else 'W'}{abs(x):03d}_00_DEM"

def tile_url(res,y,x):
    name=identifier(res,y,x)
    return f"https://copernicus-dem-{res}m.s3.amazonaws.com/{name}/{name}.tif"

def plan(sites):
    out=[]
    local=set().union(*(tiles(b) for b in LOCAL))
    for site in sites:
        lat,lon=site["lat"],site["lon"]
        # Conservative 30 km rectangular margin for 25 km later analysis.
        dlat=.30
        dlon=.30/math.cos(math.radians(lat))
        local |= tiles((lon-dlon,lat-dlat,lon+dlon,lat+dlat))
    region=set().union(*(tiles(b) for b in REGIONS.values()))
    for res,points in ((30,local),(90,region)):
        for y,x in sorted(points):
            out.append({"resolution_m_nominal":res,"lat_tile":y,"lon_tile":x,
                        "tile_id":identifier(res,y,x),"url":tile_url(res,y,x),
                        "study_envelopes":";".join(k for k,b in REGIONS.items() if (y,x) in tiles(b))})
    return out

def digest(path,method="sha256"):
    h=hashlib.new(method)
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024**2),b""):h.update(chunk)
    return h.hexdigest()

def validate_raster(path,y,x):
    from osgeo import gdal,osr
    gdal.UseExceptions()
    ds=gdal.Open(str(path))
    if ds is None or ds.RasterCount!=1: raise ValueError("Not a single-band elevation raster")
    gt=ds.GetGeoTransform()
    crs=ds.GetSpatialRef()
    if not crs or not crs.IsGeographic():raise ValueError("Not a geographic source raster")
    left,top=gt[0],gt[3]
    right=left+gt[1]*ds.RasterXSize; bottom=top+gt[5]*ds.RasterYSize
    if max(abs(left-x),abs(right-(x+1)),abs(bottom-y),abs(top-(y+1)))>.005:
        raise ValueError(f"Unexpected tile extent {left,bottom,right,top}")
    # Read full raster to reject truncated/corrupt compressed blocks.
    import numpy as np
    a=ds.GetRasterBand(1).ReadAsArray()
    nd=ds.GetRasterBand(1).GetNoDataValue()
    valid=np.isfinite(a)&(a!=nd if nd is not None else True)
    if not valid.any():raise ValueError("No valid elevation")
    return {"size":[ds.RasterXSize,ds.RasterYSize],"bounds":[left,bottom,right,top],
            "pixel_degrees":[gt[1],abs(gt[5])],"crs_wkt":crs.ExportToWkt(),
            "nodata":nd,"valid_cells":int(valid.sum()),"elevation_min_m":float(a[valid].min()),"elevation_max_m":float(a[valid].max())}

def fetch(spec,cache,deadline=None,adopt=False):
    res,y,x=(spec[k] for k in ("resolution_m_nominal","lat_tile","lon_tile"))
    path=cache/(identifier(res,y,x)+".tif")
    meta=path.with_suffix(".json")
    url=tile_url(res,y,x)
    if path.exists() and meta.exists():
        rec=json.loads(meta.read_text())
        if rec.get("url")==url and rec.get("sha256")==digest(path) and rec.get("bytes")==path.stat().st_size:
            validate_raster(path,y,x)
            return rec
        raise ValueError("Cache checksum mismatch; quarantine manually")
    if path.exists() and not adopt:raise ValueError("Untracked cache file; use explicit --adopt-existing or remove")
    if sum(f.stat().st_size for f in cache.glob("*.tif"))>=CACHE_LIMIT:raise ValueError("Cache size limit reached")
    if deadline and time.monotonic()>=deadline:raise TimeoutError("Run budget exceeded")
    # Curl bounded connection + no-progress limit; at most 3 attempts total.
    def curl(args):
        remaining=300 if deadline is None else min(300,max(1,int(deadline-time.monotonic())))
        if deadline and time.monotonic()>=deadline:raise TimeoutError("Run budget exceeded")
        return subprocess.run(["curl","--fail","--silent","--show-error","--location",
            "--connect-timeout","120","--speed-limit","1024","--speed-time","120",
            "--max-time",str(remaining),*args],check=True,capture_output=True,text=True)
    part=path.with_suffix(".tif.part")
    for attempt in range(1,4):
        try:
            headers=curl(["-I",url]).stdout
            d={}
            for line in headers.splitlines():
                if ":" in line:
                    k,v=line.split(":",1);d[k.lower()]=v.strip()
            length=int(d["content-length"])
            etag=d.get("etag","").strip('"')
            if not length>0 or not etag:raise ValueError("Missing server size or ETag")
            if sum(f.stat().st_size for f in cache.glob("*.tif") if f!=path)+length>CACHE_LIMIT:raise ValueError("Cache size limit reached")
            candidate=path if path.exists() else part
            if candidate==part:curl(["--header",f'If-Match: "{etag}"',"-o",str(part),url])
            if candidate.stat().st_size!=length:raise ValueError("Content length mismatch")
            # S3 single-part ETag is MD5 for these public objects. Multipart ETag is not a hash.
            if len(etag)==32 and digest(candidate,"md5")!=etag:raise ValueError("Single-part ETag mismatch")
            if candidate==path and len(etag)!=32:raise ValueError("Cannot adopt untracked multipart object")
            info=validate_raster(candidate,y,x)
            rec={**spec,"status":"VERIFIED_RASTER","bytes":length,"etag":etag,"last_modified":d.get("last-modified"),
                 "sha256":digest(candidate),"retrieved_utc":datetime.now(timezone.utc).isoformat(),
                 "vertical_datum":"EGM2008 (provider specification)","raster":info}
            if candidate==part:os.replace(part,path)
            tmp=meta.with_suffix(".json.part");tmp.write_text(json.dumps(rec,indent=2));os.replace(tmp,meta)
            return rec
        except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError,TimeoutError) as exc:
            part.unlink(missing_ok=True)
            if attempt==3 or (deadline and time.monotonic()>=deadline):raise
            time.sleep(min(2**attempt,max(0,deadline-time.monotonic()) if deadline else 10))
    raise RuntimeError("unreachable")

def write_csv(path,rows):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sites",type=Path,default=ROOT/"data/uzb_archaeological_sites.json")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cache",type=Path)
    p.add_argument("--mode",choices=["plan","pilot","regional-pilot","batch","mosaic"],default="plan")
    p.add_argument("--resolution",type=int,choices=[30,90],default=90)
    p.add_argument("--start",type=int,default=0);p.add_argument("--limit",type=int,default=5)
    p.add_argument("--budget-seconds",type=int,default=3600)
    p.add_argument("--adopt-existing",action="store_true")
    a=p.parse_args()
    sites=json.loads(a.sites.read_text())
    if len(sites)!=220 or len({s["site_id"] for s in sites})!=220:raise ValueError("Expected 220 unique canonical sites")
    a.out.mkdir(parents=True,exist_ok=True)
    rows=plan(sites); write_csv(a.out/"tile_plan.csv",rows)
    summary={"planned":{"30":sum(r["resolution_m_nominal"]==30 for r in rows),"90":sum(r["resolution_m_nominal"]==90 for r in rows)},
             "extent_type":"rectangular study envelopes; not political boundaries","mode":a.mode}
    if a.mode!="plan":
        if a.cache is None or a.start<0 or a.limit<1 or a.budget_seconds<1:raise ValueError("Invalid batch")
        a.cache.mkdir(parents=True,exist_ok=True)
        if a.mode=="pilot":
            picks=[r for r in rows if (r["lat_tile"],r["lon_tile"])==(40,71)]
        elif a.mode=="mosaic":
            picks=[r for r in rows if r["resolution_m_nominal"]==a.resolution]
        elif a.mode=="regional-pilot":
            representative={(40,71),(43,77),(42,74),(38,68),(38,58),(36,66),(39,76)}
            picks=[r for r in rows if r["resolution_m_nominal"]==90 and (r["lat_tile"],r["lon_tile"]) in representative]
        else:
            picks=[r for r in rows if r["resolution_m_nominal"]==a.resolution][a.start:a.start+a.limit]
        if not picks:raise ValueError("Empty tile batch")
        deadline=time.monotonic()+a.budget_seconds
        results=[]
        for spec in picks:
            try:
                if a.mode=="mosaic" and not all((a.cache/(spec["tile_id"]+suffix)).exists() for suffix in (".json",".tif")):raise ValueError("Missing verified tile")
                results.append(fetch(spec,a.cache,deadline,a.adopt_existing))
            except Exception as e:results.append({**spec,"status":"UNAVAILABLE","error":str(e)})
        (a.out/"download_manifest.json").write_text(json.dumps(results,indent=2))
        summary["verified"]=sum(r["status"]=="VERIFIED_RASTER" for r in results)
        summary["requested"]=len(picks)
        summary["full_requested_coverage"]=summary["verified"]==summary["requested"]
        summary["full_study_mosaic"]=a.mode=="mosaic" and summary["full_requested_coverage"]
        for res in (30,90):
            paths=[str(a.cache/(r["tile_id"]+".tif")) for r in results if r["status"]=="VERIFIED_RASTER" and r["resolution_m_nominal"]==res]
            if paths:
                spacing=str((1 if res==30 else 3)/3600)
                subprocess.run(["gdalbuildvrt","-overwrite","-resolution","user","-tr",spacing,spacing,"-vrtnodata","-9999",
                    str(a.out/f"available_{res}m.vrt"),*paths],check=True)
    (a.out/"acquisition_summary.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary))
    if a.mode!="plan" and summary["verified"]!=summary["requested"]:raise SystemExit(2)

if __name__=="__main__":main()
