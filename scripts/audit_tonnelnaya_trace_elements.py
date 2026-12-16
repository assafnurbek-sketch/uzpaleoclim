#!/usr/bin/env python3
"""Read-only NOAA source QA. No age replacement, interpolation or climate conversion."""
import argparse
import bisect
import csv
import hashlib
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

BASE = "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/"
MISSING = {"", "na", "n/a", "null", "-9999", "-9999.0", "nan"}
def number(s):
    if s.strip().lower() in MISSING:
        return None
    d = Decimal(s)
    if not d.is_finite():
        raise ValueError(f"Nonfinite numeric field: {s}")
    return d

def load_source(path):
    raw = path.read_bytes()
    lines = raw.decode("utf-8-sig").splitlines()
    header_i = next(i for i, l in enumerate(lines) if l.startswith("depth_mm\t"))
    header = lines[header_i].split("\t")
    values, missing = [], Counter()
    for i, line in enumerate(lines[header_i+1:], header_i+2):
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != len(header):
            raise ValueError(f"{path}:{i}: wrong column count")
        row = dict(zip(header, map(number, fields)))
        row["line"] = i
        for k in header:
            if row[k] is None: missing[k] += 1
        if row["depth_mm"] is None or row["age_calBP"] is None:
            raise ValueError(f"{path}:{i}: missing depth/age")
        values.append(row)
    ci = next(i for i,l in enumerate(lines) if l.startswith("# samp_id\t"))
    keys = lines[ci][2:].split("\t")
    horizons, hiatuses = [], []
    for line in lines[ci+1:]:
        if not line.startswith("# ") or "\t" not in line:
            break
        fields = line[2:].split("\t")
        if len(fields) != len(keys):
            raise ValueError(f"Chronology row has wrong column count: {line}")
        row = dict(zip(keys, fields))
        if row["date_type"].lower() == "hiatus":
            hiatuses.append(number(row["depth_top_mm"]))
        elif row["date_used"].lower() == "yes":
            horizons.append({"sample_id":row["samp_id"],"depth_mm":number(row["depth_top_mm"]),
                "age_calBP":number(row["age_corr_BP1950"]),"uncertainty_years":number(row["age_corr_uncert_yr"])})
    depths = [r["depth_mm"] for r in values]
    ages = [r["age_calBP"] for r in values]
    steps = Counter(b-a for a,b in zip(depths, depths[1:]))
    dup = [str(d) for d,n in Counter(depths).items() if n>1]
    stats = {"file":path.name,"source_url":BASE+path.name,"sha256":hashlib.sha256(raw).hexdigest(),
             "bytes":len(raw),"physical_lines":len(lines),"rows":len(values),"columns":header,
             "missing":{k:missing[k] for k in header},"nonmissing":{k:len(values)-missing[k] for k in header},
             "depth_min_mm":min(depths),"depth_max_mm":max(depths),"age_min_calBP":min(ages),"age_max_calBP":max(ages),
             "duplicate_depths":dup,"nonincreasing_depth_steps":sum(b<=a for a,b in zip(depths,depths[1:])),
             "age_decreases":sum(b<a for a,b in zip(ages,ages[1:])),
             "age_inversion_pairs":[{"from_depth_mm":a["depth_mm"],"to_depth_mm":b["depth_mm"],
                "from_age_calBP":a["age_calBP"],"to_age_calBP":b["age_calBP"],
                "from_source_line":a["line"],"to_source_line":b["line"]}
                for a,b in zip(values,values[1:]) if b["age_calBP"]<a["age_calBP"]],
             "depth_step_counts":{str(k):v for k,v in sorted(steps.items())},"active_dates":len(horizons),"hiatuses_mm":hiatuses}
    return values, horizons, hiatuses, stats

