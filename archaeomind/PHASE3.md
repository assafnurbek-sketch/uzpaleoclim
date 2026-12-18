# ArchaeoMind III — bibliographic and scholarly classification

Standalone, offline program consuming the page-level JSON contract produced by
phase II. It does not import the phase II implementation, change Telegram
downloads, edit Drive originals, change the Uzbek site registry, or deploy
anything. The program can be reviewed and tested independently of PR #159.

## Eight covered tasks

1. Author candidates: explicit labels and recognizable initials + surname.
2. Publication title and year: explicit labels, limited uppercase title-line
   and copyright/imprint patterns. Arbitrary dates and filenames are not used.
3. DOI, ISBN, journal and publisher: candidate patterns and ISBN-10/13
   checksum validation. DOI registration and ISBN ownership are not verified.
4. Type: article, monograph, dissertation or report, where supported by explicit
   labels or standalone genre headings.
5. Abstract and keywords: page-local extraction from labelled sections.
6. Archaeological periods: multilingual vocabulary mentions (not date ranges).
7. Countries, regions, oases and sites: a small multilingual seed gazetteer.
   Mentions are not confirmed historical or geographic classifications; no
   automatic assignments or changes to the 220-site registry.
8. Bibliography: explicitly headed references, segmented lines and
   continuations across pages. No invented bibliographic entries.

All candidates are `NOT_VALIDATED`, with original source SHA-256, page basis,
page number, extracted-text line range and exact evidence. Missing and
conflicting fields are explicit; no external lookup, model, or paid API.
DOC/DOCX page numbering inherits the rendered PDF basis from phase II. A
failed reader page is skipped and reported as partial. No claim of corpus-wide
accuracy: labels and patterns need manual validation; unlabeled title pages,
multilingual spellings, complex layouts, OCR errors and incomplete references
can yield missing or incorrect candidates.

## Run

After a document has a completed Phase II JSON report, run from repo root:

```bash
python -m archaeomind.phase3_bibliography /path/to/derived/phase2/example.json \
  --output /path/to/derived/phase3/example.json
```

Output must be a new JSON path; keep it outside original download folders.
The tool preserves the reader-report SHA-256 as well as the original-source
digest. It does not modify inputs, start bulk jobs or fetch new data.

## Test

```bash
python -m unittest archaeomind.test_phase3_bibliography -v
```

The standalone synthetic tests cover all eight tasks in Uzbek, Russian and
English, source evidence, conflicts, invalid checksums, unreadable pages,
cross-page references, malformed reader data and absent metadata. No
dependencies beyond Python 3.10+ standard library.
