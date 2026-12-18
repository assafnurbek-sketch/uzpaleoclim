import hashlib
import unittest
from archaeomind import phase3_bibliography as b

DIGEST = hashlib.sha256(b"synthetic source").hexdigest()

def reader(*texts, status="ok"):
    return {"schema_version": 1, "source_name": "example.pdf", "source_sha256": DIGEST,
            "status": status, "page_number_basis": "original",
            "pages": [{"page": i, "text": t, "status": "ok"} for i, t in enumerate(texts, 1)]}

class BibliographyTests(unittest.TestCase):
    def test_eight_tasks(self):
        r = b.bibliography(reader(
            "Authors: A. Example; B. Sample\nTitle: Archaeology of Fergana\nPublication year: 2019\nJournal: Example Studies\nPublisher: Example Press\nDOI: 10.1234/example.1\nISBN: 978-0-306-40615-7\nDocument type: article\nAbstract: Ancient medieval settlement in Uzbekistan.\nKeywords: pottery; excavation; Axsikent\nIntroduction\nBronze Age in Fergana and Qanqa.",
            "References\n1. Example, A. 2015. Book.\nExample Press\n2. Sample, B. 2016. Study."))
        m = r["metadata_candidates"]
        for k in ("authors","title","year","doi","isbn","journal","publisher","document_type","abstract","keywords"):
            self.assertTrue(m[k], k)
        self.assertEqual(m["year"][0]["value"], 2019)
        self.assertEqual(m["isbn"][0]["value"], "9780306406157")
        self.assertEqual(m["document_type"][0]["value"], "article")
        self.assertEqual(m["keywords"][0]["value"], ["pottery", "excavation", "Axsikent"])
        self.assertEqual({x["value"] for x in r["period_mentions"]}, {"medieval", "bronze_age"})
        self.assertTrue({"Uzbekistan", "Fergana", "Axsikent", "Qanqa"} <= {x["value"] for x in r["geography_mentions"]})
        self.assertEqual(len(r["reference_candidates"]), 2)
        self.assertTrue(r["reference_candidates"][0]["text"].endswith("Example Press"))
        self.assertEqual(r["status"], "NOT_VALIDATED")

    def test_uzbek(self):
        r = b.bibliography(reader("Muallif: A. Namuna\nSarlavha: Farg‘ona arxeologiyasi\nNashr yili: 2020\nNashr turi: monografiya\nAnnotatsiya: Qadimgi yodgorliklar.\nKalit so‘zlar: bronza davri; O‘zbekiston\nFoydalanilgan adabiyotlar\n1. Namuna 2000. Kitob."))
        m = r["metadata_candidates"]
        self.assertEqual(m["document_type"][0]["value"], "monograph")
        self.assertEqual(m["keywords"][0]["value"], ["bronza davri", "O‘zbekiston"])
        self.assertTrue(r["reference_candidates"])
        self.assertIn("bronze_age", {x["value"] for x in r["period_mentions"]})

    def test_russian(self):
        r = b.bibliography(reader("Автор: А. Пример\nНазвание: Археология Средней Азии\nГод издания: 1985\nИздательство: Наука\nТип публикации: диссертация\nАннотация: Эпоха бронзы.\nКлючевые слова: Фергана, Ахсикент\nСписок литературы\n1. Пример 1980. Книга."))
        m = r["metadata_candidates"]
        self.assertEqual(m["year"][0]["value"], 1985)
        self.assertEqual(m["document_type"][0]["value"], "dissertation")
        self.assertIn("Central Asia", {x["value"] for x in r["geography_mentions"]})

    def test_missing_and_conflicting(self):
        r = b.bibliography(reader("Some text about the year 1830.\nYear: 2019\nYear: 2020\nISBN: 9780306406158"))
        self.assertEqual(r["metadata_candidates"]["authors"], [])
        self.assertEqual(r["metadata_candidates"]["isbn"], [])
        self.assertIn("title", r["unresolved_fields"])
        self.assertIn("Conflicting candidates: year", r["diagnostics"])
        self.assertTrue(any("Invalid ISBN" in x for x in r["diagnostics"]))

    def test_no_metadata_from_references(self):
        r = b.bibliography(reader("References\n1. A. Example. 1985.", "DOI: 10.1234/other\nTitle: Other book\n2. Example: Axsikent."))
        self.assertFalse(r["metadata_candidates"]["doi"])
        self.assertFalse(r["metadata_candidates"]["title"])
        self.assertFalse(r["geography_mentions"])

    def test_reference_cross_page(self):
        r = b.bibliography(reader("Bibliography\n[1] A. Example, 2000.", "Continuation of title\n[2] B. Example, 2001."))
        refs = r["reference_candidates"]
        self.assertEqual(len(refs), 2)
        self.assertEqual(refs[0]["segments"][1]["page"], 2)

    def test_evidence_exact(self):
        doc = reader("Title: Example study\nAbstract:\nFirst line\nSecond line\nKeywords: site, pottery")
        r = b.bibliography(doc)
        for entries in r["metadata_candidates"].values():
            for e in entries:
                lines = doc["pages"][e["page"]-1]["text"].splitlines()
                self.assertEqual(e["evidence"], "\n".join(lines[e["line_start"]-1:e["line_end"]]))
                self.assertEqual(e["status"], "NOT_VALIDATED")

    def test_bad_reader(self):
        r = reader("Title: Test")
        r["source_sha256"] = "broken"
        with self.assertRaises(ValueError):
            b.bibliography(r)
        r = reader("Title: A", "Title: B")
        r["pages"][1]["page"] = 1
        with self.assertRaises(ValueError):
            b.bibliography(r)

    def test_partial_reader(self):
        r = reader("Title: Example", "Authors: Made Up", status="partial")
        r["pages"][1]["status"] = "error"
        out = b.bibliography(r)
        self.assertEqual(out["extraction_status"], "partial")
        self.assertFalse(out["metadata_candidates"]["authors"])

    def test_isbn_checks(self):
        self.assertTrue(b.isbn_valid("0-306-40615-2"))
        self.assertTrue(b.isbn_valid("0-8044-2957-X"))
        self.assertFalse(b.isbn_valid("0-306-40615-9"))

    def test_title_page_patterns(self):
        r = b.bibliography(reader("А. А. Пример\nАРХЕОЛОГИЯ ДРЕВНИХ ГОРОДОВ ФЕРГАНЫ\nТашкент 1985"))
        m = r["metadata_candidates"]
        self.assertEqual(m["authors"][0]["method"], "initials_name_pattern")
        self.assertEqual(m["title"][0]["method"], "uppercase_subject_title_candidate")
        self.assertEqual(m["year"][0]["value"], 1985)

    def test_types(self):
        for text, value in [("Document type: excavation report","report"), ("Nashr turi: maqola","article"), ("Тип публикации: монография","monograph"), ("Document type: thesis","dissertation")]:
            self.assertEqual(b.bibliography(reader(text))["metadata_candidates"]["document_type"][0]["value"], value)

if __name__ == "__main__":
    unittest.main()
