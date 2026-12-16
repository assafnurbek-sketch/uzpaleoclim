#!/usr/bin/env python3
"""Verify acquired archive files against the frozen manifest; no climate analysis."""
import argparse, hashlib, json, zipfile
from pathlib import Path
from collections import Counter
import csv, io

def verify(root):
    root=Path(root)
    m=json.loads((root/"source_acquisition_manifest.json").read_text())
    counts=Counter()
    for a in m["archives"]:
        p=root/a["filename"]
        assert hashlib.sha256(p.read_bytes()).hexdigest()==a["sha256"], p
        records=[s for s in m["sources"] if s.get("archive_file")==p.name]
        assert len(records)==a["source_count"]
        with zipfile.ZipFile(p) as z:
            assert z.testzip() is None
            assert sorted(z.namelist())==sorted(s["filename"] for s in records)
            for s in records:
                raw=z.read(s["filename"])
                assert len(raw)==s["bytes"]
                assert hashlib.sha256(raw).hexdigest()==s["sha256"]
                counts[s["source_group"]]+=1
    assert sum(counts.values())==68
    # TUSDB's actual join keys, not row ordering.
    with zipfile.ZipFile(root/"tusdb-raw.zip") as z:
        events=[]
        for i in [981858,981859,981860,981864]:
            lines=z.read(f"PANGAEA-{i}.txt").decode("utf-8-sig").splitlines()
            start=next(j for j,l in enumerate(lines) if l.strip()=="*/")+1
            rows=list(csv.DictReader(lines[start:],delimiter="\t"))
            keys={r["Event"] for r in rows}
            assert len(keys)==len(rows)==95
            events.append(keys)
        assert all(keys==events[0] for keys in events)
    return dict(counts)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive_dir",type=Path);args=p.parse_args()
    print(json.dumps(verify(args.archive_dir),indent=2))
