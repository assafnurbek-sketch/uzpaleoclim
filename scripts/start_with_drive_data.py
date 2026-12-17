"""Opt-in hydration before application startup; missing or changed data is fatal."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from repository_data_store import ROOT, digest, restore
import json


def main():
    commit = os.environ.get("UZPAC_DATA_COMMIT", "")
    pin = os.environ.get("UZPAC_DATA_MANIFEST_SHA256", "")
    if not re.fullmatch(r"[a-f0-9]{40}", commit) or not re.fullmatch(r"[a-f0-9]{64}", pin):
        raise SystemExit("Data commit and manifest SHA-256 must be pinned")
    with tempfile.TemporaryDirectory(prefix="uzpac-data-") as tmp:
        target = Path(tmp)
        remote = f"UzPac:UzPaC/14_Repository_Data/{commit}"
        subprocess.run(["rclone", "copy", remote, tmp, "--checksum",
                        "--include", "manifest.json", "--include", "research.zip",
                        "--retries", "4", "--retries-sleep", "60s",
                        "--contimeout", "120s", "--timeout", "120s"], check=True)
        manifest_path = target / "manifest.json"
        if digest(manifest_path) != pin:
            raise SystemExit("Unexpected manifest SHA-256")
        manifest = json.loads(manifest_path.read_text())
        if manifest["commit"] != commit:
            raise SystemExit("Unexpected data commit")
        restore(target / "research.zip", manifest, ROOT)
    if sys.argv[1:] == ["--restore-only"]:
        return
    if sys.argv[1:]:
        raise SystemExit("Only --restore-only is supported")
    os.chdir(ROOT)
    os.execv(sys.executable, [sys.executable, str(ROOT / "app_web.py")])


if __name__ == "__main__":
    main()