def audit(root, output=None):
    results, matches, conflicts = {}, [], []
    for core in (1,2):
        name=f"TON-{core}"
        element, eh, ehi, es=load_source(root/f"tonnelnaya2016ton{core}elem-noaa.txt")
        iso, ih, ihi, ins=load_source(root/f"tonnelnaya2016ton{core}iso-noaa.txt")
        if ins["duplicate_depths"]: raise ValueError("Nonunique isotope depths")
        ed=defaultdict(list)
        run=0
        runs=defaultdict(list)
        last_depth=None
        for row in element:
            if last_depth is not None and row["depth_mm"]<=last_depth: run+=1
            row["scan_run_id"]=run+1
            runs[run+1].append(row["depth_mm"])
            ed[row["depth_mm"]].append(row)
            last_depth=row["depth_mm"]
        run_bounds={k:(min(v),max(v)) for k,v in runs.items()}
        ii={r["depth_mm"]:r for r in iso}
        common=set(ed)&set(ii)
        age_mismatch=[d for d in common if any(e["age_calBP"]!=ii[d]["age_calBP"] for e in ed[d])]
        hsorted=sorted(ih,key=lambda h:h["depth_mm"])
        hdepths=[h["depth_mm"] for h in hsorted]
        if len(set(hdepths))!=len(hdepths): raise ValueError("Nonunique chronology horizons")
        assert eh==ih and ehi==ihi, f"{name}: chronology tables differ"
        cstats={}
        for kind,index in (("element",ed),("isotope",{d:[r] for d,r in ii.items()})):
            exact, discrep=[],[]
            for h in hsorted:
                d=h["depth_mm"]
                if d not in index: continue
                for row in index[d]:
                    delta=row["age_calBP"]-h["age_calBP"]
                    c={"core":name,"kind":kind,"depth_mm":d,"sample_id":h["sample_id"],
                       "source_age_calBP":row["age_calBP"],"u_th_age_calBP":h["age_calBP"],
                       "reported_uncertainty_years":h["uncertainty_years"],"source_minus_u_th_years":delta,
                       "source_line":row["line"]}
                    exact.append(c)
                    if h["uncertainty_years"] is not None and abs(delta)>h["uncertainty_years"]:
                        discrep.append(c); conflicts.append(c)
            cstats[kind]={"exact_dated_observation_count":len(exact),"exact_dated_depth_count":len({c["depth_mm"] for c in exact}),"outside_reported_uncertainty":len(discrep),
                       "conflicts":discrep,"exact_dates":exact}
        counts=Counter()
        for e in element:
            d=e["depth_mm"]; i=ii.get(d); p=bisect.bisect_left(hdepths,d)
            same_segment=False
            if d in ihi: chronology="AT_HIATUS_BOUNDARY"
            elif p<len(hdepths) and hdepths[p]==d:
                h=hsorted[p]; u=h["uncertainty_years"]
                chronology="DIRECT_DATED_HORIZON"
                if u is not None and (abs(e["age_calBP"]-h["age_calBP"])>u or (i and abs(i["age_calBP"]-h["age_calBP"])>u)):
                    chronology="DATED_HORIZON_AGE_CONFLICT"
                same_segment=chronology=="DIRECT_DATED_HORIZON"
            elif p==0 or p==len(hdepths): chronology="OUTSIDE_DATED_HORIZON_RANGE"
            elif any(hdepths[p-1]<h<hdepths[p] for h in ihi): chronology="BRACKET_CROSSES_HIATUS"
            else: chronology="BRACKETED_WITHIN_GROWTH_SEGMENT";same_segment=True
            alignment="EXACT_DEPTH_EQUAL_AGE" if i and i["age_calBP"]==e["age_calBP"] else "EXACT_DEPTH_AGE_MISMATCH" if i else "NO_EXACT_ISOTOPE_DEPTH"
            joint=bool(i and i["d13CcarbVPDB"] is not None and e["Sr/Ca"] is not None and e["S/Ca"] is not None)
            counts[alignment]+=1; counts[chronology]+=1
            if joint: counts["three_proxy_exact_depth_present"]+=1
            unique_depth = len(ed[d])==1
            scan_overlap = sum(a<=d<=b for a,b in run_bounds.values())>1
            if scan_overlap: counts["overlapping_scan_run_rows"]+=1
            if not unique_depth: counts["repeated_depth_element_rows"]+=1
            if joint and same_segment and unique_depth and not scan_overlap and alignment=="EXACT_DEPTH_EQUAL_AGE":counts["three_proxy_screened_depth_candidates"]+=1
            matches.append({"core":name,"depth_mm":d,"element_age_calBP":e["age_calBP"],
                            "isotope_age_calBP":i["age_calBP"] if i else None,
                            "age_delta_years":e["age_calBP"]-i["age_calBP"] if i else None,
                            "alignment_status":alignment,"chronology_status":chronology,
                            "element_source_line":e["line"],"isotope_source_line":i["line"] if i else None,
                            "Sr/Ca":e["Sr/Ca"],"S/Ca":e["S/Ca"],"d13CcarbVPDB":i["d13CcarbVPDB"] if i else None,
                            "three_proxy_present":joint,"element_depth_multiplicity":len(ed[d]),"scan_run_id":e["scan_run_id"],"overlapping_scan_runs":scan_overlap,"chronology_screened_candidate":joint and same_segment and unique_depth and not scan_overlap and alignment=="EXACT_DEPTH_EQUAL_AGE"})
        results[name]={"element":es,"isotope":ins,"exact_shared_depths":len(common),
                       "exact_age_equal":len(common)-len(age_mismatch),"exact_age_mismatches":len(age_mismatch),
                       "age_mismatch_depths":[{"depth_mm":d,"element_ages":[e["age_calBP"] for e in ed[d]],"isotope_age":ii[d]["age_calBP"]} for d in sorted(age_mismatch)],
                       "scan_run_depth_bounds":run_bounds,"element_unique_depths":len(ed),"element_repeated_depth_groups":sum(len(v)>1 for v in ed.values()),"element_only_depths":len(set(ed)-set(ii)),"isotope_only_depths":len(set(ii)-set(ed)),
                       "chronology_tables_equal":True,"chronology_comparison":cstats,"alignment_counts":dict(counts)}
    result={"retrieval_date":"2026-12-17","dataset_doi":"10.25921/73x9-kn53","publication_doi":"10.1038/srep36975","cores":results,"source_age_conflicts":conflicts,
            "notes":["Source ages preserved; no interpolation, extrapolation or climate-variable transfer.",
                     "Candidate rows exclude repeated/overlapping scan depths, conflicting published ages, missing proxies, hiatus-crossing brackets and out-of-range depths. Screening is not a full age-depth posterior; no event dating validated.",
                     "The exact-depth conflict screen compares the absolute difference against the reported chronology uncertainty; it does not resolve source-model differences."]}
    if output:
        output.mkdir(parents=True,exist_ok=True)
        (output/"tonnelnaya_trace_audit.json").write_text(json.dumps(result,default=str,indent=2)+"\n")
        with (output/"tonnelnaya_depth_crosswalk.csv").open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(matches[0]));w.writeheader();w.writerows(matches)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source_dir",type=Path);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    r=audit(a.source_dir,a.output)
    for k,v in r["cores"].items():
        print(k)
        for k2 in ("element","isotope","exact_shared_depths","exact_age_equal","exact_age_mismatches","element_only_depths","isotope_only_depths","alignment_counts"):
            print(k2,json.dumps(v[k2],default=str))
    print("CONFLICTS",json.dumps(r["source_age_conflicts"],default=str))
