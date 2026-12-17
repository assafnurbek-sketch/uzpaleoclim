import unittest
from scripts.audit_research_readiness import benchmark, coverage, DAYS

class ReadinessTest(unittest.TestCase):
    def row(self, element, grid=DAYS, paired=1):
        return dict(site_id="a", element=element, grid_days=str(grid), n=str(paired), station_days=str(paired))
    def test_partial_and_pairing(self):
        rows = [self.row("TMAX"), self.row("TMIN", 10, 0), self.row("PRCP", 0, 0)]
        result = coverage(rows, {"a"})
        self.assertEqual(result["counts"], dict(complete=0,partial=1,missing=0,paired_any=1,paired_all=0))
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            coverage([self.row("TMAX"), self.row("TMAX")], {"a"})
    def test_missing_rejected(self):
        with self.assertRaises(ValueError):
            coverage([self.row("TMAX")], {"a"})
    def test_impossible_pairs_rejected(self):
        with self.assertRaises(ValueError):
            coverage([self.row("TMAX", 0, 1)], {"a"})
    def test_benchmark(self):
        rows = [dict(start=1,observed_index=1,estimate=2,mean=3,persistence=1)]
        result = benchmark(rows)
        self.assertEqual(result["metrics_in_source_index_units"]["estimate"]["rmse"], 1)
        self.assertEqual(result["mse_skill_vs_baseline"]["mean"], .75)
        self.assertIsNone(result["mse_skill_vs_baseline"]["persistence"])
    def test_order_and_nan(self):
        row = dict(start=1,observed_index=1,estimate=2,mean=3,persistence=1)
        with self.assertRaises(ValueError):
            benchmark([row,row])
        with self.assertRaises(ValueError):
            benchmark([dict(row, estimate="nan")])
