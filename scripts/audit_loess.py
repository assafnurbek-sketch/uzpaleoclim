"""Audit user-supplied Zhou et al. (2025) data; no extrapolation or climate transfers.
Usage: python scripts/audit_loess.py RAW_FOLDER data/uzb_archaeological_sites.json OUTPUT
Dependencies: openpyxl, xlrd, Linux libarchive (RAR5).
"""
import csv, ctypes as C, ctypes.util, hashlib, json, math, re, struct, sys, unicodedata, zipfile
from pathlib import Path
from collections import Counter
import openpyxl, xlrd
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,rows):
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def norm(x):return unicodedata.normalize('NFKC',str(x or '')).strip()
def numeric(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def km(a,b):
    lat,lon=map(math.radians,a);lat2,lon2=map(math.radians,b)
    h=math.sin((lat2-lat)/2)**2+math.cos(lat)*math.cos(lat2)*math.sin((lon2-lon)/2)**2
    return 6371.0088*2*math.asin(math.sqrt(min(1,h)))
def archive(p):
    lib=C.CDLL(ctypes.util.find_library('archive'));P=C.c_void_p
    lib.archive_read_new.restype=P
    lib.archive_entry_pathname.restype=C.c_char_p
    lib.archive_read_data.restype=C.c_ssize_t
    a=P(lib.archive_read_new());assert lib.archive_read_support_format_all(a)==0
    assert lib.archive_read_open_filename(a,str(p).encode(),10240)==0
    e=P();out={}
    while True:
        rc=lib.archive_read_next_header(a,C.byref(e))
        if rc==1:break
        assert rc==0
        n=lib.archive_entry_pathname(e).decode();chunks=[]
        while True:
            buf=C.create_string_buffer(65536);k=lib.archive_read_data(a,buf,len(buf))
            if k==0:break
            if k<0:
                # The final directory entry has no data.
                assert not Path(n).suffix;break
            chunks.append(buf.raw[:k])
        out[Path(n).suffix]=b''.join(chunks)
    lib.archive_read_free(a);return out
def records(shp):
    assert struct.unpack_from('>i',shp,0)[0]==9994
    assert struct.unpack_from('>i',shp,24)[0]*2==len(shp)
    pos=100
    while pos<len(shp):
        num,n=struct.unpack_from('>ii',shp,pos);pos+=8
        rec=shp[pos:pos+n*2];assert len(rec)==n*2;pos+=n*2
        yield num,rec
    assert pos==len(shp)
def audit(raw,registry,out):
    out.mkdir(parents=True,exist_ok=True)
    paths=sorted(raw.iterdir());manifest=[dict(file=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in paths if p.is_file()]
    w=openpyxl.load_workbook(next(raw.glob('*.xlsx')),data_only=True)
    s=w.worksheets[0]
    for m in list(s.merged_cells.ranges):
        if m.min_row>=3:
            val=s.cell(m.min_row,m.min_col).value
            r1,r2,c1,c2=m.min_row,m.max_row,m.min_col,m.max_col;s.unmerge_cells(str(m))
            for row in s.iter_rows(min_row=r1,max_row=r2,min_col=c1,max_col=c2):
                for cell in row:cell.value=val
    summary=[];zone='Western (heading inferred from merged group)'
    for i,r in enumerate(list(s.values)[2:],3):
        if r[0]:zone=r[0]
        if i<=17:zone='中亚西部'
        assert numeric(r[3]) and numeric(r[4]) and -90<=r[3]<=90 and -180<=r[4]<=180
        lo,hi=r[6:8];high=3500 if norm(hi)=='3.5 Ma' else hi
        summary.append(dict(id=f'CHRON-{i}',row=i,zone=zone,region=r[1],name=r[2],lat=r[3],lon=r[4],elevation=r[5],age_min_raw=lo,age_max_raw=hi,age_min_ka=lo if numeric(lo) else None,age_max_ka=high if numeric(high) else None,OSL_pIRIR_count=r[8],radiocarbon_count=r[9],paleomag_count=r[10]))
    # No row-order matching. Source RAR point CRS and DBF field order independently tested.
    geo=archive(next(raw.glob('*.rar')));assert b'WGS_1984' in geo['.prj']
    d=geo['.dbf'];count=struct.unpack_from('<I',d,4)[0];h,size=struct.unpack_from('<HH',d,8)
    points=[]
    for i,(num,rec) in enumerate(records(geo['.shp'])):
        assert struct.unpack_from('<i',rec)[0]==1
        lon,lat=struct.unpack_from('<dd',rec,4)
        dd=d[h+i*size:h+(i+1)*size]
        assert dd[0:1]==b' ' and abs(float(dd[1:20])-lat)<1e-7 and abs(float(dd[20:39])-lon)<1e-7
        points.append(dict(gis_id=f'GIS-{num}',lat=lat,lon=lon))
    assert count==len(points)==(len(geo['.shx'])-100)//8
    for p in points:
        matches=[r['id'] for r in summary if km((p['lat'],p['lon']),(r['lat'],r['lon']))<.01]
        p['chronology_matches']='|'.join(matches)
        p['match_count']=len(matches)
    for r in summary:
        r['gis_matches']='|'.join(p['gis_id'] for p in points if r['id'] in p['chronology_matches'].split('|'))
    write(out/'chronology_inventory.csv',summary);write(out/'gis_inventory.csv',points)
    # Distribution polygon archive does not provide PRJ. Do not assign polygon membership.
    with zipfile.ZipFile(next(raw.glob('*.zip'))) as z:
        assert z.testzip() is None
        b=z.read(next(n for n in z.namelist() if n.endswith('.shp')))
        ix=z.read(next(n for n in z.namelist() if n.endswith('.shx')))
        rec=list(records(b));assert len(rec)==(len(ix)-100)//8
        polygon=dict(records=len(rec),bbox=struct.unpack_from('<4d',b,36),shape_type=struct.unpack_from('<i',b,32)[0],prj_present=any(n.endswith('.prj') for n in z.namelist()))
    # Strict simple age columns only; preserve ambiguous/range cells as raw strings.
    chron=[]
    for s in w.worksheets[1:]:
        seen={};headers={}
        for row in s.iter_rows(max_col=min(s.max_column,256)):
            for cell in row:
                if cell.value is not None:
                    seen.setdefault(cell.column,[]).append((cell.row,cell.value))
                    if cell.row<=4 and re.search(r'(?i)\bage\b|年代',norm(cell.value)):
                        headers.setdefault(cell.column,[]).append((cell.row,norm(cell.value)))
        for col,entries in headers.items():
            for row,label in entries:
                if not re.search(r'(?i)\bka\b|\bkyr\b|\byr\b|\ba BP\b|a\.B\.P|cal',label):continue
                vals=[v for j,v in seen[col] if j>row]
                simple=sum(numeric(v) or bool(re.fullmatch(r'\d+(?:\.\d+)?\s*±\s*\d+(?:\.\d+)?',norm(v))) for v in vals)
                chron.append(dict(sheet=s.title,column=col,header_row=row,header=label,nonempty=len(vals),simple_number_or_plusminus=simple,review_required=len(vals)-simple))
    write(out/'chronology_column_audit.csv',chron)
    # Detailed proxy sheets: preserve independent age axes; do not join disjoint column blocks.
    proxies=[];series=[];proxy_inventory=[];ka_age_depth=[]
    for p in sorted(raw.glob('*.xls')):
        book=xlrd.open_workbook(p,on_demand=True);t=book.sheet_by_index(0);name=None
        for i in range(2,t.nrows-1):
            row=t.row_values(i)
            if row[1]:name=row[1]
            proxy_inventory.append(dict(file=p.name,row=i+1,name=name,lat_raw=row[2],lon_raw=row[3],proxy_type=row[5],interpretation=row[6],age_min_raw=row[7],age_max_raw=row[8]))
        for s in book.sheets()[1:]:
            axes=[]
            for j in range(s.ncols):
                label=norm(s.cell_value(1,j))
                if re.search(r'(?i)\bage\b',label):
                    a=[s.cell_value(i,j) for i in range(2,s.nrows)]
                    n=[x for x in a if numeric(x)]
                    axes.append(dict(col=j+1,header=label,n=len(n),minimum=min(n) if n else None,maximum=max(n) if n else None,duplicate_numeric=len(n)-len(set(n)),non_numeric_nonblank=sum(x!='' and not numeric(x) for x in a)))
            proxies.append(dict(file=p.name,sheet=s.name,rows=s.nrows,cols=s.ncols,age_axes=axes))
            # Only manually inspected, co-located Karasu columns, plus clearly separate AQ16 blocks.
            if s.name=='KA':
                horizons=[]
                for i,r in enumerate(list(w['KA'].values)[1:],2):
                    age,err=map(float,norm(r[9]).split('±'))
                    horizons.append((r[2],age,err,i))
                assert all(b[0]>a[0] and b[1]>a[1] for a,b in zip(horizons,horizons[1:]))
                import bisect
                for i in range(2,s.nrows):
                    dep,pub=s.cell_value(i,0),s.cell_value(i,1)
                    if not numeric(dep) or not numeric(pub):continue
                    j=bisect.bisect_left([r[0] for r in horizons],dep)
                    lo=hi=interp=None
                    if j<len(horizons) and abs(dep-horizons[j][0])<1e-8:
                        lo=hi=horizons[j];interp=lo[1]
                    elif 0<j<len(horizons):
                        lo,hi=horizons[j-1:j+1]
                        f=(dep-lo[0])/(hi[0]-lo[0]);interp=lo[1]+f*(hi[1]-lo[1])
                    ka_age_depth.append(dict(row=i+1,depth_m=dep,published_age_ka=pub,lower_date_row=lo[3] if lo else None,upper_date_row=hi[3] if hi else None,lower_reported_error_ka=lo[2] if lo else None,upper_reported_error_ka=hi[2] if hi else None,linear_age_ka=round(interp,6) if interp is not None else None,difference_ka=round(pub-interp,6) if interp is not None else None,status='WITHIN_DATE_RANGE' if interp is not None else 'OUTSIDE_DATE_RANGE'))
            picks={'KA':[(1,j,1000) for j in [2,3,4,5,6,7,9,10,11,12]],'AQ16':[(0,1,1),(0,2,1),(4,5,1),(4,6,1)]}.get(s.name,[])
            for ac,vc,factor in picks:
                for i in range(2,s.nrows):
                    a,v=s.cell_value(i,ac),s.cell_value(i,vc)
                    if numeric(a) and numeric(v):
                        series.append(dict(profile=s.name,source_file=p.name,row=i+1,age_column=ac+1,value_column=vc+1,age_label=norm(s.cell_value(1,ac)),proxy_label=norm(s.cell_value(1,vc)),age_y_source_reference=a*factor,value=v,status='DESCRIPTIVE_SOURCE_AGE_REFERENCE_NOT_VERIFIED'))
    for p in points:
        p['proxy_matches']='|'.join(f"{r['file']}:{r['row']}:{r['name']}" for r in proxy_inventory
             if numeric(r['lat_raw']) and numeric(r['lon_raw']) and km((p['lat'],p['lon']),(r['lat_raw'],r['lon_raw']))<.01)
    write(out/'gis_inventory.csv',points)
    write(out/'proxy_inventory.csv',proxy_inventory);write(out/'candidate_proxy_series.csv',series)
    write(out/'karasu_age_depth.csv',ka_age_depth)
    sites=json.loads(registry.read_text());assert len(sites)==len({s['site_id'] for s in sites})==220
    distances=[]
    for s in sites:
        a=(float(s['lat']),float(s['lon']));assert -90<=a[0]<=90 and -180<=a[1]<=180
        nearest=sorted(((km(a,(p['lat'],p['lon'])),p) for p in points),key=lambda x:x[0])
        for rank,(dist,p) in enumerate(nearest,1):
            distances.append(dict(site_id=s['site_id'],site_name=s['name'],site_lat=a[0],site_lon=a[1],rank=rank,gis_id=p['gis_id'],gis_lat=p['lat'],gis_lon=p['lon'],distance_km=round(dist,3),chronology_matches=p['chronology_matches'],status='DISTANCE_ONLY_NOT_CLIMATE_TRANSFER'))
    write(out/'site_distances.csv',distances)
    result=dict(source_doi='10.12262/lsdc.17050.2452',paper_doi='10.11922/11-6035.csd.2025.0107.zh',files=manifest,chronology_rows=len(summary),gis_points=len(points),chronology_detail_sheets=len(w.worksheets)-1,proxy_detail_sheets=len(proxies),proxy_age_axes=proxies,summary_control_counts=[sum(r[k] for r in summary if numeric(r[k])) for k in ['OSL_pIRIR_count','radiocarbon_count','paleomag_count']],chronology_distinct_locations=len({(r['lat'],r['lon']) for r in summary}),gis_distinct_locations=len({(round(r['lat'],7),round(r['lon'],7)) for r in points}),chronology_rows_without_gis=sum(not r['gis_matches'] for r in summary),gis_points_without_chronology=sum(p['match_count']==0 for p in points),gis_points_multiple_matches=sum(p['match_count']>1 for p in points),gis_without_either_source=sum(not p['chronology_matches'] and not p['proxy_matches'] for p in points),karasu_bracketed=sum(r['status']=='WITHIN_DATE_RANGE' for r in ka_age_depth),karasu_outside=sum(r['status']=='OUTSIDE_DATE_RANGE' for r in ka_age_depth),polygon=polygon,sites=len(sites),distance_pairs=len(distances),nearest_within_50km=sum(r['rank']==1 and r['distance_km']<=50 for r in distances),nearest_within_100km=sum(r['rank']==1 and r['distance_km']<=100 for r in distances),candidate_values=len(series),registry_sha256=sha(registry))
    (out/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    return result
if __name__=='__main__':
    r=audit(*(Path(s) for s in sys.argv[1:])); print(json.dumps({k:v for k,v in r.items() if k not in ('files','proxy_age_axes')},ensure_ascii=False,indent=2))
