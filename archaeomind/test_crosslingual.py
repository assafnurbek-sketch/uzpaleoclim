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


class VocabularyAudit(unittest.TestCase):
    def test_roundtrip(self):
        from archaeomind import phase3a_intelligence as core
        for term, key in core.ALIASES.items():
            self.assertEqual([x["concept"] for x in core.ontology_tags(term)], [key], term)

    def test_no_drift(self):
        from archaeomind.phase3a_intelligence import ontology_tags
        for term, key in [("SHAHRISTONDA", "shahristan"), ("узум уруғлари", "grape_seed"),
                          ("Uzum  urugʼlari", "grape_seed"), ("культурного слоя", "cultural_layer"),
                          ("ПЫЛЬЦА", "pollen"), ("irrigation canal", "irrigation_canal"),
                          ("radiocarbon dating", "radiocarbon_dating"), ("ark", "citadel")]:
            self.assertEqual([x["concept"] for x in ontology_tags(term)], [key])
        for term in ("arkansas", "dark", "город", "шахристанский", "ricepaper", "канализация"):
            self.assertEqual(ontology_tags(term), [])

    def test_reject_collisions(self):
        from archaeomind.phase3a_intelligence import vocabulary, LANGUAGES
        with self.assertRaises(ValueError):
            vocabulary(dict(schema_version=2, concepts=[
                dict(id=k, terms={lang:[term] for lang in LANGUAGES})
                for k, term in [("a","o‘roq"), ("b","O'ROQ")]]))

    def test_benchmark(self):
        from archaeomind.evaluate_languages import evaluate, metrics, unit, QUERIES, DOCS
        self.assertEqual(len(QUERIES), len(DOCS))
        self.assertTrue(all(len(set(col)) == len(DOCS) for col in zip(*DOCS)))
        out = evaluate(lambda rows: np.ones((len(rows), 2)))
        self.assertEqual(len(out), 10)
        self.assertTrue(all(row["expanded"]["recall5"] == 0 for row in out.values()))
        self.assertEqual(metrics(np.eye(3))["hits"], 3)
        for vec in (0, np.nan, np.inf):
            with self.assertRaises(ValueError):
                unit(lambda x: [[vec]], ["q"])
