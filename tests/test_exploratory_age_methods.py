import unittest
import numpy as np
from uzpac.science.exploratory_age_methods import ensemble, METHODS

class TestExploratoryAgeMethods(unittest.TestCase):
    def test_three_monotonic_methods_and_gap(self):
        h=[(0,100,2),(5,130,2),(10,200,2),(20,500,2),(25,540,2),(30,610,2)]
        d=[-1,0,2,5,8,10,15,20,25,30,31]
        r=ensemble(h,d,uncertainty_sigma=2,hiatuses=[15],draws=100)
        self.assertEqual(r["status"],"EXPLORATORY_NOT_VALIDATED")
        self.assertEqual(set(r["estimates"]),set(METHODS))
        for v in r["estimates"].values():
            self.assertTrue(v[0] is v[6] is v[-1] is None)
            q=np.array([v[i] for i in [1,2,3,4,5,7,8,9]])
            self.assertTrue(np.all(np.diff(q,axis=0)>=0))
            self.assertTrue(np.all(np.diff(q,axis=1)>=0))

    def test_explicit_error_and_no_inversion(self):
        h=[(0,200,2),(5,130,2),(10,300,2)]
        self.assertEqual(ensemble(h,[5],uncertainty_sigma=2,draws=100)["estimates"]["linear"],[None])
        with self.assertRaises(ValueError):
            ensemble(h,[5],uncertainty_sigma=None)
        with self.assertRaises(ValueError):
            ensemble([(0,1,0),(1,3,2),(2,5,2)],[1],uncertainty_sigma=2)
