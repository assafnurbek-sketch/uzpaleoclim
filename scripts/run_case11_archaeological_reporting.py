#!/usr/bin/env python3
# Ruff exceptions: this audit script intentionally keeps compact, guarded one-line statements.
# ruff: noqa: E701, E702
"""Build a source-hashed archaeological inventory and reproducible analysis bundle."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uzpac.api.evidence_analysis import build_data_analysis, build_ml_readiness, build_oasis_comparison
from uzpac.api.calibration_validation import build_calibration_validation_report

ROOT=Path(__file__).resolve().parents[1]
INPUTS=("data/archaeological_evidence_catalog.json","schemas/archaeological_evidence_catalog.schema.json","data/uzb_archaeological_sites.json","data/archaeological_regions.json","data/dataset_registry.json","data/formula_registry.json","data/calibration_registry.json","data/oasis_comparison_registry.json","data/axsikent_era5_1950_2025.csv","data/qanqa_era5_1950_2025.csv","docs/phase8_archaeological_evidence_inventory_2026-12-12.md","DATA_GOVERNANCE.md","uzpac/api/evidence_analysis.py","uzpac/api/calibration_validation.py","scripts/run_case11_archaeological_reporting.py",".github/workflows/scientific-validation.yml")
def sha(path:Path)->str:
 h=hashlib.sha256()
 with path.open("rb") as f:
  for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)  # noqa: E701, E702
 return h.hexdigest()
def read_json(root:Path,rel:str)->Any:
 p=(root/rel).resolve()
 if root not in p.parents or not p.is_file(): raise ValueError(f"Required source missing: {rel}")  # noqa: E701, E702
 return json.loads(p.read_text(encoding="utf-8"))
def git(root:Path,*args:str)->str|None:
 try: return subprocess.run(["git",*args],cwd=root,check=True,capture_output=True,text=True,timeout=5).stdout.strip() or None  # noqa: E701, E702
 except (OSError,subprocess.SubprocessError): return None  # noqa: E701, E702
def climate_inventory(root:Path,rel:str)->dict[str,Any]:
 p=(root/rel).resolve()
 if root not in p.parents or not p.is_file(): return {"path":rel,"status":"UNAVAILABLE","provenance_class":"MODELLED","rows":None,"coverage_years":None,"sha256":None}  # noqa: E701, E702
 with p.open(encoding="utf-8-sig",newline="") as f:
  reader=csv.DictReader(f); cols=reader.fieldnames or []; rows=list(reader)  # noqa: E701, E702
 years=[]; missing={c:0 for c in cols}  # noqa: E701, E702
 for row in rows:
  try: years.append(int(row["year"]))  # noqa: E701, E702
  except (KeyError,TypeError,ValueError): pass  # noqa: E701, E702
  for c in cols:
   if row.get(c) is None or not str(row.get(c,"")).strip(): missing[c]+=1  # noqa: E701, E702
 return {"path":rel,"status":"PRESENT_PROVENANCE_REVIEW_REQUIRED","provenance_class":"MODELLED","columns":cols,"rows":len(rows),"coverage_years":{"start":min(years),"end":max(years)} if years else None,"missing_values_by_column":missing,"sha256":sha(p),"interpretation":"Annual gridded modern climate context only; source lineage requires review; not archaeological evidence."}  # noqa: E701, E702
def build_report(root:Path=ROOT,*,start_ce:int|None=None,end_ce:int|None=None,site_ids:tuple[str,...]|list[str]|None=None,commit_sha:str|None=None,branch:str|None=None,run_id:str|None=None,started_at_utc:str|None=None)->dict[str,Any]:
 root=root.resolve()
 if start_ce is None or end_ce is None: raise ValueError("start_ce and end_ce must be explicitly supplied; no default period is used.")  # noqa: E701, E702
 if type(start_ce)is not int or type(end_ce)is not int or start_ce>end_ce: raise ValueError("A valid inclusive CE interval is required.")  # noqa: E701, E702
 if site_ids is None: raise ValueError("site_ids must be explicitly supplied; no default site is used.")  # noqa: E701, E702
 ids=tuple(site_ids)
 if not ids or len(ids)!=len(set(ids)): raise ValueError("site_ids must be non-empty and unique.")  # noqa: E701, E702
 catalog=read_json(root,"data/archaeological_evidence_catalog.json"); schema=read_json(root,"schemas/archaeological_evidence_catalog.schema.json"); registry=read_json(root,"data/uzb_archaeological_sites.json")  # noqa: E701, E702
 if not isinstance(registry,list): raise ValueError("Canonical site registry must be a JSON array.")  # noqa: E701, E702
 sites={x.get("site_id"):x for x in registry if isinstance(x,dict)}; entries={x.get("site_id"):x for x in catalog.get("sites",[])}  # noqa: E701, E702
 unknown=sorted(set(ids)-set(entries))
 if unknown: raise ValueError(f"Unknown catalog site IDs: {unknown}")  # noqa: E701, E702
 try: from jsonschema import Draft202012Validator  # noqa: E701, E702
 except ImportError as exc: raise RuntimeError("jsonschema is required for catalog validation.") from exc  # noqa: E701, E702
 errors=list(Draft202012Validator(schema).iter_errors(catalog))
 if errors: raise ValueError("Evidence catalog schema errors: "+"; ".join(e.message for e in errors))  # noqa: E701, E702
 site_reports=[]; unavailable=[]  # noqa: E701, E702
 for sid in ids:
  e=entries[sid]; s=sites.get(sid)  # noqa: E701, E702
  if s is None: raise ValueError(f"Catalog site missing from canonical registry: {sid}")  # noqa: E701, E702
  c=climate_inventory(root,e["climate_context"]["path"])
  if c["status"]=="UNAVAILABLE": unavailable.append({"site_id":sid,"dataset_id":c["path"],"status":"UNAVAILABLE","reason":"Registered climate context file absent."})  # noqa: E701, E702
  site_reports.append({"site_id":sid,"name":s["name"],"coordinates":{"latitude":s["lat"],"longitude":s["lon"]},"regional_attribution":{"candidate_region_ids":e["candidate_region_ids"],"membership_status":e["regional_membership_status"],"citation_status":e["regional_citation_status"]},"archaeological_contexts":e["archaeological_contexts"],"stratigraphy":e["stratigraphy"],"sample_level_chronology":e["sample_level_chronology"],"archaeobotany":e["archaeobotany"],"climate_context":c,"evidence_boundary":"Site metadata and modern modelled climate are not sample-level archaeobotanical observations and do not establish ancient crop presence."})
 da=build_data_analysis(start_ce,end_ce); oasis=build_oasis_comparison(start_ce,end_ce); calibration=build_calibration_validation_report(); ml=build_ml_readiness()  # noqa: E701, E702
 missing_inputs=[]; input_hashes=[]  # noqa: E701, E702
 for rel in INPUTS:
  p=(root/rel).resolve()
  if p.is_file(): input_hashes.append({"path":rel,"sha256":sha(p)})  # noqa: E701, E702
  else: missing_inputs.append(rel)  # noqa: E701, E702
 if missing_inputs: raise ValueError(f"Required report inputs missing: {missing_inputs}")  # noqa: E701, E702
 run_id=run_id or os.environ.get("GITHUB_RUN_ID") or str(uuid.uuid4())
 started_at_utc=started_at_utc or datetime.now(timezone.utc).isoformat()
 commit_sha=commit_sha or os.environ.get("GITHUB_SHA") or git(root,"rev-parse","HEAD") or "NOT_AVAILABLE"
 branch=branch or os.environ.get("GITHUB_REF_NAME") or git(root,"branch","--show-current") or "NOT_AVAILABLE"
 analyses={
  "data_analysis":{"status":"EXPLORATORY","analysis_kind":da.get("analysis_kind"),"scientific_reconstruction":False,"result":da},
  "cross_oasis_comparison":{"status":"BLOCKED" if not oasis.get("comparison_allowed") else "EXPLORATORY","analysis_kind":oasis.get("analysis_kind"),"scientific_reconstruction":False,"result":oasis},
  "calibration_validation":{"status":"VALIDATED" if calibration.get("scientific_status")=="SCIENTIFICALLY_VALIDATED" else "EXPLORATORY","result":calibration},
  "ml_readiness":{"status":"BLOCKED" if not ml.get("training_matrix_available") else "EXPLORATORY","result":ml},
  "archaeological_site_integration":{"status":"BLOCKED","scientific_reconstruction":False,"sites":site_reports,"reason":"Sample-level contexts, stratigraphy and archaeobotanical chronology are not present in the repository inventory."}}
 return {"schema_version":"1.0.0","report_id":f"UZPAC-REPORT-{run_id}","created_at_utc":started_at_utc,"repository":"assafnurbek-sketch/uzpaleoclim","code_version":commit_sha,"branch":branch,"requested_period_ce":{"start":start_ce,"end":end_ce},"parameters":{"start_ce":start_ce,"end_ce":end_ce,"site_ids":list(ids),"include_archaeobotanical_samples":False,"include_modern_climate_context":True,"scientific_reconstruction":False},"overall_status":"EXPLORATORY","scientific_release_status":"BLOCKED_PENDING_SOURCE_EVIDENCE_AND_INDEPENDENT_VALIDATION","analyses":analyses,"input_sha256":input_hashes,"unavailable_events":unavailable,"limitations":["No Axsikent/Qanqa sample-level archaeobotanical dataset is present in the repository inventory, per Phase 8 project-owner clarification.","Missing contexts, stratigraphy and sample chronologies remain null/unavailable; no zero counts or fabricated records are created.","Annual site climate CSVs are MODELLED modern context with source lineage requiring review; they are not ancient observations.","Candidate regional labels are unresolved and do not confirm historical oasis boundaries or site membership.","No crop presence, abundance, temperature or precipitation is inferred from suitability or site metadata.","Software tests and reproducible reports do not establish scientific validation."]}  # noqa: E701, E702
def render_markdown(r:dict[str,Any])->str:
 lines=["# UzPaC — Archaeological evidence and reproducible analysis report","",f"- Report: {r['report_id']}",f"- Created UTC: {r['created_at_utc']}",f"- Commit: {r['code_version']}",f"- Branch: {r['branch']}",f"- Period: {r['requested_period_ce']['start']}–{r['requested_period_ce']['end']} CE",f"- Overall status: {r['overall_status']}",f"- Scientific release: {r['scientific_release_status']}","","## Analysis status","","| Analysis | Status | Kind |","|---|---|---|"]
 for k,v in r["analyses"].items(): lines.append(f"| {k} | {v['status']} | {v.get('analysis_kind','inventory/readiness only')} |")  # noqa: E701, E702
 lines.extend(["","## Axsikent and Qanqa evidence inventory",""])
 for s in r["analyses"]["archaeological_site_integration"]["sites"]:
  c=s["climate_context"]; lines.extend([f"### {s['name']} ({s['site_id']})","",f"- Coordinates: {s['coordinates']['latitude']}, {s['coordinates']['longitude']}",f"- Regional membership: {s['regional_attribution']['membership_status']} (citation {s['regional_attribution']['citation_status']})","- Contexts/stratigraphy/sample chronology: unavailable in repository inventory",f"- Archaeobotany: {s['archaeobotany']['status']}; sample and plant-remain counts are null",f"- Climate context: {c['status']}; rows={c.get('rows')}; coverage={c.get('coverage_years')}; SHA-256={c.get('sha256')}","",s["evidence_boundary"],""])  # noqa: E701, E702
 lines.extend(["## Limitations",""]); lines.extend(f"- {x}" for x in r["limitations"]); lines.extend(["","## Input SHA-256",""]); lines.extend(f"- {x['path']} — {x['sha256']}" for x in r["input_sha256"])  # noqa: E701, E702
 return "\n".join(lines)+"\n"
def write_bundle(report:dict[str,Any],out:Path)->dict[str,Any]:
 out.mkdir(parents=True,exist_ok=True); j=out/"uzpac_analysis_report.json"; m=out/"uzpac_analysis_report.md"; h=out/"parameter_history.jsonl"  # noqa: E701, E702
 j.write_text(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8"); m.write_text(render_markdown(report),encoding="utf-8")  # noqa: E701, E702
 with h.open("a",encoding="utf-8") as f: f.write(json.dumps({"report_id":report["report_id"],"created_at_utc":report["created_at_utc"],"code_version":report["code_version"],"parameters":report["parameters"]},ensure_ascii=False,sort_keys=True)+"\n")  # noqa: E701, E702
 outputs=[{"path":p.name,"sha256":sha(p)} for p in (j,m,h)]
 manifest={"schema_version":"1.0.0","manifest_id":f"UZPAC-MANIFEST-{report['report_id']}","created_at_utc":report["created_at_utc"],"repository":report["repository"],"code_version":report["code_version"],"parameters":report["parameters"],"inputs":report["input_sha256"],"outputs":outputs,"unavailable_events":report["unavailable_events"],"parameter_history_scope":"Append-only within this output directory; CI retains each run bundle as an artifact.","manifest_self_hash":"Omitted to avoid recursive self-hashing."}  # noqa: E701, E702
 (out/"sha256_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2,sort_keys=True)+"\n",encoding="utf-8")
 return manifest
def main()->int:
 p=argparse.ArgumentParser(description=__doc__); p.add_argument("--output-dir",type=Path,required=True); p.add_argument("--start-ce",type=int,required=True); p.add_argument("--end-ce",type=int,required=True); p.add_argument("--site-ids",nargs="+",required=True); a=p.parse_args()  # noqa: E701, E702
 r=build_report(start_ce=a.start_ce,end_ce=a.end_ce,site_ids=a.site_ids); manifest=write_bundle(r,a.output_dir)  # noqa: E701, E702
 print(f"UzPaC report {r['overall_status']}; archaeology {r['analyses']['archaeological_site_integration']['status']}; {len(manifest['inputs'])} input and {len(manifest['outputs'])} output hashes.")  # noqa: E701, E702
 return 0
if __name__=="__main__": raise SystemExit(main())  # noqa: E701, E702
