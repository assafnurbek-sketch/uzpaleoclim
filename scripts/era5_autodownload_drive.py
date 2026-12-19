"""Non-destructive, attempt-keyed checkpoint store; no credentials in artifacts."""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

BASE = "UzPac:UzPaC/13_Automatic/era5-next50-resume-v1"
ROOT = Path("batch50")
FLAGS = ["--contimeout", "120s", "--timeout", "120s", "--retries", "3", "--low-level-retries", "3"]


def rc(*args):
    return subprocess.check_output(["rclone", *args, *FLAGS], text=True)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def receipt(path, run, attempt):
    return {"run_id": run, "attempt": attempt, "bytes": path.stat().st_size,
            "sha256": digest(path), "status": "VERIFIED"}


def safe_extract(archive, root):
    root.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        names = set()
        for item in z.infolist():
            p = PurePosixPath(item.filename)
            if (p.is_absolute() or ".." in p.parts or not p.parts or "\\" in item.filename
                    or item.filename in names or stat.S_ISLNK(item.external_attr >> 16)):
                raise ValueError("unsafe checkpoint member")
            names.add(item.filename)
            if not (p.parts[0] in ("audit.json", "state.json", "stations") or
                    re.fullmatch(r"group-(0[2-9]|1[01])", p.parts[0])):
                raise ValueError("unexpected checkpoint member")
        if sum(i.file_size for i in z.infolist()) > 4_000_000_000:
            raise ValueError("checkpoint exceeds extraction limit")
        z.extractall(root)


def restore(base, run, attempt):
    rc("mkdir", base)
    attempts = sorted(int(s.rstrip("/")) for s in rc("lsf", base, "--dirs-only").splitlines()
                      if s.rstrip("/").isdigit())
    if not attempts:
        print("No prior Drive checkpoint for this run; use verified seed if available.")
        rc("mkdir", base + "/" + str(attempt))
        return
    if attempts[-1] >= attempt:
        raise ValueError("current or later checkpoint exists; no duplicate acquisition")
    previous = attempts[-1]
    remote = base + "/" + str(previous)
    with tempfile.TemporaryDirectory() as d:
        archive = Path(d)/"checkpoint.zip"
        marker = json.loads(rc("cat", remote+"/VERIFIED.json"))
        rc("copyto", remote+"/checkpoint.zip", str(archive))
        if marker != receipt(archive, run, previous):
            raise ValueError("Drive checkpoint digest/size mismatch")
        with tempfile.TemporaryDirectory() as staging:
            safe_extract(archive, Path(staging))
            if not (Path(staging)/"audit.json").is_file():
                raise ValueError("checkpoint audit missing")
            shutil.copytree(staging, ROOT, dirs_exist_ok=True)
        print(f"RESTORE_VERIFIED attempt={previous} sha256={marker['sha256']}")
    # A pending directory makes any interrupted/unverified attempt fail closed on resume.
    rc("mkdir", base + "/" + str(attempt))


def save(base, run, attempt):
    if not (ROOT/"audit.json").is_file():
        raise ValueError("no audit to archive")
    remote = base + "/" + str(attempt)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"checkpoint.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            for p in sorted(ROOT.rglob("*")):
                if p.is_file() and not p.is_symlink() and not p.name.endswith((".tmp", ".part")):
                    z.write(p, p.relative_to(ROOT).as_posix())
        expected = receipt(path, run, attempt)
        # Read back the entire uploaded ZIP before publishing its receipt.
        rc("copyto", str(path), remote+"/checkpoint.zip", "--immutable")
        readback = Path(d)/"readback.zip"
        rc("copyto", remote+"/checkpoint.zip", str(readback))
        if receipt(readback, run, attempt) != expected:
            raise ValueError("Drive readback differs")
        marker = Path(d)/"VERIFIED.json"
        marker.write_text(json.dumps(expected, sort_keys=True))
        rc("copyto", str(marker), remote+"/VERIFIED.json", "--immutable")
        if json.loads(rc("cat", remote+"/VERIFIED.json")) != expected:
            raise ValueError("Drive receipt readback differs")
        Path("drive-checkpoint-receipt.json").write_text(json.dumps(expected, indent=2))
        print(f"DRIVE_CHECKPOINT_VERIFIED attempt={attempt} sha256={expected['sha256']} bytes={expected['bytes']}")


def main():
    run, attempt = int(os.environ["GITHUB_RUN_ID"]), int(os.environ["GITHUB_RUN_ATTEMPT"])
    base = BASE + "/" + str(run)
    {"restore": restore, "save": save}[sys.argv[1]](base, run, attempt)


if __name__ == "__main__":
    main()
