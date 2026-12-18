# ArchaeoMind Beta — safe UzPaC workspace

The /archaeomind route is linked from the existing home, main navigation and
research sidebar. It serves only a static workspace. There is no model
execution, corpus upload, external network call, database query, Drive
credential use, or paleoclimate integration from this route.

Open Phase II completed reader JSON files, Phase III bibliography JSON, and
III-A model_smoke.json or answer JSON using the file selector. Files are
read without uploading or storing them; the browser session loses them when
cleared or closed. Reader report SHA-256 is computed in the browser.
Search is local literal text search, not BGE semantic search. It includes
verified excerpts from linked bibliography reports; unresolved transformed
metadata values are not represented as facts. Use the page selector to see
text (not the PDF facsimile); partial/failed pages are clearly identified.
A generated AI citation is displayed only when its report hash, source
hash, page basis, exact source page and Unicode code-point offsets match
the imported reader report. It does not verify original OCR or scholarly
entailment. Invalid or unmatched citations are not displayed. The AI model
is not callable from this workspace; Colab can produce results separately.
All output remains NOT VALIDATED, even if the exact-text check passes.

No private catalog, document, Drive ID or model weight is committed.
Only select local files you are authorized to read. A new integration with
an authenticated backend and licensed/approved documents is required
before any server-side searchable library becomes publicly available.
No automated links to scientific calculations.

## Tests

    python -m unittest discover -s tests -p test_archaeomind_beta.py -v

The tests cover static handler, fail-closed missing assets, navigation,
Node.js citation checks and optional Chromium browser import/search/viewer.
The dedicated GitHub workflow installs Chromium for the end-to-end test.
