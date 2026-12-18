"""Inspect pinned research archives and stage supplements privately."""
import csv, json, zipfile, hashlib, io, re, time
from pathlib import Path
from urllib.request import urlopen, Request
from collections import Counter
import shutil
from scripts.age_review import audit

out=Path('supplement')
out.mkdir()
def dump(name,obj):
    (out/name).write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2))
def sha(b):
    return hashlib.sha256(b).hexdigest()
original=zipfile.ZipFile('snapshot.zip')
def read(name):
    return json.loads(original.read(name))
for name,h in read('checksums.json').items():
    assert sha(original.read(name))==h
print('GHCN initial audit', Counter(r.get('reason') for r in read('requests.json') if r['key'].startswith('ghcn')))
station=zipfile.ZipFile('station.zip')
stations={r['point_id'] for r in csv.DictReader(open('data/dem_integration/terrain_points.csv')) if r['kind']=='station'}
station_files={}
for name in station.namelist():
    if Path(name).stem in stations and name.endswith('.csv'):
        raw=station.read(name)
        sid=Path(name).stem
        if raw.splitlines()[0].split(b',')[0].strip(b'"')==sid.encode():
            station_files[sid]=sha(raw)
print('NOAA station rows verified by ID',len(station_files),'of',len(stations),station.namelist()[:5])
dump('ghcn.json',dict(verified=station_files,missing=sorted(stations-set(station_files))))
print('source files', [n for n in original.namelist() if n.endswith('.zip')])
print('112',read('archive112.json')['message'].get('title'),len(read('archive112.json')['message'].get('reference',[])))
dump('bibliography_only.json',read('archive112.json')['message'].get('reference',[]))
print('HaNi sizes',[(r['key'],r['size']) for r in read('fert.json')['files']][:8])
for name in original.namelist():
    if name.startswith('soil_'):
        print(name,[(l['name'],l['unit_measure'],[d['values']['mean'] for d in l['depths']]) for l in read(name)['properties']['layers']])
region={'Uzbekistan','Tajikistan','Kazakhstan','Kyrgyzstan','Turkmenistan'}
catalog={}
for epoch in ['Holocene','Pleistocene']:
    for f in read('gvp'+epoch+'_Volcanoes.json')['features']:
        p=f['properties']
        in_region=bool(region.intersection(re.split(r'\s*[,/;]\s*',p['Country'] or '')))
        if in_region or (34<=float(p['Latitude'])<=56 and 45<=float(p['Longitude'])<=90):
            key=str(p['Volcano_Number'])
            catalog[key]=dict(scope='CA5' if in_region else 'surrounding_bbox',epoch=epoch,
                              properties=p,events=[],activity='unclassified')
for f in read('gvpHolocene_Eruptions.json')['features']:
    p=f['properties']
    k=str(p['Volcano_Number'])
    if k in catalog: catalog[k]['events'].append(p)
dump('volcanoes.json',catalog)
print('GVP',[(v['scope'],v['properties']['Volcano_Name'],v['epoch'],len(v['events'])) for v in catalog.values()])
print('GVP events',sum(len(v['events']) for v in catalog.values()))
audit()
shutil.move('age_review.json',out/'age_review.json')
from scripts.age_review import anchors, read_depths, compare
with zipfile.ZipFile(io.BytesIO(original.read('kesang-raw.zip'))) as z:
    text=z.read('kesang2016ks08-2elem-noaa.txt').decode('utf-8-sig')
    print('Kesang fields',[l for l in text.splitlines() if l and not l.startswith('#')][:2])
    d=read_depths(text)
    if d:
        a,h=anchors(Path('data/kesang2016ks08-2-hiso-noaa.txt').read_text())
        parts=compare(a,h,d,divisor=2,draws=200)
        print('KS08-2 depth-only candidates: independent zero alignment pending',len(d),sum(len(p.get('depth_mm',[])) for p in parts))
        dump('KS08-2_unverified_depth_origin.json',dict(status='HOLD_DEPTH_ORIGIN_AND_HIATUS_REVIEW',segments=parts))
urls={
'uz_salinity.zip':'https://data.mel.cgiar.org/api/access/dataset/:persistentId/?persistentId=hdl:20.500.11766.1/FK2/T18H7O',
'uz_salinity.json':'https://data.mel.cgiar.org/api/datasets/:persistentId/?persistentId=hdl:20.500.11766.1/FK2/T18H7O',
'hani1860.txt':'https://doi.pangaea.de/10.1594/PANGAEA.942069?format=textfile',
'loess_meta.json':'https://api.crossref.org/works/10.12262/lsdc.17050.2452',
'history1938.pdf':'https://ageconsearch.umn.edu/record/339163/files/CottonSovietUnion1938.pdf',
'khorezm.pdf':'https://www.zef.de/fileadmin/webfiles/downloads/zefc_ecology_development/eds_82_devkota-wasti_text.pdf',
'crop_salt.html':'https://www.fao.org/4/Y4263E/y4263e0e.htm',
'faostat.zip':'https://bulks-faostat.fao.org/production/Fertilizers_by_Nutrient_E_All_Data_(Normalized).zip',
'fertilizer.csv':'https://ourworldindata.org/grapher/nitrogen-fertilizer-application-per-hectare-of-cropland.csv',
'archive112.xml':'https://api.elsevier.com/content/article/doi/10.1016/j.earscirev.2026.105754',
'112meta.json':'https://api.openalex.org/works/https://doi.org/10.1016/j.earscirev.2026.105754',
'ecFolders.json':'https://data.mendeley.com/public-api/datasets/v9mgbmtnf2/folders?version=1',
}
for r in read('requests.json'):
    if r['key'] in ('flood6.json','flood12.json'): urls[r['key']]=r['url']
ledger=[]
def obtain(name,url):
    record=dict(name=name,url=url)
    ledger.append(record)
    try:
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0 UzPaC scientific research'}),timeout=18) as f:
            data=f.read(45000001)
            if not f.url.startswith('https://') or not 0<len(data)<=45000000: raise ValueError('size or redirect')
        if name.endswith('.json'):
            j=json.loads(data)
            if name.startswith('flood'): record['nonnull']=sum(x is not None for x in j['daily']['river_discharge'])
            if name=='ecFolders.json': print('ecFolders',str(j)[:350])
        elif name.endswith('.zip'):
            z=zipfile.ZipFile(io.BytesIO(data))
            print(name,z.namelist()[:6])
        elif name.endswith('.pdf') and not data.startswith(b'%PDF'): raise ValueError('pdf')
        elif not name.endswith('.html') and b'<html' in data[:1000].lower(): raise ValueError('html')
        if name.endswith('.csv') and b',' not in data[:500]: raise ValueError('csv')
        (out/name).write_bytes(data)
        record.update(sha256=sha(data),size=len(data))
        if name=='hani1860.txt': print('HaNi links',data.decode(errors='replace')[-560:])
    except Exception as e: record['reason']=str(e)[:95]
    print(name,record.get('size'),record.get('reason'),record.get('nonnull'))
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(4) as pool:
    list(pool.map(lambda p: obtain(*p),urls.items()))
dump('requests.json',ledger)
dump('checksums.json',{p.name:sha(p.read_bytes()) for p in sorted(out.iterdir())})
shutil.make_archive('research_bundle','zip',out)
