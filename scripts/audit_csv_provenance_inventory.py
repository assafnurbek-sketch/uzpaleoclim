"""Read-only screening of CSVs. Flags are evidence for human review, never deletion."""
import csv, collections, hashlib, io, json, os, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
from scripts.repository_data_store import digest, restore

ROOT=Path.cwd()
REPORT=Path(os.environ["RUNNER_TEMP"])/"csv-audit-output"
REPORT.mkdir(exist_ok=True)
PIN="d8e44b01321113bda7cf013964a78f544325335d4987fce4a7d3d7e345079662"
COMMIT="416d79059b89cb34c880f71f1bd2094e16d77be9"
RAW_PIN="dedea67f96a5dce2dbd7692c913aba0d5fe809e1da96f6a5e571177b015cfc5b"
BASE="UzPac:UzPaC/12_Research/2026-12-17"
files=subprocess.check_output(["git","ls-files","-z"]).decode().split("\0")
paths=sorted(p for p in files if p.lower().endswith(".csv"))
print("GIT_CSV_COUNT",len(paths),flush=True)
csv.field_size_limit(16*1024*1024)
url=re.compile(r"https?://[^\s\"'\]\[<>]+|10\.\d{4,9}/[^\s\"'\]\[<>]+",re.I)
synth=re.compile(r"synthe[st]|simulat|generat|interpolat|extrapolat|fallback|heuristic|ml_top3|modelled|modeled|unverified|not_validated|unknown|placeholder",re.I)
statuscols=re.compile(r"source|provenance|method|status|origin|quality|model|flag|type", re.I)
physical=re.compile(r"(^|_)(tmax|tmin|temp(?:erature)?|prcp|precip(?:itation)?|rainfall|discharge|streamflow|et0|d18o|d13c|avg_t|ensemble_t|ensemble_p)(_|$)", re.I)
derive=re.compile(r"(^|[/_.-])(result[s]?|output[s]?|audit|validation|diagnostic[s]?|report[s]?|manifest|registry|summary|candidate[s]?|readiness|profile[s]?|screen|comparison|fixture[s]?|test[s]?|metadata|provenance|index|plan|mapping)([/_.-]|$)",re.I)
metadata={}
for p in files:
    if p and p.lower().endswith((".json",".md",".txt",".yml",".yaml")):
        try:
            q=ROOT/p
            if q.stat().st_size <= 4*1024*1024: metadata[p]=q.read_text(encoding="utf-8",errors="replace")
        except OSError: pass
source_rows=json.loads((ROOT/"data/drive_research/sources.json").read_text())
source_hash=collections.defaultdict(list)
for row in source_rows: source_hash[row["sha256"]].append(row)

