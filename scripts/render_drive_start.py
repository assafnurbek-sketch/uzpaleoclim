"""Optional Render start command: perform read-only background audit, serve normally.

Production calculation remains unchanged. This is a staging/audit entrypoint,
not the code-only startup wrapper used after approved data removal.
"""
import json
import os
import runpy
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify():
    try:
        # Never accept the CI archive writer in this audit entrypoint.
        required = ("UZPAC_DRIVE_FOLDER_ID", "UZPAC_REPOSITORY_DRIVE_FOLDER_ID",
                    "UZPAC_DRIVE_READ_CONFIG", "UZPAC_DATA_COMMIT",
                    "UZPAC_DATA_MANIFEST_SHA256")
        if not all(os.environ.get(key) for key in required):
            raise RuntimeError("Missing read-only audit configuration")
        from scripts.verify_drive_runtime import audit
        from scripts.start_with_drive_data import hydrate
        result = audit()
        hydrate(os.environ["UZPAC_DATA_COMMIT"], os.environ["UZPAC_DATA_MANIFEST_SHA256"],
                verify_only=True)
        print("UZPAC_RENDER_DRIVE_AUDIT " + json.dumps(result, sort_keys=True), flush=True)
    except (Exception, SystemExit):
        print("UZPAC_RENDER_DRIVE_AUDIT FAILED (see configuration and pinned data)", flush=True)


if __name__ == "__main__":
    threading.Thread(target=verify, name="drive-readonly-audit", daemon=True).start()
    runpy.run_path(str(ROOT / "app_web.py"), run_name="__main__")
