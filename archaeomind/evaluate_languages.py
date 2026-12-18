"""Run all directed language pairs, with separate Uzbek scripts."""
import json
import hashlib
from pathlib import Path
import numpy as np
from archaeomind.parallel_cases import LANGS, QUERIES, DOCS
from archaeomind.phase3a_intelligence import expand_query


def unit(encode, texts):
    a = np.asarray(encode(texts), dtype=float)
    if a.ndim != 2 or len(a) != len(texts) or not np.isfinite(a).all():
        raise ValueError("Invalid embeddings")
    norms = np.linalg.norm(a, axis=1, keepdims=True)
    if not np.all(np.isfinite(norms) & (norms > 0)):
        raise ValueError("Invalid norms")
    return a / norms


def metrics(scores):
    if scores.ndim != 2 or scores.shape[0] != scores.shape[1] or not scores.size:
        raise ValueError("Expected one paired passage per query")
    # Count ties against the system, so a constant encoder cannot win.
    ranks = (scores >= scores.diagonal()[:, None]).sum(axis=1)
    return dict(n=len(ranks), hits=int((ranks == 1).sum()), recall1=float(np.mean(ranks == 1)),
                recall5=float(np.mean(ranks <= 5)), mrr=float(np.mean(1 / ranks)), ranks=ranks.tolist())


def evaluate(encode):
    result = {}
    docs = [unit(encode, list(column)) for column in zip(*DOCS)]
    for i, lang in enumerate(LANGS):
        questions = [row[i] for row in QUERIES]
        modes = {"original": unit(encode, questions),
                 "expanded": unit(encode, list(map(expand_query, questions)))}
        for j, target in enumerate(LANGS):
            if lang[:2] == target[:2]:
                continue
            pair = lang + "->" + target
            record = {k: metrics(v @ docs[j].T) for k, v in modes.items()}
            record["regressions"] = [q for q, a, b in zip(questions, record["original"]["ranks"],
                                     record["expanded"]["ranks"]) if b > a]
            result[pair] = record
    return result


if __name__ == "__main__":
    import sys
    from archaeomind.phase3a_local import BGE
    model = BGE(Path(sys.argv[1]), "cpu")
    report = dict(status="SYNTHETIC_ONLY", model=model.identity, pairs=evaluate(model.encode),
                  hashes={f: hashlib.sha256(Path(__file__).with_name(f).read_bytes()).hexdigest()
                          for f in ("parallel_cases.py", "archaeology_lexicon.json", "phase3a_intelligence.py")})
    Path("scores.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    for pair, row in report["pairs"].items():
        print(pair, *(row[m]["hits"] for m in ("original", "expanded")), row["regressions"])
