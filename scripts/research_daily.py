"""Reproduce the daily station/grid screen with local, resumable raw caches."""
from pathlib import Path
import json, csv, subprocess, hashlib, sys, math
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from scripts.validate_ghcnd_era5_220_sites import (parse_station_csv,calculate_metrics,select_assignments,parse_inventory,parse_sites,write_csv,ERA5_API,NOAA_BASE)
root=Path(sys.argv[1])
out=Path('reports/research')
out.mkdir(parents=True,exist_ok=True)
registry=Path('data/uzb_archaeological_sites.json')
sites=parse_sites(registry)
start,end=date(1950,1,1),date(2025,12,31)
days=(end-start).days+1
variables=dict(TMAX='temperature_2m_max',TMIN='temperature_2m_min',PRCP='precipitation_sum')
def fetch(pair):
    path,url=pair
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists() and '--offline' not in sys.argv:
        temp=path.with_suffix('.part')
        if not subprocess.run(['curl','-fsSL','--max-time','55',url,'-o',str(temp)]).returncode:
            temp.replace(path)
def grid(batch):
    coords='&'.join(k+'='+','.join(str(s[v]) for s in batch) for k,v in [('latitude','lat'),('longitude','lon')])
    url=f'{ERA5_API}?{coords}&start_date={start}&end_date={end}&daily='+','.join(variables.values())+'&models=era5&timezone=UTC'
    return root/'grids'/(hashlib.sha256(url.encode()).hexdigest()+'.json'),url
batches=[sites[i:i+5] for i in range(0,len(sites),5)]
with ThreadPoolExecutor(3) as pool:
    list(pool.map(fetch,map(grid,batches)))
inventory=root/'inventory'
if not inventory.exists():
    fetch((inventory,'https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-inventory.txt'))
stations={k:v for k,v in parse_inventory(inventory).items() if 30<v["latitude"]<50 and 45<v["longitude"]<85}
assert all(34<x["lat"]<47 and 50<x["lon"]<78 for x in sites)
assign=select_assignments(sites,stations,start,end)
ids=sorted({r['station_id'] for r in assign if r['station_id']})
sources=[(root/'stations'/(s+'.csv'),NOAA_BASE+'/csv/by_station/'+s+'.csv') for s in ids]
with ThreadPoolExecutor(4) as pool:
    list(pool.map(fetch,sources))
obs={}
for s,(p,url) in zip(ids,sources):
    if p.exists():
        rows,audit=parse_station_csv(p.read_bytes(),s,start,end)
        for r in rows:
            obs.setdefault((s,r['element']),{})[r['date']]=r['value']
records={r['site_id']:[] for r in sites}
for a in assign:records[a['site_id']].append(a)
for batch in batches:
    path,url=grid(batch)
    data=json.loads(path.read_bytes()) if path.exists() else [None]*len(batch)
    if not path.exists():
        coords=[{k:s[k] for k in ('site_id','lat','lon')} for s in batch]
        token=hashlib.sha256(json.dumps(coords,sort_keys=True).encode()).hexdigest()[:12]
        for old in sorted((root/'old').glob('*/raw/era5_batches/batch_*_'+token+'_*.json')):
            sources.append((old,'https://github.com/assafnurbek-sketch/uzpaleoclim/actions/runs/49765027061/artifacts/16993981345'))
            for i,chunk in enumerate(json.loads(old.read_bytes())):
                if data[i] is None:
                    data[i]=chunk
                else:
                    assert data[i]['daily_units']==chunk['daily_units'] and data[i]['latitude']==chunk['latitude'] and data[i]['longitude']==chunk['longitude']
                    for key,v in chunk['daily'].items():
                        data[i]['daily'][key].extend(v)
    for site,g in zip(batch,data,strict=True):
        if g:
            assert abs(g['latitude']-site['lat'])<0.3 and abs(g['longitude']-site['lon'])<0.3
            dates=g['daily']['time']
            assert (not path.exists() or len(dates)==days) and dates[0]>=str(start) and dates[-1]<=str(end) and all(x<y for x,y in zip(dates,dates[1:]))
        for a in records[site['site_id']]:
            e=a['element']
            series=obs.get((a['station_id'],e),{})
            pairs=[]
            if g:
                assert g['daily_units'][variables[e]]==('mm' if e=='PRCP' else '°C')
                pairs=[(v,series[t]) for t,v in zip(dates,g['daily'][variables[e]],strict=True) if t in series and v is not None and math.isfinite(v)]
            a.update(grid_start=dates[0] if g else '',grid_end=dates[-1] if g else '',station_days=len(series),grid_days=len(dates) if g else 0,coverage_pct=round(100*len(pairs)/days,3),**calculate_metrics(pairs))
write_csv(out/'daily.csv',assign)
sources+=list(map(grid,batches))+[(inventory,'https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-inventory.txt')]
write_csv(out/'inputs.csv',[dict(file=p.name,url=u,sha256=hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else '') for p,u in sources])
