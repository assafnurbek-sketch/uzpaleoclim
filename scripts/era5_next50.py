"""Recover the next ten five-site groups after the verified first batch."""
import json
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import monotonic
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import era5_batch150 as batch

ROOT = Path("batch50")
START_GROUP = 2
GROUP_COUNT = 10
WORK_MINUTES = 160  # Leave time for checkpoint and artifact within the 180-minute job.
EXPECTED_IDS = tuple(f"uzpac_site_{i:03d}" for i in (*range(31, 41), *range(66, 106)))


class Checkpoint(BaseException):
    """Stop acquisition between blocks without being swallowed by pilot retries."""
    def __init__(self, reason, **details):
        self.result = dict(reason=reason, **details)


def plan():
    groups = batch.plan()[START_GROUP-1:START_GROUP-1+GROUP_COUNT]
    if tuple(s for group in groups for s in group) != EXPECTED_IDS:
        raise ValueError("The audited next-50 inventory changed")
    return groups


def check_deadline(deadline):
    if monotonic() >= deadline:
        raise Checkpoint("Time budget reached")


@contextmanager
def limits(deadline):
    """Reuse the PR 141 HTTPS connection limit and provider retry policy."""
    with batch.cooldown(deadline):
        acquire = batch.era.acquire
        def bounded(site, lo, hi, root, offline=False):
            check_deadline(deadline)
            try:
                return acquire(site, lo, hi, root, offline)
            except HTTPError as exc:
                if exc.code != 429:
                    raise
                delay = max(600, batch.era.retry_seconds(exc, 0))
                until = datetime.now(timezone.utc) + timedelta(seconds=delay)
                raise Checkpoint("HTTP 429", site_id=site["site_id"], start=str(lo),
                                 end=str(hi), retry_after_utc=until.isoformat()) from exc
        # Apply the same connection deadline to NOAA, without replacing read timeouts.
        # The scoped opener is restored on exit.
        download = batch.noaa.download_bytes
        opener = urllib.request.build_opener(batch.BatchHTTPSHandler()).open
        def bounded_download(*args, **kwargs):
            check_deadline(deadline)
            return download(*args, **kwargs)
        with patch.object(batch.era, "acquire", bounded), \
                patch.object(batch.noaa, "download_bytes", bounded_download), \
                patch.object(urllib.request, "urlopen", opener):
            yield


def main():
    groups = plan()
    for ids in groups:
        with batch.group(ids):
            batch.era.select_sites(batch.REGISTRY)
    ROOT.mkdir(exist_ok=True)
    audit = dict(groups=groups, table_sha256=batch.era.sha(batch.TABLE.read_bytes()),
                 registry_sha256=batch.era.sha(batch.REGISTRY.read_bytes()),
                 results=[], complete=False, complete_core=False,
                 connect_timeout_seconds=batch.CONNECT_SECONDS, work_minutes=WORK_MINUTES,
                 deferred=[])
    report = ROOT / "audit.json"

    def save():
        tmp = report.with_suffix(".tmp")
        tmp.write_text(json.dumps(audit, indent=2, ensure_ascii=False))
        tmp.replace(report)

    save()
    deadline = monotonic() + WORK_MINUTES * 60
    try:
        for i, ids in enumerate(groups, START_GROUP):
            check_deadline(deadline)
            path = ROOT / f"group-{i:02d}"
            print(f"Group {i-START_GROUP+1}/{GROUP_COUNT}: {ids}", flush=True)
            audit["active_group"] = i
            save()
            with batch.group(ids), limits(deadline):
                rows = batch.era.run(batch.REGISTRY, path)
                core = len(rows) == 5 and all(r["complete_core"] for r in rows)
                all_variables = len(rows) == 5 and all(r["complete_all"] for r in rows)
                paired = None
                if core:
                    check_deadline(deadline)
                    shared = ROOT / "stations"
                    shared.mkdir(exist_ok=True)
                    link = path / "noaa"
                    if not link.exists():
                        link.symlink_to("../stations", target_is_directory=True)
                    try:
                        paired = batch.noaa.run(path, batch.TABLE) == 0
                    finally:
                        if link.is_symlink():
                            link.unlink()
            audit["results"].append(dict(group=i, sites=rows, core=core,
                                         all_variables=all_variables, paired=paired))
            gaps = batch.connection_gaps(path, rows) if not core else []
            audit["deferred"].extend(gaps)
            save()
            if gaps:
                print(f"::warning::Group {i}: {len(gaps)} deferred connection blocks", flush=True)
                continue
            if not core or not paired:
                audit["reason"] = "Incomplete core values or NOAA comparison"
                save()
                return 1
        audit["complete_core"] = not audit["deferred"] and all(
            r["core"] and r["paired"] for r in audit["results"])
        audit["complete"] = audit["complete_core"] and all(
            r["all_variables"] for r in audit["results"])
        if not audit["complete"]:
            audit["reason"] = "Missing windows or values among the 12 ERA5 indicators"
        audit.pop("active_group", None)
        save()
        return 0
    except Checkpoint as checkpoint:
        audit.update(checkpoint.result)
        print("::warning::" + json.dumps(checkpoint.result, ensure_ascii=False), flush=True)
        save()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
