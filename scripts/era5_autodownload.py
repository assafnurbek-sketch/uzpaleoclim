"""Branch-only next-50 recovery; preserve existing scientific QC and source URLs."""
import json
import math
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener
from zoneinfo import ZoneInfo

from scripts import era5_next50 as next50
from scripts import era5_batch150 as batch

ROOT = Path("batch50")
ROME = ZoneInfo("Europe/Rome")
DAYS = {19, 20, 21}
HOUR_CAP, DAY_CAP = 3000, 6000  # conservative estimated billed units, not HTTP requests
PACE = 45
RETRIES = 3  # additional attempts for transient non-429 failures
CONNECT = 120
MIN_NO_HEADER_COOLDOWN = 24 * 3600


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def window_end(now):
    local = datetime.fromtimestamp(now, ROME)
    if (local.year, local.month) != (2026, 12) or local.day not in DAYS or not 4 <= local.hour < 8:
        return None
    return local.replace(hour=8, minute=0, second=0, microsecond=0).timestamp()


def atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(value)
    tmp.replace(path)


def write_json(path, value):
    atomic(path, json.dumps(value, indent=2, sort_keys=True).encode())


def estimated_units(lo, hi):
    # Round up even fractional calls; one call is 14 days x 10 variables.
    return math.ceil((hi - lo).days / 14 * len(batch.era.UNITS) / 10 +
                     len(batch.era.UNITS) / 140)


class Controller:
    def __init__(self, path, deadline, now=time.time, sleep=time.sleep):
        self.path, self.deadline, self.now, self.sleep = path, deadline, now, sleep
        self.state = json.loads(path.read_text()) if path.exists() else {
            "version": 1, "events": [], "retry_after": 0, "last_request": 0
        }
        if self.state["version"] != 1:
            raise ValueError("unrecognized checkpoint")
        self.opener = build_opener(batch.BatchHTTPSHandler()).open

    def save(self):
        write_json(self.path, self.state)

    def check(self, delay=0):
        if self.now() + delay + CONNECT >= self.deadline:
            raise next50.Checkpoint("Work window ending", retry_after_utc=utc(self.now()+delay))

    def leave(self, reason, until, **details):
        self.state["retry_after"] = max(self.state["retry_after"], until)
        self.save()
        raise next50.Checkpoint(reason, retry_after_utc=utc(self.state["retry_after"]), **details)

    def reserve(self, units):
        # Every network attempt consumes estimated quota, including failures.
        # State is written before the request.
        while True:
            now = self.now()
            self.check()
            if now < self.state["retry_after"]:
                raise next50.Checkpoint("Persisted cooldown", retry_after_utc=utc(self.state["retry_after"]))
            events = [e for e in self.state["events"] if e[0] > now - 86400]
            self.state["events"] = events
            waits = [max(0, self.state["last_request"] + PACE - now)]
            for seconds, cap in ((3600, HOUR_CAP), (86400, DAY_CAP)):
                recent = [e for e in events if e[0] > now-seconds]
                if sum(e[1] for e in recent) + units > cap:
                    if not recent:
                        raise ValueError("request exceeds quota cap")
                    # Re-evaluate after oldest event expires; never bypass cap.
                    waits.append(recent[0][0] + seconds + 1 - now)
            delay = max(waits)
            if delay > 0:
                if now+delay+CONNECT >= self.deadline:
                    self.leave("Quota or pacing deferred", now+delay)
                self.sleep(delay)
                continue
            self.state["events"].append([now, units])
            self.state["last_request"] = now
            self.save()
            return

    def fetch(self, url, units, **details):
        for attempt in range(RETRIES + 1):
            self.reserve(units)
            try:
                with self.opener(Request(url, headers={"User-Agent": "UzPaC research recovery"}), timeout=100) as response:
                    return response.read()
            except HTTPError as exc:
                if exc.code == 429:
                    header = exc.headers.get("Retry-After", "") if exc.headers else ""
                    # No valid Retry-After => conservative full-day cooldown.
                    delay = max(600, batch.era.retry_seconds(exc, 0)) if header else MIN_NO_HEADER_COOLDOWN
                    if header and not header.isdigit():
                        from email.utils import parsedate_to_datetime
                        try:
                            parsedate_to_datetime(header)
                        except (TypeError, ValueError, OverflowError):
                            delay = MIN_NO_HEADER_COOLDOWN
                    self.leave("HTTP 429", self.now()+delay, **details)
                if exc.code not in (500, 502, 503, 504) or attempt == RETRIES:
                    raise
                delay = max(PACE, batch.era.retry_seconds(exc, attempt))
            except (batch.ConnectionExpired, URLError, TimeoutError):
                if attempt == RETRIES:
                    raise
                delay = PACE * (attempt+1)
            if self.now()+delay+CONNECT >= self.deadline:
                self.leave("Transient retry deferred", self.now()+delay, **details)
            self.sleep(delay)

    def acquire(self, site, lo, hi, root, offline=False):
        era = batch.era
        # The inherited reader checks both URL/digest and the complete scientific schema.
        try:
            return self.cached(site, lo, hi, root, True)
        except FileNotFoundError:
            if offline:
                raise
        url = era.request_url(site, lo, hi)
        key = era.sha(url.encode())
        p = root/"raw"/f"{site['site_id']}_{lo}_{hi}_{key[:12]}.json"
        raw = self.fetch(url, estimated_units(lo, hi), site_id=site["site_id"], start=str(lo), end=str(hi))
        g = era.validate(raw, site, lo, hi)
        meta = dict(site_id=site["site_id"], start=str(lo), end=str(hi), url=url,
                    sha256=era.sha(raw), requested_model="era5", retrieved_utc=utc(self.now()),
                    requested_lat=site["lat"], requested_lon=site["lon"], grid_lat=g["latitude"],
                    grid_lon=g["longitude"], provider_elevation=g.get("elevation"),
                    file=p.name, bytes=len(raw))
        atomic(p, raw)
        write_json(p.with_suffix(".meta.json"), meta)
        return g, meta

    def station(self, url, destination, retries=4):
        meta = destination.with_suffix(".meta.json")
        if destination.exists() and meta.exists():
            raw = destination.read_bytes()
            if json.loads(meta.read_text()) != {"url": url, "sha256": batch.era.sha(raw)}:
                raise ValueError("station checkpoint integrity mismatch")
            return raw
        raw = self.fetch(url, 0, station=destination.stem)
        accepted, audit = batch.noaa.parse_station_csv(raw, destination.stem, batch.noaa.START, batch.noaa.END)
        if not accepted:
            raise ValueError("NOAA response has no QC-accepted observations")
        atomic(destination, raw)
        write_json(meta, {"url": url, "sha256": batch.era.sha(raw)})
        return raw

    @contextmanager
    def limits(self, deadline):
        self.cached = batch.era.acquire
        with patch.object(batch, "CONNECT_SECONDS", CONNECT), patch.object(batch.era, "acquire", self.acquire), \
                patch.object(batch.noaa, "download_bytes", self.station):
            yield