def get(remote,dest):
    subprocess.run(["rclone","copyto",remote,str(dest),"--retries","3","--timeout","120s"],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def safe_name(s):
    p=Path(s)
    if p.is_absolute() or ".." in p.parts or "\\" in s or "\n" in s or "\r" in s: raise ValueError("Invalid archive path")
    return s

def screen(raw,path,sha):
    flags=[]; markers=collections.Counter(); embedded=set(); n=0; malformed=0; blank=0; duplicate=0; seen=set(); nums=collections.defaultdict(lambda:[0,0,None,None]); dates=collections.Counter(); header=[]
    try:
        # UTF-8-sig preserves legitimate BOM. A fallback is explicitly flagged.
        try: raw.decode("utf-8-sig")
        except UnicodeDecodeError: flags.append("NON_UTF8_REVIEW")
        stream=io.TextIOWrapper(io.BytesIO(raw),encoding="utf-8-sig",errors="replace",newline="")
        sample=stream.read(8192); stream.seek(0)
        try: dialect=csv.Sniffer().sniff(sample,delimiters=",;\t|")
        except csv.Error: dialect=csv.excel
        reader=csv.reader(stream,dialect,strict=True)
        header=next(reader,[])
        ix=[i for i,h in enumerate(header) if statuscols.search(h)]
        nx=[i for i,h in enumerate(header) if physical.search(h)]
        di=[i for i,h in enumerate(header) if h.strip().lower() in ("date","time","datetime","timestamp")]
        if not header: flags.append("EMPTY_FILE")
        if len(set(header)) != len(header): flags.append("DUPLICATE_COLUMN_NAMES")
        for r in reader:
            if not any(x.strip() for x in r): blank+=1; continue
            n+=1
            if len(r)!=len(header): malformed+=1; continue
            if len(seen)<300000:
                h=hashlib.sha256(json.dumps(r,ensure_ascii=False).encode()).digest()
                if h in seen: duplicate+=1
                seen.add(h)
            for i in ix:
                v=r[i].strip()
                if len(v)<120 and synth.search(v): markers[v]+=1
                if len(embedded)<20: embedded.update(url.findall(v)[:2])
            for i in nx:
                try: v=float(r[i])
                except ValueError: continue
                if not __import__("math").isfinite(v): continue
                a=nums[header[i]]; a[0]+=1;a[1]+=v==0;a[2]=v if a[2] is None else min(a[2],v);a[3]=v if a[3] is None else max(a[3],v)
            for i in di:
                d=r[i].strip()
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}",d): dates[d[:4]]+=1
        if n==0: flags.append("HEADER_ONLY_OR_EMPTY")
        if malformed: flags.append("ROW_WIDTH_MISMATCH")
        if duplicate: flags.append("EXACT_DUPLICATE_ROWS")
        if len(seen)>=300000: flags.append("DUPLICATE_SCREEN_CAPPED")
        if markers: flags.append("SYNTHETIC_OR_QUALITY_MARKERS_REVIEW")
        zero=[k for k,a in nums.items() if a[0]>=10 and a[1]==a[0]]
        if zero: flags.append("ALL_ZERO_PHYSICAL_COLUMN")
        if "daily" in path.lower() and dates and max(dates.values())<=12: flags.append("DAILY_NAME_MONTHLY_OR_SPARSE")
    except (csv.Error,UnicodeError,ValueError) as e:
        flags.append("CSV_PARSE_ERROR")
    refs=[]; basename=Path(path).name; exact=[]
    for p,body in metadata.items():
        # Full paths and hash mentions are stronger than basename references.
        if sha in body:
            exact.append(p)
        if path in body or (len(basename)>6 and basename in body and Path(p).parent==Path(path).parent):
            m=body.find(path)
            if m<0:m=body.find(basename)
            links=url.findall(body[max(0,m-800):m+800])
            refs.append({"document":p,"nearby_links":list(dict.fromkeys(links))[:4]})
    known=source_hash.get(sha,[])
    linked=bool(embedded or any(r["nearby_links"] for r in refs) or any(row.get("url") or row.get("git") or row.get("archive") for row in known))
    if not linked: flags.append("NO_SPECIFIC_SOURCE_LINK_FOUND")
    if derive.search(path): flags.append("DERIVED_OR_ADMINISTRATIVE_REVIEW")
    if re.search(r"synthetic|simulat|ml_top3|synthesi|era5_master",path,re.I): flags.append("LEGACY_OR_MODEL_FILENAME_REVIEW")
    status="REVIEW" if flags else "SOURCE_LINK_FOUND_NEEDS_SCIENTIFIC_VALIDATION"
    return dict(path=path,sha256=sha,bytes=len(raw),rows=n,columns=len(header),header=header,malformed=malformed,blank=blank,exact_duplicate_rows_lower_bound=duplicate,markers=dict(markers.most_common(12)),physical_stats=dict(nums),source_manifest_matches=known,hash_references=exact[:20],metadata_references=refs[:20],embedded_links=sorted(embedded)[:20],flags=flags,status=status)

