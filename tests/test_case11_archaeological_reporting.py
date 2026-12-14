from __future__ import annotations
# Ruff exceptions: retain compact test assertions in this focused regression module.
# ruff: noqa: E401, E701, E702
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from scripts.run_case11_archaeological_reporting import ROOT, build_report, write_bundle

CASE11_TEST_PARAMETERS = {"start_ce": 300, "end_ce": 400, "site_ids": ("uzpac_site_001", "uzpac_site_002")}

def build_case11_report(**overrides):
 parameters = {**CASE11_TEST_PARAMETERS, **overrides}
 return build_report(ROOT, **parameters)

class Case11ReportingTests(unittest.TestCase):
 def test_archaeological_gaps_are_null_not_zero(self):
  r=build_case11_report(commit_sha="test",branch="test",run_id="unit-test")
  sites=r["analyses"]["archaeological_site_integration"]["sites"]
  self.assertEqual({s["site_id"] for s in sites},{"uzpac_site_001","uzpac_site_002"})
  for s in sites:
   self.assertEqual(s["archaeobotany"]["status"],"NOT_PRESENT_IN_REPOSITORY_INVENTORY")
   self.assertIsNone(s["archaeobotany"]["sample_record_count"])
   self.assertIsNone(s["archaeobotany"]["plant_remain_record_count"])
   self.assertEqual(s["regional_attribution"]["membership_status"],"UNRESOLVED")
   self.assertEqual(s["climate_context"]["provenance_class"],"MODELLED")
  self.assertEqual(r["overall_status"],"EXPLORATORY")
 def test_analysis_states_are_not_conflated(self):
  a=build_case11_report(run_id="states")["analyses"]
  self.assertEqual(a["data_analysis"]["status"],"EXPLORATORY")
  self.assertEqual(a["cross_oasis_comparison"]["status"],"BLOCKED")
  self.assertEqual(a["archaeological_site_integration"]["status"],"BLOCKED")
  self.assertFalse(a["data_analysis"]["scientific_reconstruction"])
 def test_sha_manifest_and_parameter_history(self):
  r=build_case11_report(commit_sha="test",run_id="hash-test")
  with tempfile.TemporaryDirectory() as d:
   out=Path(d); first=write_bundle(r,out); r2=build_case11_report(commit_sha="test",run_id="hash-test-2"); second=write_bundle(r2,out)  # noqa: E701, E702
   self.assertEqual(len((out/"parameter_history.jsonl").read_text().splitlines()),2)
   self.assertEqual(len(first["inputs"]),len(r["input_sha256"]))
   for item in second["outputs"]: self.assertEqual(item["sha256"],hashlib.sha256((out/item["path"]).read_bytes()).hexdigest())  # noqa: E701, E702
   m=json.loads((out/"sha256_manifest.json").read_text()); self.assertEqual(m["parameters"]["start_ce"],300); self.assertIn("site_ids",m["parameters"])  # noqa: E701, E702
if __name__=="__main__": unittest.main()  # noqa: E701, E702
