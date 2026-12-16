"""One-to-one paired evidence only. Published BP ages define the API filter."""
import csv
import gzip
import hashlib
from collections import defaultdict
from statistics import median

def screen(root, records):
    path=root/'data/external_sources/tonnelnaya2016/tonnelnaya_depth_crosswalk.csv.gz'
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if digest!='ed4b677f90eed5f352f5ccfc807ccc633cdd647fbaa275f2411cfdafb600e58e':
        raise ValueError('TON crosswalk checksum mismatch')
    index={}
    for r in records:
        if r['core_id'] in ('TON-1','TON-2'):
            key=(r['core_id'],r['depth_mm'],r['age_calBP'],r['proxy_id'])
            if key in index:
                raise ValueError('Ambiguous TON isotope key')
            index[key]=r
    series=defaultdict(list)
    with gzip.open(path,'rt') as stream:
        for x in csv.DictReader(stream):
            if x['chronology_screened_candidate']!='True':
                continue
            core=x['core']
            key=(core,float(x['depth_mm']),float(x['isotope_age_calBP']))
            c=index.get((*key,'SPELEOTHEM_DELTA13C'))
            o=index.get((*key,'SPELEOTHEM_DELTA18O'))
            if not c or not o:
                continue
            if c['measurement_value']!=float(x['d13CcarbVPDB']) or float(x['age_delta_years'])!=0:
                raise ValueError('TON source disagreement')
            series[core].append(dict(depth_mm=key[1],calBP=key[2],year_astronomical=1950-key[2],
                d18O=o['measurement_value'],d13C=c['measurement_value'],Sr_Ca=float(x['Sr/Ca']),S_Ca=float(x['S/Ca']),
                age_low=c['age_depth_ensemble_95ci_lower_calBP'],age_high=c['age_depth_ensemble_95ci_upper_calBP'],
                source_line=int(x['element_source_line'])))
    result={}
    for core,rows in series.items():
        stats={}
        for field in ('d18O','d13C','Sr_Ca','S_Ca'):
            values=[x[field] for x in rows]
            mid=median(values)
            stats[field]=dict(median=mid,mad=median(abs(v-mid) for v in values))
        result[core]=dict(n=len(rows),summary=stats,rows=rows)
    return dict(status='EXPLORATORY' if result else 'NO_PAIRED_OBSERVATIONS',
        source_doi='10.25921/73x9-kn53',crosswalk_sha256=digest,cores=result,
        units='Isotopes in per mille VPDB. Trace ratios as published. Age bounds in cal BP (conditional 95% model interval).',
        note='Published ages select the period. Core medians and median absolute deviations are descriptive. No event attribution or climate conversion.')
