# III-A: offline citation-first scientific intelligence

This branch is independent of the downloader and earlier branches. It consumes
the completed phase II reader JSON contract; no source files or Drive
directories are changed. Index and results must be in a separate worker
directory. Do not run transformers on Render or the active downloader.

## Model choice and setup

Pilot candidates: Qwen3-1.7B first (lower memory), then Qwen3-4B on a worker
with sufficient RAM/GPU. Use the same frozen gold set to compare both;
do not choose a larger model based on unmeasured quality. Local snapshots
of Qwen and BAAI/bge-m3 are required (model configuration, tokenizer, and
safetensors). No weights are downloaded or distributed by this branch.
No live inference or paid API is used. Use a fresh separate Python environment:
```bash
python -m pip install -r archaeomind/requirements-phase3a.txt
```
For CPU float32, budget enough RAM for both models and index concurrently;
prefer a suitable dedicated GPU worker or a high-memory CPU worker.
Model weights and configuration are fingerprinted for reproducibility.
The code requires explicitly pre-staged local-only models, disables remote
code, and uses no Qdrant Cloud or external inference endpoint.

Primary documentation:
- https://huggingface.co/Qwen/Qwen3-1.7B
- https://huggingface.co/Qwen/Qwen3-4B
- https://huggingface.co/BAAI/bge-m3
- https://qdrant.tech/documentation/quick_start/

## Ten tasks: implementation scope

1. Local Qwen3 reader adapter (1.7B/4B candidates; model benchmark pending).
2. BGE-M3 dense semantic search (1024-dimensional normalized embeddings).
3. Persistent local Qdrant collection; deterministic chunk IDs; no overwrite.
4. Seed multilingual archaeological ontology and exact synonym expansion.
5. Page-bounded overlapping segments, original extracted-text offsets and hashes.
6. RAG evidence selector: query -> semantic retrieval -> local Qwen -> evidence.
7. Citation engine (source name, source SHA, physical/rendered page, exact quote).
8. Citation validator reopens the original reader report and reconstructs the
   page and chunk. It validates extraction integrity, NOT OCR accuracy,
   bibliographic author identity, relevance or scholarly entailment.
9. Fail-closed evidence-only outputs: no free-form generated conclusions or
   fabricated citations; unknown IDs, altered quotes and malformed outputs are
   rejected. Empty evidence is explicit. Document text is treated as untrusted.
   Prompt injection is still a risk to retrieval relevance; no external actions
   are available to the model. Human interpretation and independent provenance
   review remain required.
10. A frozen real independent benchmark runner. **No measured accuracy until
    actual models, completed OCR reports and human-labelled gold are available.**

This is an extractive RAG baseline, not a fully validated scholarly synthesis
engine. The model chooses verbatim passages; it does not output independently
generated conclusions. The bibliography candidates from phase III must still be
verified against the source before rendering a publication-quality citation.

## Run

```bash
python -m archaeomind.phase3a_local \
 --bge /models/bge-m3 --reports /isolated/phase2_reports \
 --index /isolated/phase3a_index --device cuda --dtype bfloat16 build

python -m archaeomind.phase3a_local \
 --bge /models/bge-m3 --reports /isolated/phase2_reports \
 --index /isolated/phase3a_index --device cuda --dtype bfloat16 ask \
 --qwen /models/Qwen3-1.7B --question "Axsikentdagi sug‘orish dalillari?" \
 --output /isolated/answer.json
```

Use CPU with float32 if the isolated worker has sufficient memory.
The same immutable index can be used to compare separate Qwen models.
The index path must be new at build time. The reader reports must remain
unchanged and available locally; failed or partial pages are not indexed.
The exact report set and embedding fingerprint are checked at query time.

## Real 50-document independent validation

Select a fixed, deduplicated and SHA-256 verified set of at least 50 real
archaeological documents across language, format, OCR and topic strata.
Metadata-only candidates cannot be counted as verified documents. Freeze
their phase II outputs before testing. An independent researcher should
mark positive gold questions (source SHA, exact extracted quote, original
or rendered page) and at least 10 negative/no-answer questions. Check actual
source pages, not only OCR text. Do not let the model create its own gold.
Gold shape (placeholder, not a real case):

```json
{"dataset_kind":"real_independent","cases":[
 {"question":"Human-authored question","expected":{"source_sha256":"<64 lowercase hex characters>","page":1,"quote":"Exact human-checked passage"}},
 {"question":"Human-authored unanswerable question","expected":null}
]}
```

```bash
python -m archaeomind.phase3a_local \
 --bge /models/bge-m3 --reports /isolated/phase2_reports \
 --index /isolated/phase3a_index --device cuda --dtype bfloat16 evaluate \
 --qwen /models/Qwen3-1.7B --gold /isolated/gold.json \
 --independently-annotated --output /isolated/benchmark-1.7b.json
```

Repeat with the same gold and Qwen3-4B, new output path. Human attestation
must only be given once independent labeling is complete. Gate: >=50
distinct positive source hashes, at least 80% documents with all their
positive evidence questions correct, >=10 negative cases all correctly
abstained, zero rejected/inconsistent citations, actual local backend.
The runner also reports retrieval recall and per-case outcomes. Passing
is an evidence-selection gate, not a general scientific accuracy score;
relevance, interpretation, bibliographic identity, OCR and independent
review of unsupported claims require more human evaluation before phase IV.

## Tests

```bash
python -m unittest archaeomind.test_phase3a -v
```
Synthetic tests exercise exact matching, tampering, malformed citations,
abstention, language vocabulary and gate constraints. Real Qdrant local
storage is additionally tested with deterministic dummy vectors when
qdrant-client is installed. No synthetic test is a model-quality benchmark.
