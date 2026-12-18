import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageFont
from archaeomind import ocr_setup,phase2_reader as reader

class OCRSetupTests(unittest.TestCase):
    def test_missing_language_blocks(self):
        with patch.object(ocr_setup,"run",return_value="List of available languages\neng\nrus\nuzb_cyrl\n"):
            with self.assertRaisesRegex(RuntimeError,"uzb; no document"):
                ocr_setup.check()
    def test_explicit_subset_and_duplicates(self):
        with patch.object(ocr_setup,"run",return_value="eng\nrus\n"):
            self.assertEqual(ocr_setup.check("rus+eng"),["rus","eng"])
        with self.assertRaises(ValueError): ocr_setup.check("rus+rus")
        with self.assertRaises(ValueError): ocr_setup.check("eng+../x")
    def test_language_dir(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{},clear=False),patch.object(ocr_setup,"run",return_value="eng\n"):
            self.assertEqual(ocr_setup.check("eng",d),["eng"])
            self.assertEqual(os.environ["TESSDATA_PREFIX"],str(Path(d).resolve()))
    def test_real_multilingual_ocr(self):
        samples={
            "eng":("Ancient settlement and archaeological pottery","settlement"),
            "rus":("Археология древнего городища и керамика","археология"),
            "uzb":("Arxeologik yodgorlik va qadimgi shahar","yodgorlik"),
            "uzb_cyrl":("Археологик ёдгорлик ва қадимги шаҳар","ёдгорлик"),
        }
        for lang,(sample,expected) in samples.items():
            with self.subTest(lang=lang):
                try: ocr_setup.check(lang)
                except RuntimeError:
                    if os.environ.get("REQUIRE_ALL_OCR_LANGS")=="1": raise
                    self.skipTest("OCR pack unavailable locally: "+lang)
                with tempfile.TemporaryDirectory() as d:
                    im=Image.new("RGB",(1800,300),"white")
                    font=ImageFont.truetype("DejaVuSans.ttf",52)
                    ImageDraw.Draw(im).text((40,60),sample,fill="black",font=font)
                    p=Path(d)/"scan.png";im.save(p)
                    result=reader.recognize(p,lang,30)
                    self.assertIn(expected,result.casefold(),result)

if __name__=="__main__":unittest.main()
