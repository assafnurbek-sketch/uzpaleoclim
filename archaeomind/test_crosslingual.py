import unittest
import numpy as np
from archaeomind.phase3a_intelligence import expand_query
from archaeomind.crosslingual_benchmark import CASES,evaluate
class CrosslingualTests(unittest.TestCase):
    def test_expansion(self):
        for q,term in [("Tuproq sho'rlanishi","засоление почвы"),("Қанқа","Канка"),("Культурный слой","madaniy qatlam"),("Dendroxronologiya","dendrochronology")]:
            with self.subTest(q=q):
                self.assertIn(term.casefold(),expand_query(q).casefold())
    def test_unknown(self):
        self.assertEqual(expand_query("xyzzy"),"xyzzy")
    def test_metrics_with_oracle_not_model(self):
        mapping={q:i for i,(q,d) in enumerate(CASES)}
        mapping.update({d:i for i,(q,d) in enumerate(CASES)})
        mapping.update({expand_query(q):i for i,(q,d) in enumerate(CASES)})
        def oracle(items):
            return np.eye(len(CASES)+2)[[mapping.get(x,len(CASES)) for x in items]]
        r=evaluate(oracle)
        self.assertEqual(r["metrics"]["expanded"]["recall_at_1"],1)
        self.assertEqual(r["status"],"NOT_VALIDATED_SYNTHETIC_ONLY")
if __name__=="__main__": unittest.main()
