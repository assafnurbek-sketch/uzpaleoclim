"""Fail-closed OCR language preflight (no network, no silent fallback)."""
from __future__ import annotations
import argparse
import os
import re
from pathlib import Path
from archaeomind.phase2_reader import OCR_DEFAULT, run

def check(langs=OCR_DEFAULT, directory=None):
    requested=langs.split("+")
    if len(set(requested))!=len(requested) or any(not re.fullmatch(r"[a-z][a-z0-9_]*", x) for x in requested):
        raise ValueError("Invalid or duplicate OCR language codes")
    if directory is not None:
        p=Path(directory).expanduser().resolve(strict=True)
        if not p.is_dir():
            raise ValueError("Tessdata directory is not a directory")
        os.environ["TESSDATA_PREFIX"]=str(p)
    available=set(run(["tesseract","--list-langs"],30).splitlines())
    missing=sorted(set(requested)-available)
    if missing:
        raise RuntimeError("Missing OCR language packs: "+", ".join(missing)+"; no document indexing started")
    return requested

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--langs",default=OCR_DEFAULT)
    parser.add_argument("--tessdata-dir",type=Path)
    args=parser.parse_args()
    try:
        print("OCR_READY: "+ "+".join(check(args.langs,args.tessdata_dir)))
    except (ValueError,RuntimeError,OSError) as exc:
        parser.exit(2,str(exc)+"\n")

if __name__=="__main__": main()
