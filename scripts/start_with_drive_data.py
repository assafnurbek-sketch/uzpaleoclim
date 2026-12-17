"""Opt-in hydration before application startup; missing or changed data is fatal."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import json

# Support both the documented direct script invocation and python -m.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.repository_data_store import digest, restore
from uzpac.api.drive_read import service_reader


def hydrate(commit, pin, verify_only=False):
    if not re.fullmatch(r"[a-f0-9]{40}", commit) or not re.fullmatch(r"[a-f0-9]{64}", pin):
        raise SystemExit("Data commit and manifest SHA-256 must be pinned")
    with tempfile.TemporaryDirectory(prefix="uzpac-data-") as tmp:
        target = Path(tmp)
        manifest_path = target / "manifest.json"
        root_id = os.environ.get("UZPAC_REPOSITORY_DRIVE_FOLDER_ID")
        if root_id:
            config = os.environ.get("UZPAC_DRIVE_READ_CONFIG")
            if not config:
                raise SystemExit("Missing read-only Drive credential file")
            with service_reader(config, root_id) as reader:
                reader.copy_path(commit + "/manifest.json", manifest_path, 8 * 1024 * 1024)
                manifest = check_manifest(manifest_path, commit, pin)
                reader.copy_path(commit + "/research.zip", target / "research.zip",
                                 1024 * 1024 * 1024, manifest["archive_bytes"])
        else:
            remote = f"UzPac:UzPaC/14_Repository_Data/{commit}"
            subprocess.run(["rclone", "copy", remote, tmp, "--checksum",
                            "--include", "manifest.json", "--include", "research.zip",
                            "--retries", "4", "--retries-sleep", "60s",
                            "--contimeout", "120s", "--timeout", "120s"], check=True)
            manifest = check_manifest(manifest_path, commit, pin)
        restore(target / "research.zip", manifest, None if verify_only else ROOT)
    print("UZPAC_DRIVE_REPOSITORY_VERIFIED", commit, flush=True)


def check_manifest(path, commit, pin):
    if digest(path) != pin:
        raise SystemExit("Unexpected manifest SHA-256")
    manifest = json.loads(path.read_text())
    if (manifest["commit"] != commit or type(manifest["archive_bytes"]) is not int
            or not 0 < manifest["archive_bytes"] <= 1024 * 1024 * 1024):
        raise SystemExit("Unexpected data commit or archive size")
    return manifest


def main():
    args = sys.argv[1:]
    if args not in ([], ["--restore-only"], ["--verify-only"]):
        raise SystemExit("Only --restore-only or --verify-only is supported")
    try:
        hydrate(os.environ.get("UZPAC_DATA_COMMIT", ""),
                os.environ.get("UZPAC_DATA_MANIFEST_SHA256", ""),
                verify_only=args == ["--verify-only"])
    except Exception:
        raise SystemExit("Pinned Drive archive unavailable or invalid; no app startup") from None
    if args:
        return
    os.chdir(ROOT)
    os.execv(sys.executable, [sys.executable, str(ROOT / "app_web.py")])


if __name__ == "__main__":
    main()
