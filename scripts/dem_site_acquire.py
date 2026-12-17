"""Plan and acquire shared tiles for canonical site points and audited stations."""
import argparse,csv,json,math,time,sys,concurrent.futures
from pathlib import Path
from dem_acquire import tiles,identifier,tile_url,fetch,digest

def read_points(sites_path,station_csv):
    s=json.loads(sites_path.read_text())
    if len(s)!=220 or len({x["site_id"] for x in s})!=220:raise ValueError("Expected 220 sites")
    pts=[(x["lat"],x["lon"]) for x in s]
    with station_csv.open() as f:
        stations=list(csv.DictReader(f))
    if len({x["station_id"] for x in stations})!=len(stations):raise ValueError("Duplicate station")
    return pts+[(float(x["latitude"]),float(x["longitude"])) for x in stations]

def point_tiles(lat,lon,buffer_m=27000):
    # conservative degree margin at latitude; 2 km halo outside 25 km disk
    dlat=buffer_m/110000
    dlon=buffer_m/(110000*math.cos(math.radians(abs(lat)+dlat)))
    return tiles((lon-dlon,lat-dlat,lon+dlon,lat+dlat))

def specs(points,res):
    keys=set().union(*(point_tiles(y,x) for y,x in points))
    return [{"resolution_m_nominal":res,"lat_tile":y,"lon_tile":x,"tile_id":identifier(res,y,x),
             "url":tile_url(res,y,x),"study_envelopes":"site/station buffered windows"} for y,x in sorted(keys)]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sites",type=Path,required=True);p.add_argument("--stations",type=Path,required=True)
    p.add_argument("--cache",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--res",type=int,choices=[30,90],required=True);p.add_argument("--workers",type=int,default=5)
    p.add_argument("--budget",type=int,default=1200)
    a=p.parse_args()
    if not 1<=a.workers<=6 or a.budget<=0:raise ValueError("Invalid run limits")
    a.cache.mkdir(parents=True,exist_ok=True);a.out.mkdir(parents=True,exist_ok=True)
    plan=specs(read_points(a.sites,a.stations),a.res)
    (a.out/f"plan_{a.res}.json").write_text(json.dumps(plan,indent=2))
    print("tiles requested",a.res,len(plan),flush=True)
    deadline=time.monotonic()+a.budget
    def work(spec):
        try:return fetch(spec,a.cache,deadline)
        except Exception as e:return {**spec,"status":"UNAVAILABLE","error":str(e)}
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures=[pool.submit(work,r) for r in plan]
        for future in concurrent.futures.as_completed(futures):
            r=future.result();results.append(r)
            print(a.res,len(results),len(plan),r["tile_id"],r["status"],flush=True)
            # Atomic checkpoint after each tile, sorted for deterministic manifest.
            tmp=a.out/f"tiles_{a.res}.json.part"
            tmp.write_text(json.dumps(sorted(results,key=lambda x:x["tile_id"]),indent=2))
            tmp.replace(a.out/f"tiles_{a.res}.json")
    if any(r["status"]!="VERIFIED_RASTER" for r in results):raise SystemExit(2)
if __name__=="__main__":main()
