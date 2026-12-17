"""Serial research recovery. Rebuild summaries from verified blocks on each attempt."""
import csv
import json
import signal
from http.client import HTTPSConnection
from urllib.request import HTTPSHandler, build_opener
from pathlib import Path
from time import monotonic, sleep
from urllib.error import HTTPError
from contextlib import contextmanager
from scripts import era5_recovery_pilot as era
from scripts import era5_recovery_noaa as noaa

TABLE = Path("reports/research/daily.csv")
REGISTRY = Path("data/uzb_archaeological_sites.json")
ROOT = Path("batch150")
PILOT = frozenset(era.IDS)
CONNECT_SECONDS = 90
DEFERRED = "Deferred: ERA5 connection timed out"


class ConnectionExpired(Exception):
    """Skip this block without triggering the pilot's transport retries."""


def expire_connection(signum, frame):
    raise ConnectionExpired(DEFERRED)


class BatchConnection(HTTPSConnection):
    def connect(self):
        # Serial Ubuntu runner. Bound DNS, TCP and TLS together, never the body.
        previous = signal.signal(signal.SIGALRM, expire_connection)
        try:
            signal.setitimer(signal.ITIMER_REAL, CONNECT_SECONDS)
            super().connect()
        except TimeoutError as exc:
            raise ConnectionExpired(DEFERRED) from exc
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)


class BatchHTTPSHandler(HTTPSHandler):
    def https_open(self, request):
        return self.do_open(BatchConnection, request, context=self._context)


def plan(table=TABLE):
    sites = {}
    with table.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            values = sites.setdefault(row["site_id"], {})
            element = row["element"]
            if element in values or not row["station_id"].strip():
                raise ValueError("Duplicate or missing station assignment")
            values[element] = int(row["grid_days"])
    if len(sites) != 220 or any(set(v) != set(noaa.FIELDS) for v in sites.values()):
        raise ValueError("Expected 220 sites with three elements each")
    empty = {k for k, v in sites.items() if set(v.values()) == {0}}
    if len(empty) != 155 or not PILOT <= empty:
        raise ValueError("Coverage snapshot changed; re-audit before download")
    ids = sorted(empty - PILOT)
    return [ids[i:i+5] for i in range(0, len(ids), 5)]


@contextmanager
def group(ids):
    # Both pilot modules hold their own ID binding. Only use in this serial process.
    old = era.IDS, noaa.IDS
    try:
        era.IDS = noaa.IDS = ids
        yield
    finally:
        era.IDS, noaa.IDS = old


def acquire_with_cooldown(fetch, deadline, *args, **kwargs):
    """Extend the pilot's short retries only for persistent provider limits."""
    for attempt in range(3):
        if monotonic() >= deadline:
            raise TimeoutError("Batch time budget reached; checkpoint pending")
        try:
            return fetch(*args, **kwargs)
        except HTTPError as exc:
            if exc.code != 429:
                raise
            delay = max(600 * 2**attempt, era.retry_seconds(exc, 0))
            if attempt == 2 or delay > 3600 or monotonic() + delay + 120 >= deadline:
                print(f"HTTP 429: defer, required wait {delay}s, retry or time limit reached", flush=True)
                raise
            print(f"HTTP 429: waiting {delay}s before retrying the same block", flush=True)
            sleep(delay)


@contextmanager
def cooldown(deadline):
    # Scoped to this serial batch. Leave the standalone pilot unchanged.
    original, opener = era.acquire, era.urlopen
    try:
        era.urlopen = build_opener(BatchHTTPSHandler()).open
        era.acquire = lambda *a, **kw: acquire_with_cooldown(original, deadline, *a, **kw)
        yield
    finally:
        era.acquire, era.urlopen = original, opener


def connection_gaps(path, rows):
    """Accept only exact missing windows with intact core values elsewhere."""
    manifest = path / "manifest.json"
    if len(rows) != 5 or not manifest.exists():
        return []
    errors = json.loads(manifest.read_text())["errors"]
    windows = {(str(a), str(b)): (b-a).days+1 for a, b in era.chunks()}
    remaining = {row["site_id"]: era.EXPECTED for row in rows}
    for error in errors:
        if error["error"] != DEFERRED:
            return []
        remaining[error["site_id"]] -= windows[error["start"], error["end"]]
    for row in rows:
        days = remaining[row["site_id"]]
        if row["returned_days"] != days or any(row["valid_values"][k] != days for k in
                ("temperature_2m_max", "temperature_2m_min", "precipitation_sum")):
            return []
    return errors


def main():
    groups = plan()
    for ids in groups:
        with group(ids):
            era.select_sites(REGISTRY)
    ROOT.mkdir(exist_ok=True)
    audit = dict(groups=groups, table_sha256=era.sha(TABLE.read_bytes()),
                 registry_sha256=era.sha(REGISTRY.read_bytes()), results=[], complete=False,
                 connect_timeout_seconds=CONNECT_SECONDS, deferred=[])
    report = ROOT / "audit.json"
    def save():
        tmp = report.with_suffix(".tmp")
        tmp.write_text(json.dumps(audit, indent=2, ensure_ascii=False))
        tmp.replace(report)
    save()
    deadline = monotonic() + 210 * 60
    for i, ids in enumerate(groups, 1):
        if monotonic() >= deadline:
            print("Checkpoint at batch boundary; resume with Re-run failed jobs")
            return 1
        path = ROOT / f"group-{i:02d}"
        print(f"Group {i}/30", ids, flush=True)
        with group(ids):
            with cooldown(deadline):
                rows = era.run(REGISTRY, path)
            core = len(rows) == 5 and all(r["complete_core"] for r in rows)
            paired = None
            if core:
                # Shared station snapshots across groups, kept inside the artifact.
                shared = ROOT / "stations"
                shared.mkdir(exist_ok=True)
                link = path / "noaa"
                if not link.exists():
                    link.symlink_to("../stations", target_is_directory=True)
                try:
                    paired = noaa.run(path, TABLE) == 0
                finally:
                    if link.is_symlink():
                        link.unlink()
        audit["results"].append(dict(group=i, sites=rows, core=core, paired=paired))
        gaps = connection_gaps(path, rows) if not core else []
        audit["deferred"].extend(gaps)
        save()
        if gaps:
            print(f"::warning::Group {i}: {len(gaps)} ERA5 connections timed out. "
                  "Coverage incomplete, NOAA pending. Re-run all jobs to resume.", flush=True)
            continue
        if not core or not paired:
            print("Incomplete group; retaining checkpoint. Review manifest before retry.")
            return 1
    audit["complete"] = not audit["deferred"]
    save()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
