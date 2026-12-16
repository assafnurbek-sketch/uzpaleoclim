#!/usr/bin/env python3
"""Inventory raw source files; structural checks only, no proxy calibration."""
import argparse, csv, hashlib, json, re, zipfile
from collections import Counter
from pathlib import Path
from decimal import Decimal
from urllib.parse import urlparse
MISSING={"","na","n/a","nan","null","-9999","-9999.0"}
def finite(s):
    try:
        v=Decimal(s)
        return v if v.is_finite() else None
    except Exception:
        return None
def group(name):
    if name.startswith("kesang"):return "kesang"
    if name.startswith("tan2024"):return "talisman"
    if name.startswith("uluu"):return "uluu-too"
    if name.startswith("guliya"):return "guliya"
    if name.startswith("kyrg") or name.startswith("Asi-KYRG"):return "tree-rings"
    if name.startswith(("steinhilber","delaygue","muscheler")):return "solar"
    if name.startswith("tau"):return "volcanic-aerosol"
    i=int(name.split("-")[-1].split(".")[0])
    if i>=987373:return "fazilman"
    if i>=981858:return "tusdb"
    return "son-kol"
def information(lines):
    vals={}
    for l in lines:
        if l.startswith("# Dataset_DOI:"): vals["dataset_doi"]=l.split(":",1)[1].strip()
        if l.startswith("License:"): vals["license"]=l.split(":",1)[1].strip()
        if l.startswith("Citation:"): vals["citation"]=l.split(":",1)[1].strip()
        if l.startswith("#   Collection_Name:"): vals["collection_name"]=l.split(":",1)[1].strip()
        if l.startswith("Size:"): vals["publisher_size_label"]=l.split(":",1)[1].strip()
    return vals
def inspect_table(lines,kind):
    if kind=="pangaea":
        i=next(i for i,s in enumerate(lines) if s.strip()=="*/")+1
        data=[(n+1,s) for n,s in enumerate(lines) if n>=i and s.strip()]
        sep="tab"
    elif kind=="giss-text":
        i=next(i for i,s in enumerate(lines) if s.startswith("year/mon "))
        data=[(n+1,s) for n,s in enumerate(lines) if n>=i and s.strip()]
        sep="space"
    else:
        ii=[i for i,s in enumerate(lines) if re.match(r"^#\s*Data:\s*$",s)]
        if not ii:return {"qa_status":"LEGACY_MULTITABLE_OR_FORMAT_REQUIRES_SOURCE_SPECIFIC_REVIEW"}
        data=[(n+1,s) for n,s in enumerate(lines) if n>ii[0] and s.strip() and not s.startswith("#")]
        sep="tab"
    if len(data)<2: return {"qa_status":"NO_DATA_ROWS_OR_HEADER_REVIEW"}
    header=data[0][1]
    if sep=="tab" and len(header.rstrip("\t").split("\t"))==1 and len(header.split())>1: sep="space"
    split=lambda s: [v.strip() for v in s.split("\t")] if sep=="tab" else s.split()
    cols=split(header)
    parsed=[(n,split(s)) for n,s in data[1:]]
    if cols and cols[-1]=="" and all(v and v[-1]=="" for _,v in parsed):
        cols=cols[:-1];parsed=[(n,v[:-1]) for n,v in parsed]
    malformed=[n for n,v in parsed if len(v)!=len(cols)]
    rows=[v for n,v in parsed if len(v)==len(cols)]
    axes=[]
    for i,c in enumerate(cols):
        if not re.search(r"age|year|depth|\bcal\b",c,re.I):continue
        vs=[finite(r[i]) for r in rows]
        vs=[v for v in vs if v is not None and str(v).lower() not in MISSING]
        if vs:axes.append({"column":c,"numeric_count":len(vs),"min":str(min(vs)),"max":str(max(vs)),
                           "decreases_in_source_order":sum(b<a for a,b in zip(vs,vs[1:])),
                           "repeated_numeric_count":len(vs)-len(set(vs))})
    return {"qa_status":"STRUCTURE_PARSED" if not malformed else "COLUMN_COUNT_REVIEW_REQUIRED",
        "data_rows":len(parsed),"well_formed_rows":len(rows),"malformed_source_lines":malformed,
        "columns":cols,"missing_by_column_index":[sum(r[i].lower() in MISSING for r in rows) for i in range(len(cols))],
        "axis_diagnostics":axes,"duplicate_header_labels":sorted(k for k,n in Counter(cols).items() if n>1)}
def inspect_nc(p):
    from scipy.io import netcdf_file
    import numpy as np
    with netcdf_file(p,"r",mmap=False) as ds:
        result={}
        for k,v in ds.variables.items():
            a=np.asarray(v.data)
            unit=getattr(v,"units","")
            if isinstance(unit,bytes):unit=unit.decode("utf-8","replace")
            mask=np.isfinite(a)
            for attr in ("_FillValue","missing_value"):
                if hasattr(v,attr):mask &= a!=getattr(v,attr)
            result[k]={"shape":list(a.shape),"units":unit,"finite_nonfill_values":int(mask.sum()),"missing_or_nonfinite":int(a.size-mask.sum())}
            if mask.any():
                result[k]["min"]=float(a[mask].min());result[k]["max"]=float(a[mask].max())
        return {"qa_status":"NETCDF_STRUCTURE_PARSED","dimensions":ds.dimensions,"variables":result}
