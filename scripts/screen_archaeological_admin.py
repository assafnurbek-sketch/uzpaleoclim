"""Screen immutable points against a pinned community OSM boundary snapshot.

This is NOT official cadastral geometry or archaeology identity verification.
Do not infer missing districts from nearest polygons; flag ambiguous/border points.
Only derived membership is committed, not upstream geometry.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

FILES = {"uzbekistan_regional.geojson": None,
         "tashkent_districts.geojson": "Toshkent sh.",
         "tashkent_region_districts..geojson": "Toshkent viloyati",
         "sirdaryo_region_districts.geojson": "Sirdaryo viloyati",
         "jizzakh_region_districts.geojson": "Jizzax viloyati"}
BORDER_KM = .5
def polygons(g):
    if g["type"]=="Polygon":yield g["coordinates"]
    elif g["type"]=="MultiPolygon":yield from g["coordinates"]
    elif g["type"]=="GeometryCollection":
        for child in g["geometries"]:yield from polygons(child)
    else: raise ValueError(f"Unexpected geometry: {g['type']}")
def ring_inside(p, ring):
    x,y=p; inside=False
    for (a,b),(c,d) in zip(ring,ring[1:]+ring[:1]):
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a: inside=not inside
    return inside
def distance_km(p,ring):
    """Approximate local equirectangular point-segment distance (triage only)."""
    x,y=p; kx=111.195*math.cos(math.radians(y)); ky=111.195
    best=float("inf")
    for (a,b),(c,d) in zip(ring,ring[1:]+ring[:1]):
        a,b,c,d=(a-x)*kx,(b-y)*ky,(c-x)*kx,(d-y)*ky
        u,v=c-a,d-b; n=u*u+v*v
        t=max(0,min(1,-(a*u+b*v)/n)) if n else 0
        best=min(best,math.hypot(a+t*u,b+t*v))
    return best
def memberships(point,features,prop):
    inside=[]; near=[]
    for feat in features:
        name=feat["properties"][prop]
        for poly in polygons(feat["geometry"]):
            if ring_inside(point,poly[0]) and not any(ring_inside(point,r) for r in poly[1:]): inside.append(name)
            # Distances only used as a triage flag close to a border.
            if any(distance_km(point,r)<=BORDER_KM for r in poly):near.append(name)
    inside=sorted(set(inside));near=sorted(set(near))
    if len(inside)==1 and not near: return inside[0],"SINGLE_INTERIOR",""
    if near: return ";".join(inside),"BORDER_REVIEW",";".join(near)
    return ";".join(inside),"OVERLAP_REVIEW" if inside else "OUTSIDE_POLYGONS",""
def build(sites,sourcedir,meta):
    loaded={}
    for rec in meta:
        p=sourcedir/rec["file"]; b=p.read_bytes()
        if hashlib.sha256(b).hexdigest()!=rec["sha256"]:raise ValueError(f"Hash mismatch: {p}")
        if hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()!=rec["git_blob_sha"]:raise ValueError(f"Git blob mismatch: {p}")
        f=json.loads(b)["features"]
        if len(f)!=rec["feature_count"]:raise ValueError("Feature count mismatch")
        loaded[p.name]=f
    if set(loaded)!=set(FILES):raise ValueError("Incomplete pinned boundary set")
    if len(sites)!=220 or len({s["site_id"] for s in sites})!=220:raise ValueError("Expected 220 unique IDs")
    out=[]
    for s in sites:
        pt=(s["lon"],s["lat"])
        reg,status,near=memberships(pt,loaded["uzbekistan_regional.geojson"],"ADM1_UZ")
        ds,dsstatus,dsnear="","DISTRICT_LAYER_NOT_AVAILABLE",""
        if status=="SINGLE_INTERIOR":
            for f,r in FILES.items():
                if r==reg: ds,dsstatus,dsnear=memberships(pt,loaded[f],"ADM2_UZ")
        else:dsstatus="REGION_REVIEW_FIRST"
        out.append(dict(site_id=s["site_id"],latitude=s["lat"],longitude=s["lon"],point_region=reg,region_screen_status=status,near_region_boundaries=near,
                        point_district=ds,district_screen_status=dsstatus,near_district_boundaries=dsnear,
                        provenance="Pinned OSM-derived community geometry; see administrative_boundary_sources.json"))
    return out
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sites",type=Path,required=True);p.add_argument("--boundaries",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    rows=build(json.loads(a.sites.read_text()),a.boundaries,json.loads(a.manifest.read_text()))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with a.out.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
if __name__=="__main__":main()
