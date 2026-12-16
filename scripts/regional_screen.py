"""Reproducible regional diagnostics. Run from repository root as a module."""
from pathlib import Path
from io import StringIO
from zipfile import ZipFile
import hashlib,json,sys
import pandas as pd
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.model_selection import LeaveOneGroupOut
from scipy.io import netcdf_file
from scripts.verify_acquired_sources import verify
from scripts.audit_ghcnd_220_site_inventory import haversine_km

base=Path('data/external_sources/staging_2026-12-17')
out=Path('reports/research')
out.mkdir(exist_ok=True,parents=True)
report={'archives':verify(base)}
raw={}
for file in base.glob('*-raw.zip'):
    with ZipFile(file) as z:
        for name in z.namelist():
            if name.endswith('.txt'):
                raw[name]=z.read(name).decode('utf-8-sig',errors='replace')
def read(name):
    if isinstance(name,int):
        return pd.read_csv(StringIO(raw[f'PANGAEA-{name}.txt'].split('*/',1)[1]),sep='\t')
    return pd.read_csv(StringIO(raw[name+'.txt']),comment='#',sep=r'\s+',na_values=['-9999','-9999.0'])
geo,clim,pollen=[read(i).set_index('Event').sort_index() for i in [981858,981859,981860]]
assert geo.index.equals(clim.index) and geo.index.equals(pollen.index)
X=pollen.to_numpy(float)
assert np.isfinite(X).all() and X.min()>=0 and X.sum(axis=1).min()>0
X=np.sqrt(X/X.sum(axis=1,keepdims=True))
cv=geo[['Area']].copy()
report['TUSDB']={}
for key in ['MAAT [°C]','MAP [mm]','Aridity index']:
    y=clim[key].to_numpy(float)
    pred,baseline=np.zeros(len(y)),np.zeros(len(y))
    for train,test in LeaveOneGroupOut().split(X,y,geo.Area):
        pred[test]=Ridge(alpha=1).fit(X[train],y[train]).predict(X[test])
        baseline[test]=np.mean(y[train])
    cv[key]=y
    cv[key+' held-out']=pred
    cv[key+' baseline']=baseline
    rmse=lambda v:float(np.sqrt(np.mean((v-y)**2)))
    report['TUSDB'][key]=dict(n=len(y),areas=geo.Area.nunique(),rmse=rmse(pred),baseline=rmse(baseline),skill=1-(rmse(pred)/rmse(baseline))**2)
cv.to_csv(out/'modern_cv.csv')
for name,left,right in [('Kesang','kesang2016ks08-2iso-noaa','kesang2016ks08-2elem-noaa'),('F11','tan2024-f11_iso','tan2024-f11_trace'),('Uluu','uluu-too2017iso-noaa','uluu-too2017s-ca-noaa')]:
    a,b=read(left),read(right)
    d=a.columns[0]
    both=a.drop_duplicates(d,keep=False).merge(b.drop_duplicates(d,keep=False),on=d,validate='1:1')
    report[name]=dict(isotope=len(a),trace=len(b),unique_exact_depth=len(both))
    if name!='Kesang':
        k=a.columns[1]
        report[name]['same_age']=int((both[k+'_x']==both[k+'_y']).sum())
    both.to_csv(out/(name+'.csv'),index=False)
series=[]
def add(name,data,axis,factor,value):
    bp=pd.to_numeric(data[axis],errors='raise')*factor
    v=pd.to_numeric(data[value],errors='raise')
    ok=bp.notna() & v.notna()
    rows=pd.DataFrame(dict(source=name,field=value,year_astronomical=(1950-bp[ok]).round(6),value=v[ok]))
    series.append(rows)
    report[name+' '+value]=[len(rows),float(rows.year_astronomical.min()),float(rows.year_astronomical.max())]
for key in ['MAAT [°C]','Aridity index','MAF [°C]','Precip mean [mm]']:
    add('Fazilman 987391',read(987391),'Cal age [ka BP]',1000,key)
for i in [987373,987389,987390,987391,987392,987393]:
    a=read(i)
    report[str(i)]=dict(rows=len(a),distinct_depths=a.iloc[:,1].nunique(),age_missing=int(a.iloc[:,2].isna().sum()))
for i in [834958,834959,834960]:
    a=read(i)
    add('Son Kol '+str(i),a,'Age [ka BP]',1000,a.columns[2])
for core in ['GP','GS2','GS3','GScomp']:
    a=read('guliya2022_100yavgs_d18O_dex-'+core)
    add('Guliya '+core,a,next(k for k in a if 'age' in k),1000,next(k for k in a if 'd18O' in k))
add('Solar',read('steinhilber2012-noaa'),'age_calBP',1,'TSI')
add('F11',read('tan2024-f11_drought'),'age',1,'drought_index')
for core in ['f11','f2']:
    add(core,read('tan2024-'+core+'_iso'),'age',1,'d18O')
for name in sorted(raw):
    if name.startswith('Asi-KYRG'):
        a=read(name[:-4])
        a['bp']=1950-a.iloc[:,0]
        add(name,a,'bp',1,a.columns[1])
eva=Path(sys.argv[1])
report['EVA_SHA256']=hashlib.sha256(eva.read_bytes()).hexdigest()
with netcdf_file(eva,mmap=False) as ds:
    time,lat,aod=[ds.variables[k].data for k in ('time','lat','aod550')]
    assert aod.shape==(28812,96) and np.allclose(time,-500+np.arange(len(time))/12,atol=.001) and np.isfinite(aod).all()
    annual=np.average(aod,axis=1,weights=np.cos(np.deg2rad(lat))).reshape(-1,12).mean(1)
    add('EVA global cosine weighted',pd.DataFrame(dict(bp=1950-np.arange(-500,1901),aod550=annual)),'bp',1,'aod550')
pd.concat(series).to_csv(out/'time_series.csv',index=False)
sites=json.load(open('data/uzb_archaeological_sites.json'))
assert len(set(s['site_id'] for s in sites))==len(sites)==220
points={'TON':(38.4,67.23),'Kesang':(42.8667,81.75),'Talisman':(40.39,72.35),'Uluu':(40.383,72.35)}
rows=[]
for s in sites:
    occ=s.get('occupation_chronology') or {}
    rows.append({**{k:s.get(k) for k in ('site_id','name','lat','lon','region_id','classification_status')},'chronology':occ.get('status'),'phases':len(occ.get('phases',[])),**{k+'_km':round(haversine_km(s['lat'],s['lon'],*p),2) for k,p in points.items()}})
frame=pd.DataFrame(rows)
frame.to_csv(out/'sites.csv',index=False)
frame.query("classification_status=='verified'").groupby('region_id').agg(sites=('site_id','size'),median_TON_km=('TON_km','median')).to_csv(out/'regions.csv')
(out/'results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
heritage=json.loads(Path('data/official_heritage_register/site_enrichment.json').read_text())
official=pd.DataFrame(heritage['records'])
official['site_id']=official.site_id.map(lambda n:f'uzpac_site_{n:03d}')
linked=frame.merge(official,on='site_id',how='left',validate='one_to_one')
assert (linked.name==linked.site_name_in_uzpac).sum()==len(official)
linked.to_csv(out/'sites.csv',index=False)
