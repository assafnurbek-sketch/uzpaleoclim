"""Compare verified Drive inputs and actual DEM research-reader outputs to Git."""
import csv
import hashlib
import json
from pathlib import Path
from uzpac.api.drive_read import _records, verified_snapshot, _verify
from scripts.dem_research_access import site_profile

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "data/dem_integration"


def audit(local=LOCAL):
    records = _records()
    names = sorted(records)
    for name in names:
        _verify(local / name, records[name])
    with verified_snapshot(names) as remote:
        with (local / "terrain_points.csv").open(newline="", encoding="utf-8") as f:
            sites = sorted({r["point_id"] for r in csv.DictReader(f) if r["kind"] == "site"})
        if len(sites) != 220:
            raise RuntimeError("Expected all 220 registered sites")
        digest = hashlib.sha256()
        for site in sites:
            expected, actual = site_profile(site, local), site_profile(site, remote)
            if expected != actual:
                raise RuntimeError("DEM research profile mismatch")
            digest.update(json.dumps(actual, sort_keys=True, ensure_ascii=False).encode())
        return {"status": "VERIFIED", "files": len(names), "bytes": sum(r["bytes"] for r in records.values()),
                "profiles": len(sites), "profile_sha256": digest.hexdigest(),
                "scientific_status": "EXPLORATORY_NOT_VALIDATED"}


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True), flush=True)
