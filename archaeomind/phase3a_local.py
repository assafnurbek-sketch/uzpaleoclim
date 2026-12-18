"""Local BGE-M3 + Qdrant + Qwen3 integration; models must already exist on disk."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path

from archaeomind import phase3a_intelligence as core

COLLECTION = "archaeomind_passages_v1"
BACKEND = "qwen3_bge_m3_qdrant_local"


def model_identity(path, kind):
    path = Path(path).resolve(strict=True)
    config = json.loads((path / "config.json").read_text())
    expected = "qwen3" if kind == "qwen" else "xlm-roberta"
    if config.get("model_type") != expected:
        raise ValueError(f"Expected {expected} local model")
    weights = sorted(path.glob("*.safetensors"))
    if not weights:
        raise ValueError("Local safetensors weights required")
    files = sorted({*weights, *(x for x in path.rglob("*.json") if x.is_file()), *(x for x in path.rglob("*.model") if x.is_file())})
    digest = hashlib.sha256()
    for f in files:
        digest.update(str(f.relative_to(path)).encode() + b"\0")
        with f.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    return digest.hexdigest()


def offline():
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"


class BGE:
    def __init__(self, path, device):
        offline()
        self.identity = model_identity(path, "bge")
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(str(Path(path).resolve()), device=device,
                                         local_files_only=True, trust_remote_code=False)
        self.model.max_seq_length = 1024
        if self.model.get_sentence_embedding_dimension() != 1024:
            raise ValueError("Expected 1024-dimensional BGE-M3 embeddings")

    def encode(self, texts):
        vectors = self.model.encode(texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        return vectors.tolist()


class Qwen:
    def __init__(self, path, device, dtype):
        offline()
        self.identity = model_identity(path, "qwen")
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(str(Path(path).resolve()), local_files_only=True, trust_remote_code=False)
        self.model = AutoModelForCausalLM.from_pretrained(str(Path(path).resolve()), local_files_only=True, trust_remote_code=False,
                                                         use_safetensors=True, torch_dtype=getattr(torch, dtype)).to(device).eval()
        self.device = device
        self.parameter_count = sum(p.numel() for p in self.model.parameters())

    def generate(self, messages):
        inputs = self.tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True,
                                                    enable_thinking=False, return_dict=True, return_tensors="pt").to(self.device)
        if inputs["input_ids"].shape[-1] > 12000:
            raise ValueError("Prompt exceeds safe token limit")
        with self.torch.inference_mode():
            output = self.model.generate(**inputs, max_new_tokens=1200, do_sample=True, temperature=.7, top_p=.8, top_k=20,
                                         pad_token_id=self.tokenizer.eos_token_id)
        return self.tokenizer.decode(output[0][inputs["input_ids"].shape[-1]:], skip_special_tokens=True)


class LocalIndex:
    def __init__(self, path, embedder, create=False):
        from qdrant_client import QdrantClient, models
        self.models = models
        self.embedder = embedder
        self.path = Path(path)
        if create:
            self.path.mkdir(parents=True, exist_ok=False)
        else:
            meta = json.loads((self.path / "index_manifest.json").read_text())
            if meta["embedding_sha256"] != embedder.identity or meta["collection"] != COLLECTION:
                raise ValueError("Embedding identity or index schema mismatch")
        self.client = QdrantClient(path=str(self.path / "vectors"))
        if create:
            self.client.create_collection(collection_name=COLLECTION, vectors_config=models.VectorParams(size=1024, distance=models.Distance.COSINE))
        elif not self.client.collection_exists(COLLECTION):
            raise ValueError("Index collection missing")

    def add(self, chunks):
        vectors = self.embedder.encode([c.text for c in chunks])
        points = [self.models.PointStruct(id=c.chunk_id, vector=v, payload=asdict(c)) for c, v in zip(chunks, vectors, strict=True)]
        self.client.upsert(collection_name=COLLECTION, points=points, wait=True)

    def retrieve(self, question, top_k):
        vector = self.embedder.encode([question])[0]
        points = self.client.query_points(collection_name=COLLECTION, query=vector, limit=top_k, with_payload=True).points
        return [core.Chunk(**p.payload) for p in points]

    def close(self):
        self.client.close()


def write_new(path, data):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def build(index_path, reports, embedder):
    index = LocalIndex(index_path, embedder, create=True)
    count = 0
    batch = []
    try:
        for path in reports.values():
            for chunk in core.segment(path):
                batch.append(chunk)
                if len(batch) == 16:
                    index.add(batch)
                    count += len(batch)
                    batch.clear()
        if batch:
            index.add(batch)
            count += len(batch)
        if not count:
            raise ValueError("No complete readable passages; index left incomplete")
        write_new(Path(index_path) / "index_manifest.json", {"collection": COLLECTION, "embedding_sha256": embedder.identity,
                  "reader_report_sha256": sorted(reports), "chunks": count})
    finally:
        index.close()
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bge", type=Path, required=True, help="Local BGE-M3 snapshot directory")
    parser.add_argument("--reports", type=Path, required=True, help="Directory of completed phase II JSON reports")
    parser.add_argument("--index", type=Path, required=True, help="Separate local index directory")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--dtype", choices=["float32", "float16", "bfloat16"], default="float32")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build")
    ask = sub.add_parser("ask")
    ask.add_argument("--qwen", required=True, type=Path)
    ask.add_argument("--question", required=True)
    ask.add_argument("--output", required=True, type=Path)
    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("--qwen", required=True, type=Path)
    evaluate.add_argument("--gold", required=True, type=Path)
    evaluate.add_argument("--output", required=True, type=Path)
    evaluate.add_argument("--independently-annotated", action="store_true", help="Attest gold set was independently manually reviewed")
    args = parser.parse_args()
    reports = core.report_map(sorted(args.reports.glob("*.json")))
    if not reports:
        parser.error("No completed phase II reports")
    embedder = BGE(args.bge, args.device)
    if args.command == "build":
        print(f"Indexed {build(args.index, reports, embedder)} passages")
        return
    index = LocalIndex(args.index, embedder)
    try:
        saved = json.loads((args.index / "index_manifest.json").read_text())
        if set(saved["reader_report_sha256"]) != set(reports):
            raise ValueError("Reader report set differs from immutable index")
        qwen = Qwen(args.qwen, args.device, args.dtype)
        def run(question):
            return core.answer(question, index.retrieve, qwen.generate, reports)
        if args.command == "ask":
            result = run(args.question)
        else:
            result = core.evaluate(json.loads(args.gold.read_text()), run, BACKEND, args.independently_annotated)
        result["model_provenance"] = {"qwen_weights_sha256": qwen.identity, "qwen_parameters": qwen.parameter_count,
                                      "bge_weights_sha256": embedder.identity, "device": args.device, "dtype": args.dtype}
        write_new(args.output, result)
        print(result["status"])
    finally:
        index.close()


if __name__ == "__main__":
    main()
