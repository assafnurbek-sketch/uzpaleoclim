"""Generate readiness, diagnostics and a checksummed manifest; no climate release."""
import argparse,csv,hashlib,json,math,statistics
from pathlib import Path
from collections import Counter
from dem_site_analysis import rows,write

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stats(v):
    return {"n":len(v),"bias_m":statistics.mean(v),"mae_m":statistics.mean(map(abs,v)),"rmse_m":math.sqrt(statistics.mean(x*x for x in v))} if v else {"n":0}
def main(a):
    p=a.out;points=rows(p/"terrain_points.csv");basins={r["point_id"]:r for r in rows(p/"modern_basins.csv")};rivers={r["point_id"]:r for r in rows(p/"modern_river_distance.csv")}
    passports={r["site_id"]:r for r in rows(a.passports)}
    readiness=[]
    for r in points:
        if r["kind"]!="site" or r["resolution_m"]!="30":continue
        pid=r["point_id"];q=passports[pid]
        readiness.append({"site_id":pid,"name":q["site_name_uz"],"coordinate_status":q["microclimate_use"],"archaeological_geo_unit":q["verified_geo_unit"],"candidate_geo_units":q["candidate_geo_units"],"elevation_30m_dsm":r["elevation_m"],"terrain_status":r["status"],"basin_status":basins[pid]["status"],"basin_level6_id":basins[pid]["level6_id"],"mapped_river_distance_m":rivers[pid].get("distance_m",""),"era5_grid_elevation_status":"NOT_ACQUIRED","historical_landscape_status":"NO_VERIFIED_SITE_SPECIFIC_GEOMETRY","climate_adjustment_status":"NOT_VALIDATED","release_gate":"COORDINATE_REVIEW" if q["microclimate_use"]=="REVIEW_COORDINATE_BEFORE_DEM" else "DESCRIPTIVE_RESEARCH_ONLY"})
    write(p/"site_dem_readiness.csv",readiness)
    comp=rows(p/"resolution_comparison.csv");off=rows(p/"station_elevation_diagnostic.csv")
    diagnostics={"30m_minus_90m_same_product":{k:stats([float(r["delta_30_minus_90_m"]) for r in comp if r["kind"]==k and r["delta_30_minus_90_m"]]) for k in ("site","station")},"30m_minus_noaa_metadata_unknown_vertical_datum":stats([float(r["dem_minus_official_m"]) for r in off if r["dem_minus_official_m"]]),"independent_accuracy_validation":"NOT_VALIDATED","coordinate_review_counts":dict(Counter(r["coordinate_status"] for r in readiness))}
    (p/"diagnostics.json").write_text(json.dumps(diagnostics,indent=2))
    inputs={k:{"sha256":sha(v),"bytes":v.stat().st_size} for k,v in {"canonical_registry":a.sites,"archaeological_passports":a.passports,"station_audit_zip":a.station_zip,"original_recommendations":a.recommendations,"original_candidates":a.candidates,"station_metadata":a.metadata,"old_audit_manifest":a.audit_manifest}.items()}
    report={"scope":"313 canonical/metadata points, 220 sites and 93 stations; experimental modern surface only","source_artifact":{"pr":142,"run_id":50004952441,"artifact_id":17093415919},"inputs":inputs,"files":{},"production_climate_adjustment_enabled":False,"status":"NOT_VALIDATED"}
    for f in sorted(p.iterdir()):
        if f.is_file() and f.name!="manifest.json":report["files"][f.name]={"sha256":sha(f),"bytes":f.stat().st_size,**({"rows":len(rows(f))} if f.suffix==".csv" else {})}
    (p/"manifest.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("out","sites","passports","station-zip","recommendations","candidates","metadata","audit-manifest"):p.add_argument("--"+arg,type=Path,required=True)
    main(p.parse_args())
