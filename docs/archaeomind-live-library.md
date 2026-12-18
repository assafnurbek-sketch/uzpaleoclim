# ArchaeoMind private live library (Beta)

The public UzPaC beta links to the private loopback workspace. It never obtains
Drive credentials, catalogs, texts, original files, or model outputs.
The local worker only reads the mounted Drive originals folder; its cache and
SQLite index are private and separate. No change to Telegram ingestion, its
manifest, Drive sharing, existing OCR files, ERA5, or Render settings.

## Start after the models and Drive are available

Use Google Drive for Desktop mounted on the user's own computer (or a read-only
rclone mount, or a mounted Drive directory on a machine with a private browser).
On macOS locate the actual originals directory in Finder, then copy its path.
Use the same local BGE-M3 and Qwen3 safetensors model snapshots as phase III-A.
No paid API, remote inference, or automatic model download. CPU may be slow;
use an appropriate GPU with sufficient memory if available.

Install in an isolated Python environment:

    python -m venv .venv-archaeomind
    source .venv-archaeomind/bin/activate
    python -m pip install -r archaeomind/requirements-phase3a.txt
    python -m pip install numpy Pillow
    # Install Poppler, Tesseract with uzb/uzb_cyrl/rus/eng language packs,
    # DjVuLibre and LibreOffice using the platform's package manager.

Then from the repository root:

    python -m archaeomind.live_library \
      --source "/actual/mounted/ArchaeoMind/originals" \
      --state "$HOME/.archaeomind-private" \
      --bge "/actual/local/bge-m3" \
      --qwen "/actual/local/Qwen3-1.7B" \
      --device cpu --dtype float32 --interval 120 --batch 3

Open http://127.0.0.1:8765 or click the private library link in UzPaC.
Do not expose port 8765 on the internet or use a public Colab tunnel.
Colab's loopback is not the laptop's loopback: a worker there needs an
independently secured private deployment/connection, not a public tunnel.
A mounted directory is required; the browser's Drive connector cannot supply
credentials to the deployed service. A Drive Desktop mount should be
readable and not modify the source. Keep originals accessible while indexing.

## Operation

- New/changed supported regular files are observed and must appear stable for
  at least 60 seconds. Copies are checked against source SHA-256 before
  ingestion; incomplete/changed inputs are retried, not indexed. Max three
  documents per scan by default. Existing content hashes are deduplicated.
- A SQLite transaction commits all text chunks and normalized local BGE vectors
  for a readable document. Documents no longer observed in a successful scan
  are hidden rather than deleted; cache persists for recovery. No writes in
  Drive originals. Retry state is visible; empty/failed documents are not
  represented as processed. Do not run multiple workers against one state DB.
- BGE semantic search uses exact cosine ranking in bounded-memory blocks.
  Qwen uses the existing citation-only Phase III-A schema, verifies source
  hash, page, codepoint offsets and exact extracted quote. Authorship/title/year
  are labeled source excerpts or unresolved, not certified bibliographic data.
- PDF/DjVu page images use local renderers; Word uses converted page text and
  original download (no facsimile); partial OCR is excluded from evidence.
- All research output remains NOT VALIDATED. Relevance, OCR accuracy,
  50-document evaluation, runtime/capacity and actual Drive read are not
  established by synthetic unit tests. Large-scale performance is not yet
  benchmarked. Indexing starts only after the local worker is configured.

## Privacy / deployment

Binding is fixed to 127.0.0.1. Host/origin checks prevent remote website
cross-origin requests, no CORS, no public API, no credential stored in Git.
Local files are private to the OS user's account. A remote multi-user service
requires separate authentication/authorization, per-user corpus licensing,
TLS and security review. Do not expose this service as-is on Render.

## Tests

    python -m unittest archaeomind.test_live_library -v

Synthetic embedding/generation test doubles exercise synchronization,
deduplication, persistence, original checksum, exact quote handling and
local HTTP protection. They do not prove model accuracy.

### OCR-language readiness

The worker now fails before loading AI models or indexing files if default
OCR languages (uzb, uzb_cyrl, rus, eng) are not installed. Check first:

    python -m archaeomind.ocr_setup

For a private, locally unpacked Tesseract data directory:

    python -m archaeomind.ocr_setup --tessdata-dir /actual/tessdata

Pass the same `--tessdata-dir` to the worker. A deliberate restricted
`--ocr-langs rus+uzb_cyrl+eng` is possible for known Cyrillic/English documents
but is not a full multilingual corpus configuration. No silent fallback.

The dedicated CI installs distro language packages, tests actual OCR of
synthetic Latin Uzbek, Cyrillic Uzbek, Russian and English text, and archives
only the redistributable traineddata and checksums; no research sources.