def build(root,output,reference_manifest=None):
    output.mkdir(parents=True,exist_ok=True)
    urls={}
    if reference_manifest:
        urls.update({s["filename"]:s["source_url"] for s in json.loads(reference_manifest.read_text())["sources"]})
    for name in ("noaa_urls.txt","tree_urls.txt","pages2k-urls.txt","giss-urls.txt"):
        if not (root/name).is_file():
            if reference_manifest: continue
            raise FileNotFoundError(root/name)
        for u in (root/name).read_text().splitlines():urls[Path(urlparse(u).path).name]=u
    for name in ("guliya-d18o.txt","guliya1997.txt"):
        urls[name]="https://www.ncei.noaa.gov/pub/data/paleo/icecore/trop/guliya/"+name
    for p in root.glob("PANGAEA-*.txt"):
        id=p.stem.split("-")[1];urls[p.name]=f"https://doi.pangaea.de/10.1594/PANGAEA.{id}?format=textfile"
    sources=[]
    for name,url in sorted(urls.items()):
        p=root/name
        if not p.is_file():
            sources.append({"filename":name,"source_url":url,"status":"NOT_ACQUIRED"});continue
        raw=p.read_bytes()
        record={"filename":name,"source_url":url,"source_group":group(name),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                "status":"ACQUIRED_RAW","archive_status":"STAGED_NOT_IN_PRODUCTION"}
        if p.suffix==".nc":
            record.update(inspect_nc(p));record["license_note"]="NASA GISS source attribution; original data-provider terms must be retained."
        else:
            try:
                lines=raw.decode("utf-8-sig").splitlines()
                record["audit_text_encoding"]="utf-8-sig"
            except UnicodeDecodeError:
                lines=raw.decode("latin-1").splitlines()
                record["audit_text_encoding"]="latin-1 fallback; review original encoding"

            kind="pangaea" if name.startswith("PANGAEA-") else "giss-text" if name.startswith("tau.line") else "noaa"
            record.update(information(lines));record.update(inspect_table(lines,kind))
            record["physical_lines"]=len(lines)
            if kind=="pangaea":
                record["dataset_doi"]="10.1594/PANGAEA."+p.stem.split("-")[1]
                if "CC-BY-NC-SA" in record.get("license",""):
                    record["archive_status"]="HELD_BACK_NONCOMMERCIAL_LICENSE_REVIEW"
            elif kind=="noaa":record["license_note"]="NOAA/WDS archive, retain original source citation and metadata; confirm any dataset-specific terms."
            else:record["license_note"]="NASA GISS source attribution."
        sources.append(record)
    archives=[]
    for g in sorted({s["source_group"] for s in sources if s.get("archive_status")=="STAGED_NOT_IN_PRODUCTION"}):
        items=[s for s in sources if s.get("source_group")==g and s.get("archive_status")=="STAGED_NOT_IN_PRODUCTION"]
        path=output/(g+"-raw.zip")
        with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for s in items:
                zi=zipfile.ZipInfo(s["filename"],date_time=(2026,12,17,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(zi,(root/s["filename"]).read_bytes())
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            for s in items:
                assert hashlib.sha256(z.read(s["filename"])).hexdigest()==s["sha256"]
                s["archive_file"]=path.name
        archives.append({"filename":path.name,"source_count":len(items),"bytes":path.stat().st_size,"sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
    report={"retrieved_on":"2026-12-17","scope":"Raw acquisition and structural QA, not source-specific chronology or climate calibration.",
            "sources":sources,"archives":archives,"pending":[
                {"source":"eVolv2k v3 / EVA","url":"https://doi.org/10.26050/WDCC/eVolv2k_v3","status":"LOGIN_REQUIRED_FOR_DOWNLOAD"},
                {"source":"Central Asia loess database","url":"https://doi.org/10.12262/lsdc.17050.2452","status":"CATALOG_LOCATED_RAW_PACKAGE_NOT_ACQUIRED"},
                {"source":"Western Arid Central Asia 112-archive synthesis","url":"https://doi.org/10.1016/j.earscirev.2026.105754","status":"PRIMARY_ARCHIVE_LIST_AND_DATA_NOT_ACQUIRED"},
                {"source":"Son Kol PANGAEA 908451","url":"https://doi.org/10.1594/PANGAEA.908451","status":"DOWNLOADED_AND_STRUCTURALLY_CHECKED; NONCOMMERCIAL_LICENSE_RELEASE_REVIEW"}]}
    path=output/"source_acquisition_manifest.json";path.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source_dir",type=Path);p.add_argument("output_dir",type=Path);p.add_argument("--reference-manifest",type=Path);args=p.parse_args()
    r=build(args.source_dir,args.output_dir,args.reference_manifest)
    print("Source groups",Counter(s.get("source_group") for s in r["sources"]))
    print("QA statuses",Counter(s.get("qa_status") for s in r["sources"]))
    print("Archive statuses",Counter(s.get("archive_status") for s in r["sources"]))
    for s in r["sources"]:
        print(s["filename"],s.get("data_rows"),s.get("qa_status"),s.get("archive_status"))
