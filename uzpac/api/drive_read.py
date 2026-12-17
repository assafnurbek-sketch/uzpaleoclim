"""Optional server-side retrieval of pinned public tables only."""

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from contextlib import contextmanager
from threading import BoundedSemaphore

ROOT = Path(__file__).resolve().parents[2]
TABLES = {
    "terrain": "terrain_points.csv",
    "stations": "noaa_station_input.csv",
    "basins": "modern_basins.csv",
}
SLOT = BoundedSemaphore(1)


@contextmanager
def verified_table(key):
    if key not in TABLES:
        raise KeyError(key)
    config = os.environ.get("UZPAC_DRIVE_READ_CONFIG")
    if not config or not Path(config).is_file():
        raise RuntimeError("No Drive reader configured")
    if not SLOT.acquire(blocking=False):
        raise RuntimeError("Reader busy")
    try:
        relative = "dem_integration/data/dem_integration/" + TABLES[key]
        rows = json.loads((ROOT / "data/drive_research/sources.json").read_text())
        record = next((x for x in rows if x["path"] == relative), None)
        if not record or not 0 < record["bytes"] <= 1048576:
            raise RuntimeError("No approved source")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / TABLES[key]
            source = "UzPac:UzPaC/12_Research/2026-12-17/files/" + relative
            subprocess.run(
                [
                    "rclone", "--config", config, "copyto", source, str(p),
                    "--max-size", str(record["bytes"]) + "B",
                    "--retries", "1", "--low-level-retries", "2",
                    "--timeout", "15s", "--contimeout", "10s",
                ],
                timeout=40,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            with p.open("rb") as f:
                h = hashlib.sha256()
                for block in iter(lambda: f.read(65536), b""):
                    h.update(block)
                if p.stat().st_size != record["bytes"] or h.hexdigest() != record["sha256"]:
                    raise RuntimeError("Drive data mismatch")
            yield p, record["sha256"]
    finally:
        SLOT.release()
