"""Optional explicit research reader. Does not modify production climate output."""
import csv,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"data"/"dem_integration"

def verified_read(root,name):
    manifest=json.loads((root/"manifest.json").read_text())
    obj=manifest["files"][name];p=root/name
    if hashlib.sha256(p.read_bytes()).hexdigest()!=obj["sha256"]:raise ValueError("Artifact checksum mismatch: "+name)
    with p.open(encoding="utf-8",newline="") as f:return list(csv.DictReader(f))

def site_profile(site_id,root=ROOT):
    if not isinstance(site_id,str) or not site_id.startswith("uzpac_site_"):raise ValueError("Invalid site ID")
    names=["terrain_points.csv","terrain_buffers_30m.csv","terrain_buffers_90m.csv","local_hydrology.csv","modern_basins.csv","modern_river_distance.csv","terrain_exposure.csv","station_terrain_links.csv","station_transects.csv"]
    result={name:[r for r in verified_read(root,name) if (r.get("point_id") or r.get("site_id"))==site_id] for name in names}
    if not result["terrain_points.csv"]:raise KeyError(site_id)
    return {"site_id":site_id,"status":"EXPLORATORY_NOT_VALIDATED","climate_adjustment_enabled":False,"historical_geometry_available":False,"records":result}
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("site_id");p.add_argument("--root",type=Path,default=ROOT)
    a=p.parse_args();print(json.dumps(site_profile(a.site_id,a.root),ensure_ascii=False,indent=2))
