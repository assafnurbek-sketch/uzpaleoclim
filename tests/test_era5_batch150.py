import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import era5_batch150 as batch


class BatchTest(unittest.TestCase):
    def test_inventory(self):
        groups = batch.plan()
        self.assertEqual(len(groups), 30)
        ids = set()
        for group in groups:
            with batch.group(group):
                self.assertEqual(len(batch.era.select_sites(batch.REGISTRY)), 5)
                self.assertEqual(batch.noaa.IDS, group)
                ids.update(group)
        self.assertEqual(len(ids), 150)
        self.assertFalse(ids & batch.PILOT)
        self.assertEqual(set(batch.era.IDS), batch.PILOT)

    def test_stop_on_incomplete(self):
        with tempfile.TemporaryDirectory() as d, patch.object(batch, "ROOT", Path(d)), patch.object(batch.era, "run", return_value=[]) as run, patch.object(batch.noaa, "run") as compare:
            self.assertEqual(batch.main(), 1)
            run.assert_called_once()
            compare.assert_not_called()
            self.assertEqual(set(batch.noaa.IDS), batch.PILOT)

    def test_duplicate_assignment(self):
        with tempfile.TemporaryDirectory() as d:
            table = Path(d)/"daily.csv"
            data = batch.TABLE.read_bytes()
            table.write_bytes(data.rstrip()+b"\n"+data.splitlines()[1])
            with self.assertRaises(ValueError):
                batch.plan(table)

    def test_long_provider_wait(self):
        from unittest.mock import Mock
        error = batch.HTTPError("https://example.test", 429, "limit", {"Retry-After": "1800"}, None)
        fetch = Mock(side_effect=[error, "ok"])
        with patch.object(batch, "sleep") as pause:
            self.assertEqual(batch.acquire_with_cooldown(fetch, batch.monotonic()+4000, "block"), "ok")
            pause.assert_called_once_with(1800)
            self.assertEqual(fetch.call_count, 2)

    def test_do_not_retry_too_early(self):
        from unittest.mock import Mock
        for code, delay, budget in [(429, 4000, 9000), (429, 1800, 900), (403, 1, 9000)]:
            error = batch.HTTPError("https://example.test", code, "limit", {"Retry-After": str(delay)}, None)
            fetch = Mock(side_effect=error)
            with patch.object(batch, "sleep") as pause, self.assertRaises(batch.HTTPError):
                batch.acquire_with_cooldown(fetch, batch.monotonic()+budget)
            pause.assert_not_called()
            fetch.assert_called_once()

    def test_persistent_limit_is_bounded(self):
        from unittest.mock import Mock, call
        error = batch.HTTPError("https://example.test", 429, "limit", {}, None)
        fetch = Mock(side_effect=error)
        with patch.object(batch, "sleep") as pause, self.assertRaises(batch.HTTPError):
            batch.acquire_with_cooldown(fetch, batch.monotonic()+9000)
        self.assertEqual(pause.call_args_list, [call(600), call(1200)])
        self.assertEqual(fetch.call_count, 3)

    def test_connection_deadline_skips_retries(self):
        import signal
        import time
        original = batch.era.urlopen
        previous = signal.getsignal(signal.SIGALRM)
        self.assertEqual(batch.CONNECT_SECONDS, 90)
        with tempfile.TemporaryDirectory() as d, batch.cooldown(batch.monotonic()+300), \
                patch.object(batch, "CONNECT_SECONDS", 0.03), \
                patch.object(batch.HTTPSConnection, "connect", side_effect=lambda: time.sleep(1)) as connect, \
                self.assertRaises(batch.ConnectionExpired):
            site = batch.era.select_sites(batch.REGISTRY)[0]
            batch.era.acquire(site, *next(batch.era.chunks()), Path(d))
        connect.assert_called_once()
        self.assertIs(batch.era.urlopen, original)
        self.assertEqual(signal.getsignal(signal.SIGALRM), previous)
        self.assertEqual(signal.getitimer(signal.ITIMER_REAL)[0], 0)

    def test_no_connection_timer_during_read(self):
        import signal
        import time
        with patch.object(batch, "CONNECT_SECONDS", 0.03), \
                patch.object(batch.HTTPSConnection, "connect"):
            connection = batch.BatchConnection("example.test", timeout=100)
            connection.connect()
            self.assertEqual(signal.getitimer(signal.ITIMER_REAL)[0], 0)
            time.sleep(0.06)
            self.assertEqual(connection.timeout, 100)

    def test_partial_group_continues_and_preserves_qc(self):
        import json
        groups = batch.plan()[:2]
        lo, hi = next(batch.era.chunks())
        gap = dict(site_id=groups[0][0], start=str(lo), end=str(hi), error=batch.DEFERRED)

        def recover(registry, path):
            path.mkdir()
            first = batch.era.IDS == groups[0]
            rows = []
            for site in batch.era.IDS:
                days = batch.era.EXPECTED
                if site == gap["site_id"]:
                    days -= (hi-lo).days+1
                rows.append(dict(site_id=site, returned_days=days,
                                 complete_core=days == batch.era.EXPECTED,
                                 valid_values=dict.fromkeys(batch.era.UNITS, days)))
            if first:
                (path/"manifest.json").write_text(json.dumps(dict(errors=[gap])))
                rows[0]["valid_values"]["precipitation_sum"] -= missing
            return rows

        for missing in (0, 1):
            with tempfile.TemporaryDirectory() as d, patch.object(batch, "ROOT", Path(d)), \
                    patch.object(batch, "plan", return_value=groups), \
                    patch.object(batch.era, "run", side_effect=recover) as run, \
                    patch.object(batch.noaa, "run", return_value=0) as compare:
                self.assertEqual(batch.main(), missing)
                self.assertEqual(run.call_count, 2-missing)
                self.assertEqual(compare.call_count, 1-missing)
                audit = json.loads((Path(d)/"audit.json").read_text())
                self.assertFalse(audit["complete"])
                self.assertEqual(audit["deferred"], [] if missing else [gap])
