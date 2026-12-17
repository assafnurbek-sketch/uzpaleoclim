import unittest
from math import isnan, nan
from array import array
from scripts.station_ensemble import DAYS, check_block, estimate, weights, enforce_order


class EnsembleTests(unittest.TestCase):
    def test_distance_weights(self):
        w = weights([0,2,3])
        self.assertAlmostEqual(sum(w),1)
        self.assertGreater(w[0],w[1])

    def test_missing_station(self):
        a = array("d",[nan])*DAYS
        result = estimate("PRCP",["a"],[3],{("a","PRCP"):a})
        self.assertFalse(result[3]["blocks"])
        self.assertTrue(isnan(result[2][0]))

    def test_dry_and_wet_disagree(self):
        block = check_block([1],[0],[1],[.5,.5],0,1,True)
        self.assertEqual(block["model"]["n"],0)
        self.assertFalse(block["passed"])

    def test_primary_untouched(self):
        # Algorithm fixture only. No test values exported.
        data = {(s,"TMIN"):array("d",[v])*DAYS for s,v in zip("abc",[2,1,3])}
        data["a","TMIN"][0] = nan
        data["b","TMIN"][1] = nan
        obs, blend, gap, report = estimate("TMIN",list("abc"),[1,2,2],data)
        self.assertTrue(isnan(obs[0]) and isnan(blend[0]))
        self.assertEqual(gap[0],2)
        self.assertEqual(obs[1],2)
        self.assertTrue(isnan(blend[1]) and isnan(gap[1]))
        self.assertAlmostEqual(blend[2],2)
        self.assertTrue(report["blocks"][0]["passed"])

    def test_baseline_wins(self):
        self.assertFalse(check_block([1]*400,[1]*400,[2]*400,[.5,.5],0,400,False)["passed"])

    def test_order_does_not_change_raw(self):
        low = [[nan]*DAYS for _ in range(3)]
        high = [[nan]*DAYS for _ in range(3)]
        low[2][0],high[0][0] = 3,2
        self.assertEqual(enforce_order(low,high),1)
        self.assertTrue(isnan(low[2][0]))
        self.assertEqual(high[0][0],2)
