"""Distance to mapped modern HydroRIVERS reaches, not ancient channels."""
import argparse,json,math
from pathlib import Path
from osgeo import ogr,osr
from dem_site_analysis import rows,write
from dem_acquire import digest

def main():
    p=argparse.ArgumentParser()
    for arg in ("out","archive","shapefile"):p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    d=ogr.Open(str(a.shapefile));l=d.GetLayer(0);source=l.GetSpatialRef();source.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    out=[]
    for r in rows(a.out/"terrain_points.csv"):
        if r["resolution_m"]!="90":continue
        lat,lon=float(r["latitude"]),float(r["longitude"]);target=osr.SpatialReference()
        target.ImportFromProj4(f"+proj=aeqd +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m +no_defs")
        target.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER); tr=osr.CoordinateTransformation(source,target)
        dy=55000/110000;dx=dy/math.cos(math.radians(abs(lat)+dy))
        l.SetSpatialFilterRect(lon-dx,lat-dy,lon+dx,lat+dy)
        origin=ogr.Geometry(ogr.wkbPoint);origin.AddPoint_2D(0,0)
        best=None
        for f in l:
            g=f.GetGeometryRef().Clone()
            if g.Transform(tr)!=0:continue
            dist=g.Distance(origin)
            if dist>=0 and dist<=50000 and (best is None or dist<best[0]):best=(dist,f.GetField("HYRIV_ID"))
        record={"point_id":r["point_id"],"kind":r["kind"],"search_radius_m":50000,"status":"NO_MAPPED_REACH_WITHIN_50KM"}
        if best:record.update(status="MAPPED_MODERN_REACH",distance_m=best[0],hydrorivers_id=best[1])
        out.append(record)
    write(a.out/"modern_river_distance.csv",out)
    (a.out/"river_provenance.json").write_text(json.dumps({"product":"HydroRIVERS v1.0 Asia","url":"https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip","bytes":a.archive.stat().st_size,"sha256":digest(a.archive),"limitations":"Mapped river network; small channels and irrigation omitted; not historical."},indent=2))
if __name__=="__main__":main()
