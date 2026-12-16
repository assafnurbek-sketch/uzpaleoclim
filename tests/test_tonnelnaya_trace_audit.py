"""Regression tests against original NOAA source snapshots."""
import csv
import tempfile
import unittest
from pathlib import Path
from scripts.audit_tonnelnaya_trace_elements import audit

ROOT = Path(__file__).resolve().parents[1]
class TonnelnayaTraceAuditTests(unittest.TestCase):
    def test_exact_source_snapshot_and_crosswalk(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = audit(ROOT/"data", Path(tmp))
            a, b = (report["cores"][k] for k in ("TON-1", "TON-2"))
            self.assertEqual(a["element"]["sha256"], "91d46144f4d580f7e0af2292d423d87324af1e5b3682b2bb709e76413fd1852e")
            self.assertEqual(b["element"]["sha256"], "30997e93eafad993efd48f4404553ab8ab663ddc81edd9d805c43e4a9061da07")
            self.assertEqual(a["isotope"]["sha256"], "2682f020659d94b0e79132eae2f0a0d03b460ff1a63743ab226d032865f87095")
            self.assertEqual(b["isotope"]["sha256"], "af9b7c3d5c24ad2a2229fc5b71c33b3e58c7a4de32aeb37e33a969ee450ee834")
            self.assertEqual((a["element"]["rows"],b["element"]["rows"]),(2007,1276))
            self.assertEqual((a["element_repeated_depth_groups"],b["element_repeated_depth_groups"]),(58,49))
            self.assertEqual((a["exact_shared_depths"],b["exact_shared_depths"]),(1949,1219))
            self.assertEqual((a["exact_age_mismatches"],b["exact_age_mismatches"]),(0,17))
            self.assertEqual((a["element"]["active_dates"],b["element"]["active_dates"]),(27,46))
            self.assertEqual((len(a["element"]["hiatuses_mm"]),len(b["element"]["hiatuses_mm"])),(7,9))
            self.assertEqual(len(report["source_age_conflicts"]),1)
            conflict=report["source_age_conflicts"][0]
            self.assertEqual((conflict["core"],conflict["depth_mm"],conflict["source_age_calBP"],conflict["u_th_age_calBP"],conflict["source_minus_u_th_years"]),("TON-2",1.5,950,691,259))
            ton1=next(v for v in a["chronology_comparison"]["isotope"]["exact_dates"] if v["depth_mm"]==1.5)
            self.assertEqual((ton1["source_age_calBP"],ton1["u_th_age_calBP"]),(8171,8171))
            with (Path(tmp)/"tonnelnaya_depth_crosswalk.csv").open(newline="") as f: rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),3283)
            candidates= [r for r in rows if r["chronology_screened_candidate"]=="True"]
            self.assertEqual(len(candidates),2767)
            for row in candidates:
                self.assertEqual(row["alignment_status"],"EXACT_DEPTH_EQUAL_AGE")
                self.assertIn(row["chronology_status"],{"DIRECT_DATED_HORIZON","BRACKETED_WITHIN_GROWTH_SEGMENT"})
                self.assertEqual(row["overlapping_scan_runs"],"False")
                self.assertEqual(row["element_depth_multiplicity"],"1")
                self.assertEqual(row["three_proxy_present"],"True")
            self.assertEqual(len({(r["core"],r["element_source_line"]) for r in rows}),3283)

if __name__=="__main__":
    unittest.main()
