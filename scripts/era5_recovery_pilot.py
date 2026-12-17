"""Five-site ERA5 pilot; no changes to the canonical registry or legacy results."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
from email.utils import parsedate_to_datetime

API = "https://archive-api.open-meteo.com/v1/archive"
IDS = [f"uzpac_site_{i:03d}" for i in range(21, 26)]
START, END = date(1950,1,1), date(2025,12,31)
UNITS = dict(temperature_2m_mean="°C", temperature_2m_max="°C", temperature_2m_min="°C",
             precipitation_sum="mm", relative_humidity_2m_mean="%", wind_speed_10m_mean="m/s",
             shortwave_radiation_sum="MJ/m²", surface_pressure_mean="hPa", dew_point_2m_mean="°C",
             soil_temperature_0_to_7cm_mean="°C", soil_moisture_0_to_7cm_mean="m³/m³", snow_depth_mean="m")
EXPECTED = (END-START).days+1
def sha(data): return hashlib.sha256(data).hexdigest()
def dates(lo,hi): return [(lo+timedelta(days=i)).isoformat() for i in range((hi-lo).days+1)]
def chunks():
    for y in range(1950,2026,10):
        yield date(y,1,1),date(min(y+9,2025),12,31)
def select_sites(path):
    rows = json.loads(path.read_text())
    result = {}
    for r in rows:
        if r["site_id"] in IDS:
            if r["site_id"] in result: raise ValueError("duplicate site")
            lat,lon = float(r["lat"]),float(r["lon"])
            if not (34<lat<47 and 50<lon<78): raise ValueError("invalid coordinate")
            result[r["site_id"]] = dict(site_id=r["site_id"],name=r["name"],lat=lat,lon=lon)
    if set(result)!=set(IDS): raise ValueError("pilot IDs missing")
    return [result[i] for i in IDS]
def request_url(site,lo,hi):
    return API+"?"+urlencode(dict(latitude=site["lat"],longitude=site["lon"],start_date=str(lo),end_date=str(hi),
        models="era5",timezone="UTC",daily=",".join(UNITS),wind_speed_unit="ms"))
def validate(raw,site,lo,hi):
    g=json.loads(raw)
    if g.get("error") or g.get("utc_offset_seconds")!=0: raise ValueError("error or non-UTC response")
    if abs(g["latitude"]-site["lat"])>.3 or abs(g["longitude"]-site["lon"])>.3: raise ValueError("grid coordinate mismatch")
    d=g["daily"]
    if d["time"]!=dates(lo,hi): raise ValueError("date gap, duplicates, or wrong dates")
    for k,u in UNITS.items():
        if g["daily_units"].get(k)!=u or len(d[k])!=len(d["time"]): raise ValueError("unit or length mismatch: "+k)
        if any(v is not None and (isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v)) for v in d[k]):
            raise ValueError("invalid numeric value: "+k)
    for i in range(len(d["time"])):
        lo_t,mean,hi_t=(d[k][i] for k in ("temperature_2m_min","temperature_2m_mean","temperature_2m_max"))
        if lo_t is not None and hi_t is not None and lo_t>hi_t: raise ValueError("Tmin > Tmax")
        if None not in (lo_t,mean,hi_t) and not lo_t<=mean<=hi_t: raise ValueError("mean outside daily extremes")
        for k in ("precipitation_sum","wind_speed_10m_mean","shortwave_radiation_sum","snow_depth_mean"):
            if d[k][i] is not None and d[k][i]<0: raise ValueError("negative "+k)
        for k,upper in (("relative_humidity_2m_mean",100),("soil_moisture_0_to_7cm_mean",1)):
            if d[k][i] is not None and not 0<=d[k][i]<=upper: raise ValueError("out of range "+k)
        if d["surface_pressure_mean"][i] is not None and d["surface_pressure_mean"][i]<=0: raise ValueError("invalid pressure")
    return g
def retry_seconds(error, attempt):
    delay=error.headers.get("Retry-After","") if error.headers else ""
    minimum=(60 if error.code==429 else 5)*2**attempt
    if delay.isdigit(): return max(minimum,int(delay))
    if delay:
        try:
            return max(minimum,math.ceil((parsedate_to_datetime(delay)-datetime.now(timezone.utc)).total_seconds()))
        except (ValueError,TypeError,OverflowError):
            pass
    return minimum
def acquire(site,lo,hi,root,offline=False):
    url=request_url(site,lo,hi)
    key=sha(url.encode())
    p=root/"raw"/f"{site['site_id']}_{lo}_{hi}_{key[:12]}.json"
    m=p.with_suffix(".meta.json")
    if p.exists() and m.exists():
        raw=p.read_bytes()
        meta=json.loads(m.read_text())
        if meta["sha256"]!=sha(raw) or meta["url"]!=url: raise ValueError("cache integrity mismatch")
        return validate(raw,site,lo,hi),meta
    if offline: raise FileNotFoundError(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    for attempt in range(4):
        try:
            with urlopen(Request(url,headers={"User-Agent":"UzPaC research pilot"}),timeout=100) as response:
                raw=response.read()
            g=validate(raw,site,lo,hi)
            meta=dict(site_id=site["site_id"],start=str(lo),end=str(hi),url=url,sha256=sha(raw),
                      requested_model="era5",retrieved_utc=datetime.now(timezone.utc).isoformat(),
                      requested_lat=site["lat"],requested_lon=site["lon"],grid_lat=g["latitude"],grid_lon=g["longitude"],
                      provider_elevation=g.get("elevation"),file=p.name,bytes=len(raw))
            tmp=p.with_suffix(".part");tmp.write_bytes(raw);tmp.replace(p)
            tmp=m.with_suffix(".part");tmp.write_text(json.dumps(meta,indent=2));tmp.replace(m)
            # Pace only network acquisitions, never cached blocks.
            time.sleep(20)
            return g,meta
        except HTTPError as e:
            if e.code not in (429,500,502,503,504) or attempt==3: raise
            seconds=retry_seconds(e,attempt)
            # Do not retry if the provider requests a longer cooldown.
            if seconds>240: raise
            print(f"Retry {site['site_id']} {lo}: HTTP {e.code}, wait {seconds}s",flush=True)
            time.sleep(seconds)
        except (URLError,TimeoutError) as e:
            if attempt==3: raise
            time.sleep(5*2**attempt)
def run(registry,root,offline=False):
    sites=select_sites(registry);root.mkdir(parents=True,exist_ok=True)
    manifest=[]; summary=[]; errors=[]; provider_limited=False
    for site in sites:
        accum={k:[] for k in ("time",*UNITS)}
        coords=set()
        for lo,hi in chunks():
            try:
                g,m=acquire(site,lo,hi,root,offline or provider_limited)
                coords.add((g["latitude"],g["longitude"],g.get("elevation")))
                manifest.append(m)
                for k in accum: accum[k].extend(g["daily"][k])
                print(site["site_id"],lo,hi,"OK",flush=True)
            except Exception as e:
                message=("Deferred: provider rate limit; block not cached" if provider_limited and isinstance(e,FileNotFoundError) else str(e))
                errors.append(dict(site_id=site["site_id"],start=str(lo),end=str(hi),error=message))
                print(site["site_id"],lo,hi,str(e),flush=True)
                # Stop on provider rate-limit instead of flooding requests.
                if isinstance(e,HTTPError) and e.code==429: provider_limited=True
                if isinstance(e,HTTPError) and e.code in (400,401,403): break
        if len(coords)>1: raise ValueError("grid changed across chunks")
        if accum["time"]!=sorted(set(accum["time"])): raise ValueError("overlapping or unordered chunks")
        file=root/(site["site_id"]+".csv.gz")
        with gzip.open(file,"wt",encoding="utf-8",newline="") as f:
            w=csv.writer(f);w.writerow(["date",*UNITS]);w.writerows(zip(*accum.values(),strict=True))
        counts={k:sum(v is not None for v in accum[k]) for k in UNITS}
        summary.append(dict(**site,expected_days=EXPECTED,returned_days=len(accum["time"]),valid_values=counts,
                            complete_core=all(counts[k]==EXPECTED for k in ("temperature_2m_max","temperature_2m_min","precipitation_sum")),
                            complete_all=all(n==EXPECTED for n in counts.values()),output_sha256=sha(file.read_bytes())))
        (root/"manifest.json").write_text(json.dumps(dict(model="ERA5 via Open-Meteo; reanalysis not observations",
            registry_sha256=sha(registry.read_bytes()),units=UNITS,raw=manifest,sites=summary,errors=errors),ensure_ascii=False,indent=2))
    return summary
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--registry",type=Path,default=Path("data/uzb_archaeological_sites.json"));p.add_argument("--output",type=Path,required=True);p.add_argument("--offline",action="store_true");a=p.parse_args()
    result=run(a.registry,a.output,a.offline)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if all(row["complete_core"] for row in result) else 1
if __name__=="__main__": raise SystemExit(main())
