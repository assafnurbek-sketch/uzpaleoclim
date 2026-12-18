"""Private, incremental ArchaeoMind library. Drive input is strictly read-only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np
from archaeomind import phase2_reader as reader, phase3_bibliography as bib
from archaeomind import phase3a_intelligence as core

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources(path TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, observed REAL NOT NULL,
 report TEXT, state TEXT NOT NULL, retry REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS docs(hash TEXT PRIMARY KEY, source_hash TEXT NOT NULL, name TEXT NOT NULL,
 original TEXT NOT NULL, pages INTEGER NOT NULL, status TEXT NOT NULL, metadata TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks(id TEXT PRIMARY KEY, report TEXT NOT NULL, payload TEXT NOT NULL, vector BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS chunk_report ON chunks(report);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

def packed(v):
    a = np.asarray(v, dtype="<f4")
    if a.shape != (1024,) or not np.isfinite(a).all() or np.linalg.norm(a) <= 0:
        raise ValueError("Invalid embedding")
    return (a / np.linalg.norm(a)).astype("<f4").tobytes()

def stamp(p):
    s = p.stat()
    return f"{s.st_size}:{s.st_mtime_ns}:{s.st_ino}"

def metadata(report):
    result = {}
    pages = {p["page"]: p for p in report["pages"] if p["status"] == "ok"}
    candidates = bib.bibliography(report)["metadata_candidates"]
    for key in ("authors", "title", "year"):
        hits = []
        for e in candidates.get(key, []):
            p = pages.get(e["page"])
            if p and "\n".join(p["text"].splitlines()[e["line_start"]-1:e["line_end"]]) == e["evidence"]:
                hits.append({"excerpt": e["evidence"], "page": e["page"]})
        result[key] = hits[:5]
    return result

class Library:
    def __init__(self, source, state, embedder, generator=None, stable=60, limit=3, read=reader.read_document):
        self.source = Path(source).resolve(strict=True)
        self.state = Path(state).resolve()
        if not self.source.is_dir() or self.state == self.source or self.state.is_relative_to(self.source) or self.source.is_relative_to(self.state):
            raise ValueError("State must be outside Drive input")
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.state, 0o700)
        self.reports = self.state / "reports"
        self.originals = self.state / "originals"
        for p in (self.reports, self.originals):
            p.mkdir(mode=0o700, exist_ok=True)
        self.db = self.state / "library.sqlite"
        self.embedder, self.generator, self.read = embedder, generator, read
        self.stable, self.limit = stable, limit
        self.model_lock = threading.Lock()
        self.sync_lock = threading.Lock()
        self.last_scan = None
        self.sync_error = None
        with self.connect() as c:
            c.executescript(SCHEMA)
            existing = c.execute("SELECT value FROM settings WHERE key='embedding'").fetchone()
            if existing and existing[0] != embedder.identity:
                raise ValueError("Embedding changed: use new state directory")
            c.execute("INSERT OR IGNORE INTO settings VALUES ('embedding',?)", (embedder.identity,))

    def connect(self):
        c = sqlite3.connect(self.db, timeout=30)
        c.row_factory = sqlite3.Row
        return c

    def scan(self):
        if not self.sync_lock.acquire(blocking=False):
            return
        try:
            self._scan()
            self.last_scan = int(time.time())
            self.sync_error = None
        except Exception as e:
            self.sync_error = type(e).__name__
        finally:
            self.sync_lock.release()

    def _scan(self):
        now = time.time()
        # A failed directory walk must not mark everything missing.
        current = {}
        def failed(exc): raise exc
        for root, dirs, files in os.walk(self.source, onerror=failed, followlinks=False):
            dirs[:] = [d for d in dirs if not d.startswith(".") and not (Path(root)/d).is_symlink()]
            for name in files:
                p = Path(root)/name
                if name.startswith(".") or p.is_symlink() or p.suffix.lower() not in reader.FORMATS or not p.is_file():
                    continue
                current[str(p.relative_to(self.source))] = stamp(p)
        with self.connect() as c:
            rows = {r["path"]:r for r in c.execute("SELECT * FROM sources")}
            for path, fp in current.items():
                old = rows.get(path)
                if old is None or old["fingerprint"] != fp or old["state"] == "missing":
                    c.execute("INSERT OR REPLACE INTO sources VALUES (?,?,?,NULL,'pending',0)", (path, fp, now))
            for path in rows.keys() - current.keys():
                c.execute("UPDATE sources SET state='missing',report=NULL WHERE path=?", (path,))
            work = list(c.execute("SELECT * FROM sources WHERE state IN ('pending','retry') AND observed<=? AND retry<=? ORDER BY observed,path LIMIT ?", (now-self.stable,now,self.limit)))
        for row in work:
            try:
                digest = self.ingest(row["path"], row["fingerprint"])
                with self.connect() as c:
                    c.execute("UPDATE sources SET state='ready',report=? WHERE path=? AND fingerprint=?", (digest,row["path"],row["fingerprint"]))
            except Exception:
                with self.connect() as c:
                    c.execute("UPDATE sources SET state='retry',retry=? WHERE path=?", (time.time()+900,row["path"]))

    def ingest(self, rel, fp):
        p = self.source / rel
        if p.is_symlink() or not p.resolve(strict=True).is_relative_to(self.source) or stamp(p)!=fp:
            raise ValueError("Source changed")
        with tempfile.TemporaryDirectory(dir=self.state) as tmp:
            snapshot = Path(tmp)/p.name
            shutil.copyfile(p,snapshot)
            digest = reader.sha256(snapshot)
            if stamp(p)!=fp or reader.sha256(p)!=digest or stamp(p)!=fp:
                raise ValueError("Source changed during copy")
            with self.connect() as c:
                existing = c.execute("SELECT hash FROM docs WHERE source_hash=?", (digest,)).fetchone()
            if existing:
                return existing["hash"]
            report = self.read(snapshot)
            if report["source_sha256"] != digest or report["status"] not in {"ok","partial"}:
                raise ValueError("No readable source")
            raw = json.dumps(report,ensure_ascii=False,sort_keys=True).encode()
            rh = core.sha(raw)
            rp = self.reports / (rh+".json")
            rp.write_bytes(raw)
            original = self.originals / (digest+p.suffix.lower())
            os.replace(snapshot,original)
            chunks = list(core.segment(rp))
            if not chunks:
                raise ValueError("No readable passages")
            meta = metadata(report)
            # Transaction commits the entire document and all chunks atomically.
            with self.connect() as c:
                c.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?)", (rh,digest,p.name,original.name,len(report["pages"]),report["status"],json.dumps(meta,ensure_ascii=False)))
                for pos in range(0,len(chunks),16):
                    batch=chunks[pos:pos+16]
                    with self.model_lock:
                        vs=self.embedder.encode([x.text for x in batch])
                    c.executemany("INSERT INTO chunks VALUES (?,?,?,?)", [(x.chunk_id,rh,json.dumps(asdict(x),ensure_ascii=False),packed(v)) for x,v in zip(batch,vs,strict=True)])
            return rh

    def active_docs(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM docs WHERE hash IN (SELECT report FROM sources WHERE state='ready') ORDER BY name")]

    def status(self):
        docs=self.active_docs()
        with self.connect() as c:
            counts=dict(c.execute("SELECT state,count(*) FROM sources GROUP BY state").fetchall())
        return {"documents":len(docs),"pages":sum(d["pages"] for d in docs),"sources":counts,"last_scan":self.last_scan,"sync_error":self.sync_error,"ai":self.generator is not None,"status":"NOT_VALIDATED"}

    def catalog(self):
        return [{k:d[k] for k in ("hash","name","pages","status")} for d in self.active_docs()]

    def doc(self, rh):
        if not core.HEX.fullmatch(rh):
            raise ValueError("Invalid document ID")
        with self.connect() as c:
            d=c.execute("SELECT * FROM docs WHERE hash=? AND hash IN (SELECT report FROM sources WHERE state='ready')",(rh,)).fetchone()
        if not d: raise KeyError("Document unavailable")
        path=self.reports/(rh+".json")
        actual,report=core.load_report(path)
        if actual!=rh or report["source_sha256"]!=d["source_hash"]:
            raise ValueError("Report integrity mismatch")
        return d,report

    def page(self, rh, number):
        d,r=self.doc(rh)
        p=next(p for p in r["pages"] if p["page"]==number)
        return {"name":d["name"],"pages":[p["page"] for p in r["pages"]],"page":p,"page_basis":r["page_number_basis"],"metadata":json.loads(d["metadata"]),"source_sha256":d["source_hash"]}

    def original(self,rh):
        d,_=self.doc(rh)
        p=self.originals/d["original"]
        if reader.sha256(p)!=d["source_hash"]: raise ValueError("Original integrity mismatch")
        return p,d["name"]

    def retrieve(self,query,k):
        with self.model_lock:
            q=np.frombuffer(packed(self.embedder.encode([query])[0]),dtype="<f4")
        # Bounded-memory exact cosine retrieval, streaming blocks from disk.
        best=[]
        with self.connect() as c:
            cursor=c.execute("SELECT payload,vector FROM chunks WHERE report IN (SELECT report FROM sources WHERE state='ready')")
            while rows:=cursor.fetchmany(512):
                matrix=np.stack([np.frombuffer(r["vector"],dtype="<f4") for r in rows])
                scores=matrix@q
                best=sorted(best+[(float(score),r["payload"]) for score,r in zip(scores,rows)],key=lambda x:x[0],reverse=True)[:k]
        return [core.Chunk(**json.loads(p)) for _,p in best]

    def reports_map(self):
        return {d["hash"]:self.reports/(d["hash"]+".json") for d in self.active_docs()}

    def enrich(self,c):
        d,_=self.doc(c["reader_report_sha256"])
        c["metadata"]=json.loads(d["metadata"])
        return c

    def search(self, query):
        if not query.strip() or len(query)>2000: raise ValueError("Invalid query")
        reports=self.reports_map()
        out=[]
        for ch in self.retrieve(core.expand_query(query),10):
            core.verify_chunk(ch,reports)
            quote=ch.text[:800]
            if len(quote.strip())>=12: out.append(self.enrich(core.cite(ch,quote,reports)))
        return {"status":"SEMANTIC_RESULTS_NOT_VALIDATED","citations":out}

    def ask(self,question):
        if self.generator is None: raise ValueError("AI model not loaded")
        def generate(messages):
            with self.model_lock: return self.generator.generate(messages)
        result=core.answer(question,self.retrieve,generate,self.reports_map())
        result["citations"]=[self.enrich(c) for c in result["citations"]]
        return result

def main():
    from archaeomind.phase3a_local import BGE,Qwen
    from archaeomind.live_http import serve
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True,type=Path,help="Mounted Drive originals directory")
    p.add_argument("--state",required=True,type=Path,help="Private local index/cache outside Drive")
    p.add_argument("--bge",required=True,type=Path)
    p.add_argument("--qwen",type=Path)
    p.add_argument("--device",default="cpu")
    p.add_argument("--dtype",choices=["float32","float16","bfloat16"],default="float32")
    p.add_argument("--interval",type=int,default=120)
    p.add_argument("--batch",type=int,default=3)
    p.add_argument("--ocr-langs",default=reader.OCR_DEFAULT)
    p.add_argument("--tessdata-dir",type=Path)
    a=p.parse_args()
    if a.interval<60 or not 1<=a.batch<=10: p.error("Interval >=60 seconds; batch 1–10")
    from archaeomind.ocr_setup import check
    from functools import partial
    try:
        check(a.ocr_langs,a.tessdata_dir)
    except (ValueError,RuntimeError,OSError) as exc:
        p.error(str(exc))
    lib=Library(a.source,a.state,BGE(a.bge,a.device),Qwen(a.qwen,a.device,a.dtype) if a.qwen else None,limit=a.batch,read=partial(reader.read_document,langs=a.ocr_langs))
    def loop():
        while True:
            lib.scan()
            time.sleep(a.interval)
    threading.Thread(target=loop,daemon=True).start()
    serve(lib)

if __name__=="__main__": main()
