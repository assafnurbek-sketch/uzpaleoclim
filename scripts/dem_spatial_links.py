"""HydroBASINS point associations and terrain transect screens, not palaeorivers."""
import argparse,csv,json,math,functools,zipfile,tempfile
from pathlib import Path
import numpy as np
from osgeo import ogr,gdal,osr
from dem_site_analysis import rows,write,source_records,metric_grid
from dem_site_acquire import point_tiles
from dem_features import horizons,solar
from dem_acquire import digest

def basin_points(points,archive):
    tmp=tempfile.TemporaryDirectory()
    stem="hybas_as_lev06_v1c"
    with zipfile.ZipFile(archive) as z:
        for suffix in (".shp",".dbf",".shx",".prj"):
            (Path(tmp.name)/(stem+suffix)).write_bytes(z.read(stem+suffix))
    ds=ogr.Open(str(Path(tmp.name)/(stem+".shp")))
    if ds is None:raise ValueError("Invalid HydroBASINS archive")
    layer=ds.GetLayer(0);out=[]
    for p in points:
        x=float(p["longitude"]);y=float(p["latitude"])
        geom=ogr.Geometry(ogr.wkbPoint);geom.AddPoint_2D(x,y)
        layer.SetSpatialFilter(geom)
        matches=[f.GetField("HYBAS_ID") for f in layer if f.GetGeometryRef().Intersects(geom)]
        out.append({"point_id":p["point_id"],"kind":p["kind"],"status":"UNIQUE_CURRENT_BASIN" if len(matches)==1 else "NO_OR_AMBIGUOUS_BASIN","level6_id":matches[0] if len(matches)==1 else "","candidate_ids":";".join(map(str,matches))})
    layer=None;ds=None;tmp.cleanup()
    return out

@functools.lru_cache(maxsize=12)
def load_tile(p):
    d=gdal.Open(str(p));return d.ReadAsArray(),gdal.InvGeoTransform(d.GetGeoTransform()),d.GetRasterBand(1).GetNoDataValue()

def sample(tiles,lat,lon):
    p=tiles.get((90,math.floor(lat),math.floor(lon)))
    if not p:return None
    a,inv,nd=load_tile(p);x,y=gdal.ApplyGeoTransform(inv,lon,lat);i,j=math.floor(y),math.floor(x)
    if i<0 or j<0 or i>=a.shape[0] or j>=a.shape[1]:return None
    v=float(a[i,j]);return v if math.isfinite(v) and v!=nd else None

def transect(a,b,tiles):
    lat1,lon1,lat2,lon2=map(float,(a["latitude"],a["longitude"],b["latitude"],b["longitude"]))
    dr=math.pi/180
    dlat=(lat2-lat1)*dr;dlon=(lon2-lon1)*dr
    h=math.sin(dlat/2)**2+math.cos(lat1*dr)*math.cos(lat2*dr)*math.sin(dlon/2)**2
    distance=6371008.8*2*math.asin(math.sqrt(min(1,h)))
    n=max(2,math.ceil(distance/1000)+1)
    f=np.linspace(0,1,n);v=[sample(tiles,lat1+(lat2-lat1)*x,lon1+(lon2-lon1)*x) for x in f]
    count=sum(x is not None for x in v)
    out={"distance_haversine_m":distance,"samples":n,"valid_samples":count,"status":"INCOMPLETE_TRANSECT"}
    if count==n:
        out.update(status="COMPLETE_TERRAIN_SCREEN",max_elevation_m=max(v),max_above_endpoint_chord_m=max(np.array(v)-(v[0]+(v[-1]-v[0])*f)))
    return out

def main():
    p=argparse.ArgumentParser()
    for arg in ("out","run","cache","basins"):p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args(); pts=[r for r in rows(a.out/"terrain_points.csv") if r["resolution_m"]=="90"]
    tiles,_=source_records(a.run,a.cache)
    basins=basin_points(pts,a.basins);write(a.out/"modern_basins.csv",basins)
    B={r["point_id"]:r for r in basins};P={r["point_id"]:r for r in pts};links=rows(a.out/"station_terrain_links.csv");pairs={}
    for l in links:
        k=(l["site_id"],l["station_id"])
        if k not in pairs and k[1] in P:
            A,C=B[k[0]],B[k[1]]
            pairs[k]={"site_id":k[0],"station_id":k[1],"site_basin":A["level6_id"],"station_basin":C["level6_id"],
              "same_level6_basin":str(A["level6_id"]==C["level6_id"]).lower() if A["level6_id"] and C["level6_id"] else "",**transect(P[k[0]],P[k[1]],tiles)}
        if l["coordinate_status"]=="REVIEW_COORDINATE_BEFORE_DEM":
            for key in list(l):
                if key.startswith("score_"):l[key]=""
    write(a.out/"station_terrain_links.csv",links);write(a.out/"station_transects.csv",list(pairs.values()))
    horizon=[]
    for r in pts:
        lat,lon=float(r["latitude"]),float(r["longitude"]); paths=[tiles[(90,*k)] for k in sorted(point_tiles(lat,lon,4000)) if (90,*k) in tiles]
        z=metric_grid(lat,lon,90,paths,3000)
        record={"point_id":r["point_id"],"kind":r["kind"],"status":"UNAVAILABLE"}
        if z is not None and r["status"]=="COMPLETE" and np.isfinite(z).all():
            c=z.shape[0]//2;az,h=horizons(z,90,(c,c))
            record.update(status="GEOMETRIC_SCREEN_ONLY",sky_view_horizontal_approx=float(np.mean(np.cos(np.radians(np.maximum(0,h)))**2)),max_horizon_deg=float(max(h)),horizon_azimuth_deg=";".join(map(str,az)),horizon_deg=";".join(f"{v:.3f}" for v in h))
            for s,decl in (("winter",-23.44),("equinox",0),("summer",23.44)):
                v=solar(lat,decl,az,h,float(r["slope_deg"]),float(r["aspect_deg"]) if r["aspect_deg"] else np.nan,0)
                for key,val in v.items():record[s+"_"+key]=val
        horizon.append(record)
    write(a.out/"terrain_exposure.csv",horizon)
    (a.out/"basin_provenance.json").write_text(json.dumps({"product":"HydroBASINS Asia level 6 v1c","url":"https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev06_v1c.zip","sha256":digest(a.basins),"bytes":a.basins.stat().st_size,"limitations":"Modern SRTM-derived mapped subbasins; no historical hydrology inferred."},indent=2))
    print("spatial links",len(pairs),"basins",len(basins),"horizons",len(horizon))
if __name__=="__main__":main()
