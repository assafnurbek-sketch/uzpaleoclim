"""Descriptive co-occurrence and blocked proxy prediction, without causal attribution."""
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
import json

out=Path('reports/research')
x=pd.read_csv(out/'time_series.csv')
x['century_start']=100*np.floor((x.year_astronomical-1)/100)+1
# One core from each archive. Never use F11 isotope data to predict its own drought index.
features=['f2','Guliya GP','Solar']
target='F11'
z=x[x.source.isin(features+[target])].pivot_table(index='century_start',columns='source',values='value',aggfunc='median').dropna().sort_index()
assert len(z)>25
pred=[]
for i in range(15,len(z)):
    train=z.iloc[:i-1]
    test=z.iloc[i:i+1]
    model=make_pipeline(StandardScaler(),Ridge(alpha=1))
    value=model.fit(train[features],train[target]).predict(test[features])[0]
    pred.append([z.index[i],z.iloc[i][target],value,train[target].mean(),train[target].iloc[-1]])
a=pd.DataFrame(pred,columns=['start','observed_index','estimate','mean','persistence'])
a.to_csv(out/'blocked.csv',index=False)
metrics={k:float(np.sqrt(((a[k]-a.observed_index)**2).mean())) for k in ['estimate','mean','persistence']}
print(len(a),metrics)
# Broad centuries only, preserving original labels and source row numbers.
sites=pd.read_csv(out/'sites.csv').set_index('site_id')
spans={1:(201,400),2:(-299,1200),4:(-699,1300),5:(-399,1200),9:(101,400),10:(401,800),11:(601,800),15:(201,800),17:(601,1200),22:(101,800)}
events=[]
for key,(lo,hi) in spans.items():
    sid=f'uzpac_site_{key:03d}'
    s=sites.loc[sid]
    assert pd.notna(s.source_page)
    for source in [target,'EVA global cosine weighted','Solar','Guliya GP','f2']:
        r=x[x.source.eq(source) & x.year_astronomical.between(lo,hi)]
        events.append([sid,s.official_name,s.source_page,s.period_text,lo,hi,source,len(r),r.value.median() if len(r) else None])
pd.DataFrame(events,columns=['site_id','name','page','source_period','start_astro','end_astro','source','observations','published_series_median']).to_csv(out/'overlap.csv',index=False)