with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp); mf=t/"manifest.json"; zf=t/"research.zip"; rawmf=t/"ALL363.sha256"
    get(f"UzPac:UzPaC/14_Repository_Data/{COMMIT}/manifest.json",mf)
    get(f"UzPac:UzPaC/14_Repository_Data/{COMMIT}/research.zip",zf)
    if digest(mf)!=PIN: raise ValueError("Repository manifest pin mismatch")
    manifest=json.loads(mf.read_text()); restore(zf,manifest,None)
    with zipfile.ZipFile(zf) as z:
        archive={p:hashlib.sha256(z.read(p)).hexdigest() for p in z.namelist() if p.lower().endswith(".csv")}
    get(BASE+"/manifests/ALL363.sha256",rawmf)
    if digest(rawmf)!=RAW_PIN: raise ValueError("Initial manifest pin mismatch")
    raw_manifest={}
    for line in rawmf.read_text().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64}) [ *](.+)",line)
        if not m: raise ValueError("Invalid SHA manifest line")
        name=safe_name(m.group(2))
        if name.lower().endswith(".csv"): raw_manifest[name]=m.group(1)
    listing=t/"csv-paths.txt";listing.write_text("\n".join(sorted(raw_manifest))+"\n")
    rawdir=t/"initial";rawdir.mkdir()
    subprocess.run(["rclone","copy",BASE+"/files",str(rawdir),"--files-from-raw",str(listing),"--retries","3","--timeout","120s"],check=True)
    for p,h in raw_manifest.items():
        if digest(rawdir/p)!=h: raise ValueError("Initial CSV checksum mismatch")
    print("DRIVE_CSV_COUNTS",json.dumps({"initial_paths":len(raw_manifest),"repository_zip_paths":len(archive),"distinct_content":len(set(raw_manifest.values())|set(archive.values()))}),flush=True)
    ah=collections.defaultdict(list);rh=collections.defaultdict(list)
    for p,h in archive.items():ah[h].append(p)
    for p,h in raw_manifest.items():rh[h].append(p)
    records=[]; gh=collections.defaultdict(list)
    for p in paths:
        raw=(ROOT/p).read_bytes();h=hashlib.sha256(raw).hexdigest();gh[h].append(p)
        record=screen(raw,p,h);record.update(drive_repository_paths=ah[h],drive_initial_paths=rh[h],repository_same_path_match=archive.get(p)==h)
        if not (ah[h] or rh[h]):record["flags"].append("NOT_MATCHED_IN_TWO_VERIFIED_DRIVE_ARCHIVES")
        records.append(record)
    extras=[]
    for p,h in raw_manifest.items():
        if h not in gh:
            record=screen((rawdir/p).read_bytes(),p,h);record["archive"]="INITIAL_DRIVE_ONLY_BY_HASH";extras.append(record)
    with zipfile.ZipFile(zf) as z:
        for p,h in archive.items():
            if h not in gh:
                record=screen(z.read(p),p,h);record["archive"]="REPOSITORY_DRIVE_ONLY_BY_HASH";extras.append(record)
    for r in records:
        if len(gh[r["sha256"]])>1:r["flags"].append("IDENTICAL_GIT_CSV_CONTENT")
        r["git_identical_paths"]=gh[r["sha256"]]
        r["status"]="REVIEW" if r["flags"] else "SOURCE_LINK_FOUND_NEEDS_SCIENTIFIC_VALIDATION"
        print("CSV_AUDIT",json.dumps({"path":r["path"],"rows":r["rows"],"flags":r["flags"],"markers":r["markers"],"drive_match":bool(r["drive_repository_paths"] or r["drive_initial_paths"]),"metadata":[x["document"] for x in r["metadata_references"][:2]],"hash_refs":r["hash_references"][:2]},ensure_ascii=False),flush=True)
    for r in extras:print("DRIVE_ONLY_CSV",json.dumps({"path":r["path"],"rows":r["rows"],"flags":r["flags"],"archive":r["archive"]}),flush=True)
    summary={"git_files":len(records),"git_matched":sum(bool(r["drive_repository_paths"] or r["drive_initial_paths"]) for r in records),"git_zip_same_path":sum(r["repository_same_path_match"] for r in records),"git_flags":dict(collections.Counter(f for r in records for f in r["flags"])),"git_identical_content":len(gh),"initial_drive_csv":len(raw_manifest),"repository_drive_csv":len(archive),"drive_only_csv_entries":len(extras)}
    (REPORT/"audit.json").write_text(json.dumps({"summary":summary,"git":records,"drive_only":extras},indent=2,ensure_ascii=False))
    with (REPORT/"audit.csv").open("w",newline="",encoding="utf-8") as f:
        keys=["path","sha256","bytes","rows","columns","flags","markers","drive_repository_paths","drive_initial_paths","metadata_references","source_manifest_matches","git_identical_paths"]
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
        for r in records+extras:w.writerow({k:json.dumps(r[k],ensure_ascii=False) if isinstance(r.get(k),(list,dict)) else r.get(k,"") for k in keys})
    print("CSV_AUDIT_SUMMARY",json.dumps(summary),flush=True)
