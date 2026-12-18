"""Offline audit of pinned archive/report and recovery ZIPs; no network or data writes.

A report-only count is never promoted to independently verified raw coverage.
"""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import math
import zipfile

CORE = ("temperature_2m_max", "temperature_2m_min", "precipitation_sum")
START = dt.date(1950, 1, 1)
END = dt.date(2025, 12, 31)
DATES = [(START + dt.timedelta(days=i)).isoformat() for i in range((END-START).days+1)]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_recovery(path):
    results = {}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(set(names)) != len(names):
            raise ValueError("Duplicate archive members")
        for name in names:
            if not name.endswith("manifest.json"):
                continue
            manifest = json.loads(z.read(name))
            if manifest.get("model") != "ERA5 via Open-Meteo; reanalysis not observations":
                continue
            parent = name.removesuffix("manifest.json")
            for site in manifest["sites"]:
                sid = site["site_id"]
                file = parent + sid + ".csv.gz"
                raw = z.read(file)
                if sha(raw) != site["output_sha256"]:
                    raise ValueError("Hash mismatch: " + file)
                rows = list(csv.DictReader(io.StringIO(gzip.decompress(raw).decode())))
                dates = [row["date"] for row in rows]
                if len(set(dates)) != len(dates) or any(x not in DATE_SET for x in dates):
                    raise ValueError("Unexpected or duplicate dates: " + file)
                def valid(row, col):
                    try:
                        return math.isfinite(float(row[col]))
                    except (ValueError, KeyError, TypeError):
                        return False
                count = sum(all(valid(row, col) for col in CORE) for row in rows)
                complete = dates == DATES and count == len(DATES)
                if complete != site["complete_core"]:
                    raise ValueError("Core completeness disagreement: " + file)
                results[sid] = {"dates": len(dates), "core_days": count,
                    "complete": complete, "snow_days": sum(valid(r, "snow_depth_mean") for r in rows),
                    "sha256": sha(raw)}
    return results

DATE_SET = set(DATES)


def audit(archive, manifest_path, recovery_paths):
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    with open(archive, "rb") as f:
        archive_bytes = f.read()
    if sha(archive_bytes) != manifest["archive_sha256"] or len(archive_bytes) != manifest["archive_bytes"]:
        raise ValueError("Archive hash or size mismatch")
    inventory = {x["path"]: x for x in manifest["files"]}
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as z:
        if len(set(z.namelist())) != len(z.namelist()):
            raise ValueError("Duplicate archive members")
        for n in z.namelist():
            b = z.read(n)
            if sha(b) != inventory[n]["sha256"] or len(b) != inventory[n]["bytes"]:
                raise ValueError("Archive member mismatch: " + n)
        baseline = list(csv.DictReader(io.StringIO(z.read("reports/research/daily.csv").decode())))
        archive_count = len(z.namelist())
    sites = {}
    for row in baseline:
        sid = row["site_id"]
        sites.setdefault(sid, {})[row["element"]] = int(row["grid_days"])
    if len(sites) != 220 or any(set(x) != {"TMAX","TMIN","PRCP"} for x in sites.values()):
        raise ValueError("Expected 220 sites with three variables")
    recovery = {}
    for path in recovery_paths:
        for sid, v in verify_recovery(path).items():
            if sid not in sites:
                raise ValueError("Unknown site " + sid)
            if sid not in recovery or v["core_days"] > recovery[sid]["core_days"]:
                recovery[sid] = v
    out = []
    for sid, counts in sorted(sites.items()):
        rc = recovery.get(sid, {})
        status = ("RECOVERY_CSV_VERIFIED" if rc.get("complete") else
                  "BASELINE_REPORT_FULL_RAW_NOT_RECHECKED" if min(counts.values()) == len(DATES) else
                  "RECOVERY_PARTIAL" if rc.get("core_days", 0) else
                  "BASELINE_REPORT_PARTIAL" if max(counts.values()) else "NO_EVIDENCE_IN_REVIEWED_INPUTS")
        out.append({"site_id": sid, "baseline_grid_days": counts, "recovery": rc,"status": status})
    return {"archive_sha256": manifest["archive_sha256"], "archive_members_verified": archive_count,
            "expected_days": len(DATES), "sites": out}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive")
    p.add_argument("manifest")
    p.add_argument("recovery", nargs="+")
    a = p.parse_args()
    print(json.dumps(audit(a.archive, a.manifest, a.recovery), indent=2))
