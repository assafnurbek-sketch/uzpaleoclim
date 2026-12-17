"""Copy reviewed legacy files from the pinned Drive archive to an inactive folder."""
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

from scripts.repository_data_store import digest, restore, safe_path, verify_file
from uzpac.science.quarantine_policy import QUARANTINED_CSV

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "docs/csv_quarantine_manifest.json"


def copy(*args):
    subprocess.run(["rclone", *args, "--retries", "4", "--timeout", "120s"], check=True)


def main():
    policy = json.loads(POLICY.read_text())
    remote, target = policy["source_archive"], policy["quarantine_archive"]
    with tempfile.TemporaryDirectory() as t:
        temp = Path(t)
        source, out = temp / "source", temp / "quarantine"
        source.mkdir()
        out.mkdir()
        for name in ("research.zip", "manifest.json"):
            copy("copyto", remote + "/" + name, str(source / name))
        manifest_path = source / "manifest.json"
        if digest(manifest_path) != policy["manifest_sha256"]:
            raise ValueError("Pinned archive manifest mismatch")
        manifest = json.loads(manifest_path.read_text())
        archive = source / "research.zip"
        restore(archive, manifest, None)
        rows = {r["path"]: r for r in manifest["files"]}
        selected = sorted(QUARANTINED_CSV)
        if set(selected) != {r["path"] for r in policy["files"]}:
            raise ValueError("Quarantine policy mismatch")
        with zipfile.ZipFile(archive) as z:
            for name in selected:
                dst = safe_path(out, name)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(z.read(name))
                verify_file(dst, rows[name])
        ledger = {"state": "QUARANTINED_UNVALIDATED", "source_manifest_sha256": policy["manifest_sha256"],
                  "files": [rows[p] for p in selected]}
        (out / "manifest.json").write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")
        copy("copy", str(out), target, "--immutable")
        copy("check", str(out), target, "--download")
        print(f"QUARANTINE_DRIVE_READBACK_VERIFIED {len(selected)} files", flush=True)


if __name__ == "__main__":
    main()
