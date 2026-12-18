"""Offline, read-only ArchaeoMind ingestion (phase II tasks 1–3)."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

FORMATS = {".pdf", ".djvu", ".djv", ".doc", ".docx"}
OCR_DEFAULT = "uzb+uzb_cyrl+rus+eng"
# Conservative fallback, not a calibrated classifier. FastText is optional.
WORDS = {
    "uz": set("va uchun bilan bo‘yicha bo'lgan bo‘lgan yodgorlik yodgorliklar qadimgi asr tadqiqot topilgan o‘zbekiston o'zbekiston arxeologik ham ushbu mazkur bu haqida ва учун билан бўйича бўлган ёдгорлик ёдгорликлар қадимги аср тадқиқот топилган ўзбекистон археологик ҳам ушбу мазкур бу ҳақида".split()),
    "ru": set("и в на для по из это были является исследование археологические археологический памятник памятники раскопки древний века найдено материалы при также что как".split()),
    "en": set("the and of in for with from this were was are archaeological archaeology excavation excavations site sites research ancient settlement century pottery found evidence".split()),
    "tr": set("ve için ile bir bu olan olarak üzerinde araştırma arkeolojik kazı yerleşim antik bulgular yılında".split()),
    "fr": set("les des dans pour avec une aux est sont recherche archéologique fouilles site ancien siècle".split()),
    "de": set("und der die das den dem mit für von eine einer sind wurden archäologische ausgrabung funde siedlung jahrhundert".split()),
}


def language(text, model=None):
    normalized = text.casefold().replace("’", "‘").replace("'", "‘").replace("ʻ", "‘").replace("ʼ", "‘")
    tokens = re.findall(r"[^\W\d_]+(?:‘[^\W\d_]+)*", normalized)
    if len(tokens) < 5:
        return {"code": "und", "method": "insufficient_text", "candidates": []}
    if model is not None:
        labels, scores = model.predict(" ".join(text.split())[:20000], k=3)
        candidates = [{"code": x.removeprefix("__label__"), "score": float(y)} for x, y in zip(labels, scores)]
        if candidates and candidates[0]["score"] >= .75 and (len(candidates) == 1 or candidates[0]["score"] - candidates[1]["score"] >= .25):
            code = candidates[0]["code"]
        else:
            code = "und"
        return {"code": code, "method": "fasttext_uncalibrated", "candidates": candidates}
    scores = sorted(((code, len(set(tokens) & {w.replace("'", "‘") for w in words})) for code, words in WORDS.items()), key=lambda x: (-x[1], x[0]))
    candidates = [{"code": code, "distinct_word_hits": score} for code, score in scores if score]
    top, runner = scores[:2]
    code = "und"
    if top[1] >= 3 and top[1] >= runner[1] + 2:
        code = top[0]
    elif top[1] >= 3 and runner[1] >= 3:
        code = "mul"
    return {"code": code, "method": "lexical_heuristic_unvalidated", "candidates": candidates}


def run(args, timeout):
    if not shutil.which(args[0]):
        raise RuntimeError(f"Missing executable: {args[0]}")
    completed = subprocess.run(args, capture_output=True, timeout=timeout, check=True)
    return completed.stdout.decode("utf-8", errors="replace")


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def letters(text):
    return sum(c.isalpha() for c in text)


def recognize(image, langs, timeout):
    available = set(run(["tesseract", "--list-langs"], timeout).splitlines())
    missing = set(langs.split("+")) - available
    if missing:
        raise RuntimeError("Missing OCR language packs: " + ", ".join(sorted(missing)))
    return run(["tesseract", str(image), "stdout", "-l", langs, "--psm", "3"], timeout).strip()


def page_result(number, native, render, langs, timeout, model=None, force_ocr=False):
    result = {"page": number, "text": native, "method": "native", "status": "ok", "warnings": []}
    if letters(native) < 60 or force_ocr:
        try:
            ocr = recognize(render(), langs, timeout)
            if letters(ocr) > letters(native):
                result.update(text=ocr, method="ocr")
            elif native.strip():
                result["warnings"].append("OCR did not improve letter count; retained native text")
            else:
                result.update(text="", method="ocr", status="empty_or_unreadable")
        except Exception as exc:
            result.update(status="partial" if native.strip() else "error")
            result["warnings"].append(f"OCR failed: {type(exc).__name__}: {exc}")
    if not result["text"].strip() and result["status"] == "ok":
        result["status"] = "empty_or_unreadable"
    result["language"] = language(result["text"], model)
    return result


def read_pdf(path, work, langs, timeout, max_pages, model):
    import pymupdf
    with pymupdf.open(path) as doc:
        if doc.needs_pass:
            raise RuntimeError("Encrypted PDF requires password")
        if not 0 < len(doc) <= max_pages:
            raise RuntimeError("PDF page count outside permitted bounds")
        for i, page in enumerate(doc, 1):
            def render():
                # Bound pixels even for exceptionally large scanned sheets.
                scale = min(300 / 72, 3000 / max(page.rect.width, page.rect.height))
                dest = work / f"page-{i}.png"
                page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).save(dest)
                return dest
            try:
                native = page.get_text(sort=True).strip()
                # A scan with a small text header should not bypass OCR.
                dominant_image = any(pymupdf.Rect(img["bbox"]).intersect(page.rect).get_area() > .5 * page.rect.get_area() for img in page.get_image_info())
                yield page_result(i, native, render, langs, timeout, model, dominant_image)
            except Exception as exc:
                yield {"page": i, "text": "", "method": "none", "status": "error", "warnings": [str(exc)], "language": language("")}
            finally:
                (work / f"page-{i}.png").unlink(missing_ok=True)


def read_djvu(path, work, langs, timeout, max_pages, model):
    count = int(run(["djvused", str(path), "-e", "n"], timeout).strip())
    if not 0 < count <= max_pages:
        raise RuntimeError("DjVu page count outside permitted bounds")
    for i in range(1, count + 1):
        dest = work / f"page-{i}.ppm"
        def render():
            run(["ddjvu", "-format=ppm", f"-page={i}", "-size=3000x3000", str(path), str(dest)], timeout)
            return dest
        try:
            native_error = None
            try:
                native = run(["djvutxt", f"--page={i}", str(path)], timeout).strip()
            except Exception as exc:
                native, native_error = "", str(exc)
            result = page_result(i, native, render, langs, timeout, model)
            if native_error:
                result["warnings"].append("Embedded text unavailable: " + native_error)
            yield result
        finally:
            dest.unlink(missing_ok=True)


def read_document(source, langs=OCR_DEFAULT, timeout=120, max_pages=3000, model=None):
    source = Path(source).resolve(strict=True)
    suffix = source.suffix.lower()
    if suffix not in FORMATS or not source.is_file():
        raise ValueError("Unsupported or non-regular input")
    if timeout <= 0 or max_pages <= 0:
        raise ValueError("Timeout and page limit must be positive")
    initial = source.stat()
    digest = sha256(source)
    page_basis = "original"
    pages = []
    error = None
    with tempfile.TemporaryDirectory(prefix="archaeomind-") as directory:
        work = Path(directory)
        try:
            if suffix in {".doc", ".docx"}:
                page_basis = "libreoffice_rendered_pdf"
                # Use isolated profile and temp output; do not modify the source.
                soffice = "soffice" if shutil.which("soffice") else "libreoffice"
                run([soffice, f"-env:UserInstallation={(work / 'profile').as_uri()}", "--headless", "--convert-to", "pdf", "--outdir", str(work), str(source)], timeout)
                pdf = work / (source.stem + ".pdf")
                if not pdf.is_file():
                    raise RuntimeError("Office conversion produced no PDF")
                pages.extend(read_pdf(pdf, work, langs, timeout, max_pages, model))
            elif suffix in {".djvu", ".djv"}:
                pages.extend(read_djvu(source, work, langs, timeout, max_pages, model))
            else:
                pages.extend(read_pdf(source, work, langs, timeout, max_pages, model))
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
    final = source.stat()
    if (initial.st_size, initial.st_mtime_ns, initial.st_ino) != (final.st_size, final.st_mtime_ns, final.st_ino) or sha256(source) != digest:
        raise RuntimeError("Input changed during processing; no report saved")
    codes = sorted({p["language"]["code"] for p in pages if p["language"]["code"] != "und"})
    status = "error" if not pages or all(p["status"] != "ok" for p in pages) else "partial" if error or any(p["status"] != "ok" for p in pages) else "ok"
    return {"schema_version": 1, "source_name": source.name, "source_sha256": digest, "source_size": initial.st_size, "format": suffix[1:], "status": status, "error": error, "page_number_basis": page_basis, "ocr_languages": langs, "languages_detected": codes, "pages": pages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="New JSON report outside the originals directory")
    parser.add_argument("--ocr-langs", default=OCR_DEFAULT)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--max-pages", type=int, default=3000)
    parser.add_argument("--fasttext-model", type=Path, help="Optional locally installed language identification model")
    args = parser.parse_args()
    model = None
    if args.fasttext_model:
        import fasttext
        model = fasttext.load_model(str(args.fasttext_model))
    output = args.output.resolve()
    if output.suffix.lower() != ".json" or output.exists() or output == args.source.resolve():
        parser.error("Output must be a new .json file")
    result = read_document(args.source, args.ocr_langs, args.timeout, args.max_pages, model)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation; cannot overwrite any existing report or original.
    with output.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"{result['status']}: {len(result['pages'])} pages -> {output}")
    return 0 if result["status"] == "ok" else 2


if __name__ == "__main__":
    raise SystemExit(main())