def audit_complete(audit):
    try:
        results = audit["results"]
        ids = tuple(s["site_id"] for r in results for s in r["sites"])
        return (audit["complete"] is True and not audit["deferred"] and len(results) == 10
                and ids == next50.EXPECTED_IDS and all(r["core"] is True and
                r["all_variables"] is True and r["paired"] is True for r in results)
                and all(s["complete_core"] is True and s["complete_all"] is True
                        for r in results for s in r["sites"]))
    except (KeyError, TypeError):
        return False


def main():
    now = time.time()
    end = window_end(now)
    if end is None or end-now <= 35*60:
        write_json(ROOT/"audit.json", {"complete": False, "reason": "Outside acquisition window"})
        return 2
    # Reserve 30 min for immutable archive/readback and runner cleanup.
    deadline = end - 30*60
    controller = Controller(ROOT/"state.json", deadline)
    minutes = max(1, int((deadline-now)//60))
    with patch.object(next50, "ROOT", ROOT), patch.object(next50, "WORK_MINUTES", minutes), \
            patch.object(next50, "limits", controller.limits):
        status = next50.main()
    audit = json.loads((ROOT/"audit.json").read_text())
    complete = status == 0 and audit_complete(audit)
    print(f"ERA5_NEXT50={'COMPLETE' if complete else 'INCOMPLETE'} "
          f"groups={len(audit.get('results', []))}/10 reason={audit.get('reason', '')}")
    return 0 if complete else 2


if __name__ == "__main__":
    raise SystemExit(main())
