import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf
from PIL import Image, ImageDraw, ImageFont
from archaeomind import phase2_reader as reader

EN = "The archaeological research and excavation of the ancient settlement were carried out with evidence from pottery and the site."
UZ = "Ushbu qadimgi yodgorlik va arxeologik tadqiqot haqida ma'lumot uchun topilgan asr bo'yicha."
RU = "В исследование были включены археологические памятники и материалы раскопки древний века."

class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_languages(self):
        for text, code in [(EN, "en"), (UZ, "uz"), (RU, "ru"), ("Ушбу қадимги ёдгорлик ва археологик тадқиқот ҳақида маълумот учун", "uz"), ("123", "und")]:
            self.assertEqual(reader.language(text)["code"], code, text)

    def test_mixed_and_unknown(self):
        self.assertEqual(reader.language("the and of va uchun bilan")["code"], "mul")
        self.assertEqual(reader.language("alpha bravo charlie delta echo")["code"], "und")

    def test_native_pdf(self):
        path = self.root / "native.pdf"
        with pymupdf.open() as doc:
            for i in range(2):
                page = doc.new_page()
                page.insert_textbox(pymupdf.Rect(30, 30, 560, 500), EN)
            doc.save(path)
        before = reader.sha256(path)
        result = reader.read_document(path, "eng")
        self.assertEqual(result["status"], "ok")
        self.assertEqual([p["page"] for p in result["pages"]], [1, 2])
        self.assertTrue(all(p["method"] == "native" for p in result["pages"]))
        self.assertEqual(result["source_sha256"], before)
        self.assertEqual(reader.sha256(path), before)

    @unittest.skipUnless(shutil.which("tesseract"), "Tesseract missing")
    def test_real_scan_ocr(self):
        path = self.root / "scan.pdf"
        img = Image.new("RGB", (1700, 1000), "white")
        font = ImageFont.truetype("DejaVuSans.ttf", 46)
        ImageDraw.Draw(img).multiline_text((70, 80), "The archaeological research and excavation\nof the ancient settlement were carried out\nwith evidence from pottery and the site.", fill="black", font=font, spacing=20)
        image_path = self.root / "scan.png"
        img.save(image_path)
        with pymupdf.open() as doc:
            p = doc.new_page(width=850, height=500)
            p.insert_image(p.rect, filename=str(image_path))
            doc.save(path)
        result = reader.read_document(path, "eng")
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(result["pages"][0]["method"], "ocr")
        self.assertIn("archaeological", result["pages"][0]["text"].lower())
        self.assertEqual(result["pages"][0]["language"]["code"], "en")

    def test_missing_ocr_pack(self):
        with patch.object(reader, "run", return_value="List of available languages\neng\n"):
            with self.assertRaisesRegex(RuntimeError, "uzb"):
                reader.recognize(self.root / "dummy.png", "eng+uzb", 2)

    def test_ocr_failure_preserves_native(self):
        with patch.object(reader, "recognize", side_effect=RuntimeError("test")):
            p = reader.page_result(1, "short text", lambda: self.root / "image", "eng", 1)
        self.assertEqual(p["status"], "partial")
        self.assertEqual(p["text"], "short text")

    def test_corrupt_pdf(self):
        path = self.root / "bad.pdf"
        path.write_bytes(b"not pdf")
        self.assertEqual(reader.read_document(path, "eng")["status"], "error")

    def test_page_limit(self):
        path = self.root / "many.pdf"
        with pymupdf.open() as doc:
            doc.new_page()
            doc.new_page()
            doc.save(path)
        r = reader.read_document(path, "eng", max_pages=1)
        self.assertEqual(r["status"], "error")
        self.assertEqual(r["pages"], [])

    def test_djvu_adapter(self):
        path = self.root / "sample.djvu"
        path.write_bytes(b"mock")
        with patch.object(reader, "run", side_effect=["2", EN, EN]):
            r = reader.read_document(path, "eng")
        self.assertEqual(r["status"], "ok")
        self.assertEqual(len(r["pages"]), 2)

    @unittest.skipUnless(all(shutil.which(x) for x in ("c44", "djvused", "djvutxt", "ddjvu", "tesseract")), "DjVuLibre tools missing")
    def test_real_djvu_scan(self):
        image = Image.new("RGB", (1700, 1000), "white")
        font = ImageFont.truetype("DejaVuSans.ttf", 46)
        ImageDraw.Draw(image).multiline_text((70, 80), "The archaeological research and excavation\nof the ancient settlement were carried out\nwith evidence from pottery and the site.", fill="black", font=font, spacing=20)
        ppm = self.root / "sample.ppm"
        path = self.root / "sample.djvu"
        image.save(ppm)
        reader.run(["c44", str(ppm), str(path)], 120)
        result = reader.read_document(path, "eng")
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(result["pages"][0]["method"], "ocr")
        self.assertIn("archaeological", result["pages"][0]["text"].lower())

    @unittest.skipUnless(shutil.which("soffice") or shutil.which("libreoffice"), "LibreOffice missing")
    def test_docx_rendering(self):
        from docx import Document
        path = self.root / "sample.docx"
        doc = Document()
        doc.add_paragraph(EN)
        doc.save(path)
        r = reader.read_document(path, "eng")
        self.assertEqual(r["status"], "ok", r)
        self.assertEqual(r["page_number_basis"], "libreoffice_rendered_pdf")
        self.assertIn("archaeological", r["pages"][0]["text"])

    @unittest.skipUnless(shutil.which("soffice") or shutil.which("libreoffice"), "LibreOffice missing")
    def test_doc_rendering(self):
        from docx import Document
        path = self.root / "sample.docx"
        doc = Document()
        doc.add_paragraph(EN)
        doc.save(path)
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        reader.run([soffice, f"-env:UserInstallation={(self.root / 'profile').as_uri()}", "--headless", "--convert-to", "doc:MS Word 97", "--outdir", str(self.root), str(path)], 120)
        original = self.root / "sample.doc"
        self.assertTrue(original.exists())
        r = reader.read_document(original, "eng")
        self.assertEqual(r["status"], "ok", r)
        self.assertIn("archaeological", r["pages"][0]["text"])

if __name__ == "__main__":
    unittest.main()
