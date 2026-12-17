"""Version tracked research inputs and restore them without changing Git history."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# Direct script invocation must also find the shared policy.
import sys
sys.path.insert(0, str(ROOT))
from uzpac.science.quarantine_policy import is_quarantined
PAYLOAD_SUFFIXES = {".csv", ".tsv", ".json", ".jsonl", ".geojson", ".txt", ".dat",
                    ".nc", ".nc4", ".tif", ".tiff", ".grib", ".grib2", ".xlsx",
                    ".xls", ".zip", ".gz", ".parquet", ".npy", ".npz", ".pkl",
                    ".shp", ".dbf", ".gpkg", ".sqlite", ".pdf", ".rar"}
RESEARCH_DIRS = {"data", "results", "reports", "artifacts", "datasets", "outputs"}
KEEP_WORDS = ("manifest", "schema", "registry", "catalog", "metadata", "provenance",
              "readme", "license", "contract", "inventory", "source", "policy")
CODE_SUFFIXES = {".py", ".js", ".css", ".html", ".yml", ".yaml", ".toml", ".md",
                 ".sh", ".rst", ".sql", ".ipynb"}


def safe_path(root, name):
    rel = PurePosixPath(name)
    if (rel.is_absolute() or "\\" in name or any(x in (".", "..", ".git") for x in rel.parts)
            or not rel.parts or str(rel) != name or any(ord(x) < 32 for x in name)):
        raise ValueError(f"Unsafe path: {name!r}")
    path = root.joinpath(*rel.parts)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path outside root: {name!r}")
    return path


def classification(name):
    p = PurePosixPath(name)
    suffix = p.suffix.lower()
    if p.parts[0] in {"tests", ".github", "uzpac", "scripts"}:
        return "keep_code_or_fixture"
    if suffix in CODE_SUFFIXES:
        return "keep_code_or_documentation"
    if p.parts[0] in RESEARCH_DIRS or suffix in PAYLOAD_SUFFIXES:
        if (any(k in p.name.lower() for k in KEEP_WORDS)
                or any(x in ("schemas", "contracts", "fixtures", "drive_archive",
                             "drive_research", "drive_store") for x in p.parts)
                or p.name.lower().startswith(("requirements", "package", "license"))):
            return "keep_metadata"
        if suffix in PAYLOAD_SUFFIXES and p.parts[0] in RESEARCH_DIRS:
            return "external_candidate"
        if suffix in PAYLOAD_SUFFIXES:
            return "review_external_candidate"
        return "review_research_file"
    return "keep_other"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(root):
    root = root.resolve()
    raw = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z", "--stage"])
    rows = []
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        header, name = entry.decode("utf-8").split("\t", 1)
        mode, git_sha, stage = header.split()
        if stage != "0":
            raise ValueError("Unmerged Git index")
        path = safe_path(root, name)
        if mode not in {"100644", "100755"} or not path.is_file() or path.is_symlink():
            raise ValueError(f"Unsupported tracked file: {name}")
        rows.append({"path": name, "bytes": path.stat().st_size,
                     "sha256": digest(path), "git_sha": git_sha, "mode": mode,
                     "kind": classification(name)})
    return sorted(rows, key=lambda x: x["path"])


def archived(row):
    return row["kind"] in {"keep_metadata", "external_candidate",
                           "review_external_candidate", "review_research_file"}


def verify_file(path, row):
    if (not path.is_file() or path.is_symlink() or path.stat().st_size != row["bytes"]
            or digest(path) != row["sha256"]):
        raise ValueError(f"File mismatch: {row['path']}")


def build(root, out):
    out.mkdir(parents=True, exist_ok=False)
    rows = inventory(root)
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if not re.fullmatch("[a-f0-9]{40}", commit):
        raise ValueError("Invalid source commit")
    archive = out / "research.zip"
    selected = [r for r in rows if archived(r)]
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for row in selected:
            path = safe_path(root, row["path"])
            info = zipfile.ZipInfo(row["path"])
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = int(row["mode"], 8) << 16
            with path.open("rb") as src, z.open(info, "w", force_zip64=True) as dst:
                shutil.copyfileobj(src, dst, 1048576)
    manifest = {"schema": 1, "commit": commit, "archive_sha256": digest(archive),
                "archive_bytes": archive.stat().st_size, "files": rows}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    restore(archive, manifest, None)
    candidates = [r for r in selected if r["kind"] == "external_candidate"]
    print(f"Tracked: {len(rows)}; research archive: {len(selected)} files, "
          f"{sum(r['bytes'] for r in selected)} bytes; external candidates: {len(candidates)}, "
          f"{sum(r['bytes'] for r in candidates)} bytes", flush=True)


def restore(archive, manifest, root, *, verification_stage=False):
    if archive.stat().st_size != manifest["archive_bytes"] or digest(archive) != manifest["archive_sha256"]:
        raise ValueError("Archive SHA-256 or length mismatch")
    rows = {r["path"]: r for r in manifest["files"] if archived(r)}
    if len(rows) != sum(archived(r) for r in manifest["files"]):
        raise ValueError("Duplicate manifest paths")
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as tmp:
        if len(z.namelist()) != len(rows) or set(z.namelist()) != set(rows):
            raise ValueError("Archive members differ from manifest")
        stage = Path(tmp)
        for info in z.infolist():
            row = rows[info.filename]
            if info.is_dir() or stat.S_ISLNK(info.external_attr >> 16) or info.file_size != row["bytes"]:
                raise ValueError("Unexpected ZIP member")
            path = safe_path(stage, info.filename)
            path.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst, 1048576)
            verify_file(path, row)
        if root is not None:
            # First validate every existing member. Never replace different local data.
            for row in rows.values():
                if is_quarantined(row["path"]) and not verification_stage:
                    continue
                dst = safe_path(root, row["path"])
                if dst.exists():
                    verify_file(dst, row)
            for row in rows.values():
                dst = safe_path(root, row["path"])
                if not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(safe_path(stage, row["path"]), dst)
                    dst.chmod(int(row["mode"], 8) & 0o777)
                verify_file(dst, row)
    print(f"Verified {len(rows)} archive members", flush=True)


def simulate(root, downloaded, candidate):
    manifest = json.loads((downloaded / "manifest.json").read_text())
    current = inventory(root)
    if current != manifest["files"]:
        raise ValueError("Checkout changed since inventory")
    candidate.mkdir(parents=True, exist_ok=False)
    omit = {r["path"] for r in current if r["kind"] == "external_candidate"}
    for row in current:
        if row["path"] in omit:
            continue
        p = safe_path(candidate, row["path"])
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(safe_path(root, row["path"]), p)
    print(f"Code-only simulation omitted {len(omit)} candidate paths", flush=True)
    restore(downloaded / "research.zip", manifest, candidate)
    for row in current:
        verify_file(safe_path(candidate, row["path"]), row)
    print(f"Restored checkout: {len(current)} exact SHA-256 matches", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    sub = parser.add_subparsers(dest="command", required=True)
    build_p = sub.add_parser("build")
    build_p.add_argument("out", type=Path)
    sim = sub.add_parser("simulate")
    sim.add_argument("downloaded", type=Path)
    sim.add_argument("candidate", type=Path)
    fetch = sub.add_parser("restore")
    fetch.add_argument("downloaded", type=Path)
    fetch.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    if args.command == "build":
        build(args.root, args.out)
    elif args.command == "simulate":
        simulate(args.root, args.downloaded, args.candidate)
    else:
        path = args.downloaded / "manifest.json"
        if digest(path) != args.manifest_sha256:
            raise ValueError("Manifest is not the pinned version")
        restore(args.downloaded / "research.zip", json.loads(path.read_text()), args.root)


if __name__ == "__main__":
    main()
