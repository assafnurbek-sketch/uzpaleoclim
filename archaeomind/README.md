# ArchaeoMind — Phase II, tasks 1–3

An isolated offline reader; no Telegram, Drive migration, download scheduling,
production deployment, or changes to the phase I manifest. No paid API.
Inputs are opened read-only; results are separate UTF-8 JSON files.

## Setup
On Debian/Ubuntu or Colab, in a **separate worker/runtime** from the ongoing downloader:

```bash
sudo apt-get update
sudo apt-get install -y libreoffice-writer djvulibre-bin tesseract-ocr tesseract-ocr-eng tesseract-ocr-rus tesseract-ocr-uzb tesseract-ocr-uzb-cyrl fonts-dejavu-core
python -m pip install PyMuPDF Pillow python-docx
tesseract --list-langs
```

The optional FastText language classifier needs the local `fasttext` Python
package and a separately obtained `lid.176.ftz` or compatible model. No model is
automatically downloaded. Without it, conservative lexical rules recognize
some Uzbek (Latin and Cyrillic), Russian, English, Turkish, French and German
passages, abstaining on weak evidence. These rules and model predictions are
not calibrated probabilities; `und` = unknown, `mul` = possible mixed language.
Script/language labels are not scholarly validation.

## Run one document

From the repository root, in a separate process:

```bash
python -m archaeomind.phase2_reader "/path/to/originals/example.pdf" \
  --output "/path/to/derived/phase2/example.json"
```

Use a new report name outside the originals directory. Do not select files
still being downloaded. The default OCR packs are Uzbek Latin/Cyrillic, Russian,
and English. An explicit `--ocr-langs eng` is suitable only for known English
OCR. Missing packs are reported as errors, not silently replaced.
Optional `--fasttext-model /path/to/lid.176.ftz`.

Native text is preferred; pages with fewer than 60 alphabetic characters or
large embedded images also attempt OCR. The choice is based on alphabetic
character count, not measured OCR accuracy. Complex page layouts, captions,
tables, mixed-script pages, and damaged scans may require manual verification.
A PDF/DjVu retains original physical page indexing; DOC/DOCX pages are numbered
according to LibreOffice's generated PDF (not original print pagination).
Every report includes source SHA-256, page text, method, status, warnings,
language candidates, and the page numbering basis. Source changes detected
during processing abort reporting. Existing outputs cannot be overwritten.
A result with a failed or empty page is partial/error (exit status 2).

Third-party documents are untrusted: run in a restricted isolated worker,
without network or access to secrets; LibreOffice uses a temporary profile.
This module is not a security sandbox. No bulk collection run is started
by this PR. No new files are written in the ongoing originals folder.
Full corpus accuracy, multilingual OCR and mixed-language detection require
a representative hand-labelled sample in a later validation run.

## Tests

```bash
python -m unittest archaeomind.test_phase2_reader -v
```

Tests include generated native PDF, scanned PDF, DOC/DOCX conversion, DjVu
adapter and (when DjVuLibre is installed) actual DjVu OCR, lexical language
labels, corrupt input, missing language packs, and page limits.
