"""Audit staged Drive research bundles without copying raw data into GitHub."""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
import zipfile

COUNTRIES = {"Uzbekistan","Kazakhstan","Kyrgyzstan","Tajikistan","Turkmenistan"}

def digest(b):
    return hashlib.sha256(b).hexdigest()

def verified_zip(path):
    z = zipfile.ZipFile(path)
    checks = json.loads(z.read("checksums.json"))
    names = z.namelist()
    if len(set(names)) != len(names) or set(names) != set(checks)|{"checksums.json"}:
        raise ValueError("Manifest coverage mismatch")
    if any(digest(z.read(n)) != h for n,h in checks.items()):
        raise ValueError("Checksum mismatch")
    return z, len(checks)

def finite(x):
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False

def solar_check(z):
    raw = [l for l in z.read("steinhilber2012-noaa.txt").decode("utf-8-sig").splitlines()
           if l.strip() and not l.startswith("#")]
    src = list(csv.DictReader(raw,delimiter="\t"))
    staged = json.loads(z.read("solar_input.json"))
    if len(src) != len(staged):
        raise ValueError("Solar row mismatch")
    for s,t in zip(src,staged):
        if (float(s["age_calBP"]),float(s["TSI"]),float(s["TSIErr"])) != (
            t["age_calBP"],t["tsi_difference_from_pmod_1986_minimum_w_m2"],t["uncertainty_w_m2"]):
            raise ValueError("Solar source column mismatch")
        if t["year_CE"] != 1950-t["age_calBP"] or t["uncertainty_w_m2"]<0:
            raise ValueError("Solar units or age mismatch")
    return {"rows":len(src),"resolution_years":22,"reference":"PMOD 1986 minimum",
            "column":"TSI","status":"SOURCE_ROWS_MATCH_NOT_CLIMATE_CALIBRATED",
            "subdecadal_analysis_allowed":False}

def volcano_check(a,b):
    surrounding = json.loads(a.read("volcanoes.json"))
    full = {}
    core = {}
    for epoch in ("Holocene","Pleistocene"):
        j=json.loads(b.read("gvp"+epoch+"_Volcanoes.json"))
        if j["numberMatched"] != len(j["features"]):
            raise ValueError("Incomplete GVP catalog snapshot")
        full[epoch]=len(j["features"])
        core[epoch]=sum(bool(COUNTRIES.intersection(f["properties"]["Country"].split("-"))) for f in j["features"])
    eruptions=json.loads(b.read("gvpHolocene_Eruptions.json"))
    if eruptions["numberMatched"] != len(eruptions["features"]):
        raise ValueError("Incomplete eruption catalog snapshot")
    return {"global_catalog_counts":full,"core_five_country_counts":core,
            "surrounding_counts":dict(collections.Counter(v["epoch"] for v in surrounding.values())),
            "global_eruption_rows":len(eruptions["features"]),
            "status":"CATALOG_NOT_EXHAUSTIVE_NO_ACTIVE_EXTINCT_INFERENCE"}

def soil_check(a,b):
    nested=zipfile.ZipFile(io.BytesIO(a.read("uz_salinity.zip")))
    dictionary=list(csv.DictReader(io.StringIO(nested.read("DataDictionary_ElementDescription.csv").decode("utf-8-sig")),delimiter=";"))
    units={r["Unit"] for r in dictionary if r["Element_DisplayName"].endswith("_Salinity")}
    if units != {"dS/m"}:
        raise ValueError("Unexpected salinity units")
    rows=values=bad=0
    for n in nested.namelist():
        if not n.endswith(".csv") or n.startswith("DataDictionary"):
            continue
        data=list(csv.DictReader(io.StringIO(nested.read(n).decode("utf-8-sig")),delimiter=";"))
        rows+=len(data)
        for r in data:
            for k,v in r.items():
                if k.endswith("_Salinity"):
                    if finite(v) and float(v)>=0:
                        values+=1
                    else:
                        bad+=1
    layers={n:[x["name"] for x in json.loads(b.read(n))["properties"]["layers"]]
            for n in b.namelist() if n.startswith("soil_uzpac_site_")}
    return {"field_rows":rows,"finite_nonnegative_salinity_values":values,
            "missing_or_invalid":bad,"unit":"dS/m","soilgrids_layers":layers,
            "status":"FIELD_DATA_NOT_PAIRED_OR_ECE_CALIBRATED",
            "site_salinity_estimates_allowed":False}

def fertilizer_check(a):
    rows=list(csv.DictReader(io.StringIO(a.read("fertilizer.csv").decode())))
    out={}
    for code in ("UZB","KAZ","KGZ","TJK","TKM"):
        r=[x for x in rows if x["Code"]==code]
        years=[int(x["Year"]) for x in r]
        if len(set(years))!=len(years):
            raise ValueError("Duplicate country-year")
        out[code]={"rows":len(r),"first":min(years),"last":max(years)}
    return {"national_series":out,"all_rows":len(rows),"status":"COUNTRY_CONTEXT_NOT_SITE_EXPOSURE",
            "pre_1992_site_values_allowed":False,"hani":"metadata only; gridded files not downloaded"}

def age_check(a,b):
    j=json.loads(a.read("age_review.json"))
    if j["units"]!="yr BP1950" or j["methods"]!=["linear","PCHIP","penalized_nonnegative_rates"]:
        raise ValueError("Unexpected age model schema")
    kesang=zipfile.ZipFile(io.BytesIO(b.read("kesang-raw.zip")))
    out={}
    for core,c in j["cores"].items():
        name=core+"-noaa.txt"
        source=kesang.read(name) if core.startswith("kesang") else b.read(name)
        if digest(source)!=c["sha256"]:
            raise ValueError("Age source mismatch")
        out[core]={"anchors":len(c["dates"]),"scenario_count":len(c["scenarios"]),
                   "depth_origin":"UNVERIFIED" if "ks08-2" in core else "REQUIRES_REVIEW"}
    return {"methods":j["methods"],"cores":out,"status":"EXPLORATORY_NOT_VALIDATED"}

def audit(first,second):
    a,n=verified_zip(first)
    b,m=verified_zip(second)
    with a,b:
        return {"verified_member_hashes":n+m,"solar":solar_check(b),"volcanoes":volcano_check(a,b),
                "soil":soil_check(a,b),"fertilizer":fertilizer_check(a),"age":age_check(a,b)}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("small_bundle")
    p.add_argument("large_bundle")
    x=p.parse_args()
    print(json.dumps(audit(x.small_bundle,x.large_bundle),indent=2))
