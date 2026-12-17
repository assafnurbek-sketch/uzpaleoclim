"""Reproducible, research-only terrain screening; no climate correction."""
import argparse,csv,json,math,hashlib,concurrent.futures,functools
from pathlib import Path
import numpy as np
from osgeo import gdal,osr
from dem_site_acquire import point_tiles
from dem_acquire import digest
from dem_features import topography,hydrology

RADII=(500,1000,5000,10000,25000)
gdal.UseExceptions()
gdal.SetCacheMax(256*1024*1024)

def rows(p):
    with open(p,encoding="utf-8",newline="") as f:return list(csv.DictReader(f))

def write(p, data):
    if not data:return
    fields=list(dict.fromkeys(k for r in data for k in r))
    with open(p,"w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in data:w.writerow({k:round(float(v),5) if isinstance(v,(float,np.floating)) and math.isfinite(v) else "" if isinstance(v,(float,np.floating)) else v for k,v in r.items()})

def source_records(run,cache):
    result={}; audit=[]
    for res in (30,90):
        for r in json.loads((run/f"tiles_{res}.json").read_text()):
            p=cache/(r["tile_id"]+".tif")
            verified=r["status"]=="VERIFIED_RASTER" and p.exists() and digest(p)==r.get("sha256")
            audit.append({k:r.get(k,"") for k in ("resolution_m_nominal","lat_tile","lon_tile","tile_id","url","bytes","etag","last_modified","sha256","retrieved_utc","vertical_datum")}|{"status":"VERIFIED_RASTER" if verified else "UNAVAILABLE"})
            if verified:result[(res,r["lat_tile"],r["lon_tile"])]=p
    return result,audit

def metric_grid(lat,lon,res,paths,radius=25000):
    if not paths:return None
    # local azimuthal equidistant grid centered exactly at the input point
    crs=f"+proj=aeqd +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m +no_defs"
    n=math.ceil(radius/res); b=(n+.5)*res
    vrt=gdal.BuildVRT("",[str(p) for p in paths],VRTNodata=-9999,resolution="highest")
    if vrt is None:return None
    mem=gdal.Warp("",vrt,format="MEM",dstSRS=crs,outputBounds=(-b,-b,b,b),
                  width=2*n+1,height=2*n+1,dstNodata=-9999,resampleAlg="bilinear",
                  errorThreshold=0,outputType=gdal.GDT_Float32)
    if mem is None:return None
    z=mem.ReadAsArray(); z[(z==-9999)|~np.isfinite(z)]=np.nan
    return z

@functools.lru_cache(maxsize=8)
def radial_grid(res,n):
    y,x=np.ogrid[-n:n+1,-n:n+1]
    return (y*y+x*x)*res*res

def profile(point,res,tiles):
    pid,kind,lat,lon,status=point
    keys=sorted(point_tiles(lat,lon));paths=[tiles[(res,*k)] for k in keys if (res,*k) in tiles]
    base={"point_id":pid,"kind":kind,"latitude":lat,"longitude":lon,"coordinate_status":status,"resolution_m":res}
    out=[]; features=base|{"status":"UNAVAILABLE","source_tiles":";".join(p.stem for p in paths)};hydro=None
    z=metric_grid(lat,lon,res,paths)
    if z is not None:
        n=z.shape[0]//2; rr=radial_grid(res,n)
        for r in RADII:
            values=z[rr<=r*r]; v=values[np.isfinite(values)]; cov=len(v)/len(values)
            row=base|{"radius_m":r,"cells":len(values),"valid_cells":len(v),"coverage":cov,"status":"COMPLETE" if cov==1 else "PARTIAL_OR_MISSING"}
            if cov==1:
                row.update(min_m=float(v.min()),max_m=float(v.max()),mean_m=float(v.mean(dtype=np.float64)),median_m=float(np.median(v)),std_m=float(v.std(dtype=np.float64)),relief_m=float(v.max()-v.min()))
            out.append(row)
        m=math.ceil(300/res)+3; crop=z[n-m:n+m+1,n-m:n+m+1]
        if np.isfinite(crop).all():
            t=topography(crop,res)
            features.update(status="COMPLETE",elevation_m=float(z[n,n]))
            features.update({k:float(v[m,m]) for k,v in t.items()})
            if len(out)>1 and out[1]["status"]=="COMPLETE":features["coordinate_sensitivity_1km_relief_m"]=out[1]["relief_m"]
            slope=features["slope_deg"];tpi=features["tpi_m"]
            features["terrain_screen"]="low_slope" if slope<3 else "steep_screen" if slope>=15 else "intermediate_slope"
            features["position_screen"]="above_local_mean" if tpi>5 else "below_local_mean" if tpi< -5 else "near_local_mean"
        if res==90:
            d=math.ceil(3000/res); zz=z[n-d:n+d+1,n-d:n+d+1]
            hydro=base|{"status":"UNAVAILABLE","window_halfwidth_m":d*res}
            if np.isfinite(zz).all():
                h=hydrology(zz.astype(float),res)
                hydro.update(status="LOCAL_WINDOW_ONLY")
                for k,v in h.items():
                    if isinstance(v,np.ndarray) and v.shape==zz.shape: hydro[k]=float(v[d,d])
    else:
        out=[base|{"radius_m":r,"status":"UNAVAILABLE","coverage":0} for r in RADII]
    return out,features,hydro

def main():
    p=argparse.ArgumentParser()
    for arg in ("sites","passports","stations","recommendations","candidates","cache","run","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--workers",type=int,default=3); a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    sites=json.loads(a.sites.read_text()); passports={r["site_id"]:r for r in rows(a.passports)}
    stations=rows(a.stations); assert len(sites)==220 and len(passports)==220 and len(stations)==93
    points=[(r["site_id"],"site",r["lat"],r["lon"],passports[r["site_id"]]["microclimate_use"]) for r in sites]
    points += [(r["station_id"],"station",float(r["latitude"]),float(r["longitude"]),"NOAA_METADATA_POINT") for r in stations]
    tiles,audit=source_records(a.run,a.cache);write(a.out/"source_tiles.csv",audit)
    buffers=[];features=[];hydro=[]
    jobs=[(point,res) for res in (90,30) for point in points]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        for i,(b,f,h) in enumerate(pool.map(lambda j:profile(*j,tiles),jobs),1):
            buffers.extend(b);features.append(f)
            if h:hydro.append(h)
            if i%20==0:print("profiles",i,len(jobs),flush=True)
    write(a.out/"terrain_buffers_30m.csv",[r for r in buffers if r["resolution_m"]==30])
    write(a.out/"terrain_buffers_90m.csv",[r for r in buffers if r["resolution_m"]==90])
    write(a.out/"terrain_points.csv",features);write(a.out/"local_hydrology.csv",hydro)
    lookup={(r["point_id"],r["resolution_m"]):r for r in features}; rec=rows(a.recommendations); cand=rows(a.candidates)
    C={(r["site_id"],r["element"],r["station"]):r for r in cand}
    links=[]
    for r in rec:
        for rank,col in enumerate(("primary","reserve_1","reserve_2"),1):
            st=r[col]; c=C.get((r["site_id"],r["element"],st),{})
            s=lookup[(r["site_id"],90)];t=lookup.get((st,90),{})
            link={"site_id":r["site_id"],"element":r["element"],"prior_rank":rank,"station_id":st,"prior_status":r["status"],"distance_km":c.get("km",""),"prior_score":c.get("score",""),"qc_days":c.get("days",""),"coverage":c.get("coverage",""),"coordinate_status":s["coordinate_status"],"status":"NOT_EVALUATED"}
            if s["status"]==t.get("status")=="COMPLETE":
                delta=s["elevation_m"]-t["elevation_m"]
                link.update(dem_height_difference_m=delta,slope_difference_deg=abs(s["slope_deg"]-t["slope_deg"]),tpi_difference_m=abs(s["tpi_m"]-t["tpi_m"]),status="DESCRIPTIVE_ONLY")
                if s["coordinate_status"]!="REVIEW_COORDINATE_BEFORE_DEM" and c.get("score"):
                    # Prior empirical coverage score, not a calibrated probability or reassignment.
                    for scale in (250,500,1000):link[f"score_height_{scale}m_screen"]=float(c["score"])*math.exp(-abs(delta)/scale)
            links.append(link)
    write(a.out/"station_terrain_links.csv",links)
    cross=[]
    for pid,kind,*_ in points:
        r=lookup[(pid,30)];s=lookup[(pid,90)]
        item={"point_id":pid,"kind":kind,"status":"MISSING_PAIR"}
        if r["status"]==s["status"]=="COMPLETE":
            item.update(status="SAME_PRODUCT_RESOLUTION_DIAGNOSTIC",delta_30_minus_90_m=r["elevation_m"]-s["elevation_m"],elevation_30_m=r["elevation_m"],elevation_90_m=s["elevation_m"])
        cross.append(item)
    write(a.out/"resolution_comparison.csv",cross)
    official=[]
    for station in stations:
        r=lookup[(station["station_id"],30)]
        h=float(station["official_elevation_m"])
        o={"station_id":station["station_id"],"status":"MISSING_PAIR","official_elevation_m":h if h!=-999.9 else ""}
        if h!=-999.9 and r["status"]=="COMPLETE":o.update(status="DATUM_UNCONFIRMED_DIAGNOSTIC",dem_elevation_m=r["elevation_m"],dem_minus_official_m=r["elevation_m"]-h)
        official.append(o)
    write(a.out/"station_elevation_diagnostic.csv",official)
    print("complete",len(features),len(buffers),len(links),flush=True)
if __name__=="__main__":main()
