"""One-off research snapshot. No ERA5 requests, no runtime writes."""
import csv, json, hashlib, zipfile, shutil, datetime, re, time
from pathlib import Path
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor
from scripts.verify_acquired_sources import verify
from uzpac.science.solar_tsi import load_solar_tsi_records

out=Path('enrichment')
out.mkdir(exist_ok=False)
def dump(name,obj):
    (out/name).write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2))
def sha(b):
    return hashlib.sha256(b).hexdigest()
def get(item):
    key,url=item
    row=dict(key=key,url=url,utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    try:
        req=Request(url,headers={'User-Agent':'UzPaC-Research/1.0 (academic data audit)'})
        with urlopen(req,timeout=30) as f:
            if not f.url.startswith('https://'): raise ValueError('redirect')
            data=f.read(80000001)
            if not data or len(data)>80000000: raise ValueError('empty or >80MB')
            if f.headers.get('Content-Length') and len(data)!=int(f.headers['Content-Length']): raise ValueError('short')
        if key.endswith('.json'):
            j=json.loads(data)
            if key.startswith('gvp') and not j.get('features'): raise ValueError('no features')
            if key.startswith('flood'):
                d=j['daily']['river_discharge']
                row['nonnull']=sum(x is not None for x in d)
                if len(d)!=4749 or j['daily']['time'][0]!='1984-01-01': raise ValueError('period')
            if key.startswith('soil') and not j.get('properties',{}).get('layers'): raise ValueError('no soil')
        elif key.endswith('.zip'):
            import io
            if not zipfile.is_zipfile(io.BytesIO(data)): raise ValueError('zip')
        elif key.endswith('.nc'):
            if not data.startswith((b'CDF',b'\x89HDF')): raise ValueError('netcdf')
        elif key.startswith('ghcn'):
            if not data.startswith(key[5:16].encode()+b','): raise ValueError('station id')
        elif key.endswith('.html'):
            row['metadata_only']=True
        elif b'<html' in data[:1000].lower() or b'<!doctype' in data[:1000].lower(): raise ValueError('html')
        (out/key).write_bytes(data)
        row.update(bytes=len(data),sha256=sha(data),status='staged')
    except Exception as e:
        row.update(status='unavailable',reason=str(e)[:120])
    return row

stage=Path('data/external_sources/staging_2026-12-17')
print('verified',verify(stage),flush=True)
files=json.loads((stage/'source_acquisition_manifest.json').read_text())['sources']
for z in stage.glob('*-raw.zip'): shutil.copy(z,out/z.name)
shutil.copy(stage/'source_acquisition_manifest.json',out)
for p in Path('data').glob('tonnelnaya2016*noaa.txt'): shutil.copy(p,out)
for p in Path('data/external_sources/loess2025').rglob('*.zip'): shutil.copy(p,out/p.name)
solar='https://www.ncei.noaa.gov/pub/data/paleo/climate_forcing/solar_variability/'
jobs={n:solar+n for n in ['steinhilber2012-noaa.txt','steinhilber2009tsi.txt','lean2000_irradiance.txt','bard_irradiance.txt','solanki2004-ssn.txt','usoskin2014solar.txt']}
jobs.update({'silso.csv':'https://www.sidc.be/SILSO/DATA/SN_y_tot_V2.0.csv',
'archive112.json':'https://api.crossref.org/works/10.1016/j.earscirev.2026.105754',
'loess.json':'https://api.datacite.org/dois/10.12262/lsdc.17050.2452',
'vmq.html':'https://www.lex.uz/acts/-4543266?ONDATE=13.05.2026+00',
'ec.json':'https://data.mendeley.com/public-api/datasets/v9mgbmtnf2/files?folder_id=root&version=1',
'fert.json':'https://zenodo.org/api/records/21364978',
'faostat.zip':'https://bulks-faostat.fao.org/production/Fertilizers_by_Nutrient_E_All_Data_(Normalized).zip',
'eva.nc':'https://arggit.usask.ca/cj/eva-data-hub/-/raw/main/data/eVolv2k_v3_EVA_AOD_-500_1900_1.nc',
'fao56.html':'https://www.fao.org/4/x0490e/x0490e00.htm',
'ET_flux.json':'https://zenodo.org/api/records?q=Uzbekistan%20lysimeter&size=10',
'archive112_data.json':'https://api.datacite.org/dois?query=10.1016%2Fj.earscirev.2026.105754',
'sonkol908451.txt':next(x['source_url'] for x in files if '908451' in x['filename'])})
for name in ['Holocene_Volcanoes','Pleistocene_Volcanoes','Holocene_Eruptions']:
    jobs['gvp'+name+'.json']='https://webservices.volcano.si.edu/geoserver/GVP-VOTW/wfs?service=WFS&version=1.0.0&request=GetFeature&typeName=GVP-VOTW:Smithsonian_VOTW_'+name+'&outputFormat=application%2Fjson'
points=list(csv.DictReader(open('data/dem_integration/terrain_points.csv')))
stations=sorted({p['point_id'] for p in points if p['kind']=='station'})
assert len(stations)==93
for sid in stations:
    jobs['ghcn_'+sid+'.csv']='https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/'+sid+'.csv'
with ThreadPoolExecutor(5) as pool:
    ledger=list(pool.map(get,jobs.items()))
for row in ledger:
    if not row['key'].startswith('ghcn') or row['status']!='staged': print(row['key'],row.get('bytes'),row.get('reason'),flush=True)
print('NOAA',sum(r['key'].startswith('ghcn') and r['status']=='staged' for r in ledger),flush=True)
for i,r in enumerate(json.loads(Path('data/external_sources/glofas_archive_audit_manifest.json').read_text())['records']):
    c=r['requested_coordinates']
    item=get((f'flood{i}.json',f"https://flood-api.open-meteo.com/v1/flood?latitude={c['lat']}&longitude={c['lon']}&daily=river_discharge&start_date=1984-01-01&end_date=1996-12-31"))
    ledger.append(item)
    if '429' in item.get('reason',''): break
    time.sleep(1)
for p in [x for x in points if x['kind']=='site'][:2]:
    url=f"https://rest.isric.org/soilgrids/v2.0/properties/query?lon={p['longitude']}&lat={p['latitude']}&property=clay&property=sand&property=soc&depth=0-5cm&depth=5-15cm&depth=15-30cm&value=mean"
    item=get(('soil_'+p['point_id']+'.json',url))
    ledger.append(item)
    if item['status']!='staged': break
    time.sleep(13)
dump('requests.json',ledger)
print('last',[(r['key'],r.get('nonnull'),r.get('reason')) for r in ledger if r['key'].startswith(('soil','flood'))])
tsi=out/'steinhilber2012-noaa.txt'
if tsi.exists():
    rows=load_solar_tsi_records(tsi)
    print('TSI',len(rows),rows==load_solar_tsi_records())
    if rows==load_solar_tsi_records(): dump('solar_input.json',rows)
for p in out.glob('gvp*json'):
    f=json.loads(p.read_bytes())['features']
    print(p.name,len(f),list(f[0]['properties']))
    print(str(f[0])[:700])
for name in ['ec.json','archive112_data.json','fert.json','ET_flux.json']:
    if (out/name).exists(): print(name,(out/name).read_text()[:400])
dump('checksums.json',{p.name:sha(p.read_bytes()) for p in sorted(out.iterdir())})
shutil.make_archive('research_bundle','zip',out)
