import json
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, Mock
from urllib.error import HTTPError

from scripts import era5_autodownload as auto
from scripts import era5_autodownload_drive as drive
from scripts import era5_next50 as next50
from scripts import era5_recovery_pilot as era


class FakeClock:
    def __init__(self):
        self.t = 1000000
    def now(self):
        return self.t
    def sleep(self, seconds):
        self.t += seconds


class AutoTest(unittest.TestCase):
    def controller(self, d, window=10000):
        clock = FakeClock()
        c = auto.Controller(Path(d)/"state.json", clock.t+window, clock.now, clock.sleep)
        return c, clock

    def test_exact_rome_window(self):
        def at(day, hour, minute=0):
            return datetime(2026, 12, day, hour, minute, tzinfo=auto.ROME).timestamp()
        self.assertIsNone(auto.window_end(at(18, 4)))
        self.assertIsNone(auto.window_end(at(19, 3, 59)))
        self.assertEqual(auto.window_end(at(19, 4)), at(19, 8))
        self.assertEqual(auto.window_end(at(21, 7)), at(21, 8))
        self.assertIsNone(auto.window_end(at(21, 8)))
        self.assertIsNone(auto.window_end(at(22, 4)))

    def test_weighted_quota(self):
        lo, hi = next(era.chunks())
        self.assertEqual(auto.estimated_units(lo, hi), 314)
        with tempfile.TemporaryDirectory() as d:
            c, clock = self.controller(d)
            c.reserve(2000)
            first = clock.t
            c.reserve(2000)
            self.assertGreaterEqual(clock.t-first, 3600)
            self.assertEqual(len(c.state["events"]), 2)

    def test_day_quota_persists(self):
        with tempfile.TemporaryDirectory() as d:
            c, clock = self.controller(d)
            c.state["events"] = [[clock.t-7200, 5900]]
            c.save()
            restored = auto.Controller(c.path, c.deadline, clock.now, clock.sleep)
            with self.assertRaises(next50.Checkpoint):
                restored.reserve(314)
            self.assertGreater(restored.state["retry_after"], clock.t)

    def test_cooldown_honors_429_and_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            c, clock = self.controller(d)
            c.opener = Mock(side_effect=HTTPError("https://example.test", 429, "limit", {"Retry-After":"7200"}, None))
            with self.assertRaises(next50.Checkpoint):
                c.fetch("https://example.test", 314)
            c.opener.assert_called_once()
            self.assertEqual(c.state["retry_after"], clock.t+7200)
            restored = auto.Controller(c.path, c.deadline, clock.now, clock.sleep)
            restored.opener = Mock()
            with self.assertRaises(next50.Checkpoint):
                restored.fetch("https://example.test", 314)
            restored.opener.assert_not_called()

    def test_no_retry_after_uses_conservative_day(self):
        with tempfile.TemporaryDirectory() as d:
            c, clock = self.controller(d)
            c.opener = Mock(side_effect=HTTPError("https://example.test", 429, "limit", {}, None))
            with self.assertRaises(next50.Checkpoint):
                c.fetch("https://example.test", 314)
            self.assertEqual(c.state["retry_after"], clock.t+86400)

    def test_three_transient_retries_at_most(self):
        with tempfile.TemporaryDirectory() as d:
            c, clock = self.controller(d)
            c.opener = Mock(side_effect=HTTPError("https://example.test", 503, "limit", {}, None))
            with self.assertRaises(HTTPError):
                c.fetch("https://example.test", 314)
            self.assertEqual(c.opener.call_count, 4)
            self.assertEqual(sum(e[1] for e in c.state["events"]), 1256)
            self.assertGreaterEqual(clock.t-1000000, 135)

    def test_cache_hit_never_calls_provider(self):
        with tempfile.TemporaryDirectory() as d:
            c, _ = self.controller(d)
            with patch.object(era, "acquire", return_value=("cached", {})) as cached:
                with c.limits(0):
                    self.assertEqual(c.acquire({"site_id":"a"}, None, None, Path(d)), ("cached", {}))
            cached.assert_called_once_with({"site_id":"a"}, None, None, Path(d), True)
            self.assertEqual(c.state["events"], [])

    def test_gate_requires_exact_sites_all_variables_and_noaa(self):
        rows = [dict(core=True, all_variables=True, paired=True,
                    sites=[dict(site_id=s, complete_core=True, complete_all=True) for s in g])
                for g in next50.plan()]
        audit = dict(complete=True, deferred=[], results=rows)
        self.assertTrue(auto.audit_complete(audit))
        rows[0]["paired"] = False
        self.assertFalse(auto.audit_complete(audit))
        rows[0]["paired"] = True
        rows[0]["sites"][0]["site_id"] = "wrong"
        self.assertFalse(auto.audit_complete(audit))

    def test_zip_path_safety(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            archive = root/"test.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("../outside", "bad")
            with self.assertRaises(ValueError):
                drive.safe_extract(archive, root/"extract")
            self.assertFalse((root/"outside").exists())

    def test_verified_round_trip_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            data = root/"data"; data.mkdir()
            (data/"audit.json").write_text('{"complete":false}')
            remote = root/"remote"; remote.mkdir()
            def fake_rclone(action, *args):
                if action == "mkdir":
                    Path(args[0]).mkdir(parents=True, exist_ok=True)
                    return ""
                if action == "lsf":
                    return "\n".join(p.name+"/" for p in Path(args[0]).iterdir() if p.is_dir())
                if action == "copyto":
                    import shutil
                    dst = Path(args[1]); dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(args[0], dst)
                    return ""
                if action == "cat":
                    return Path(args[0]).read_text()
                raise AssertionError(action)
            with patch.object(drive, "ROOT", data), patch.object(drive, "rc", side_effect=fake_rclone):
                drive.save(str(remote), 123, 2)
                receipt = Path("drive-checkpoint-receipt.json")
                try:
                    self.assertEqual(json.loads(receipt.read_text())["status"], "VERIFIED")
                    (data/"audit.json").unlink()
                    drive.restore(str(remote), 123, 3)
                    self.assertEqual(json.loads((data/"audit.json").read_text()), {"complete": False})
                    (remote/"3").rmdir()
                    (remote/"2"/"checkpoint.zip").write_bytes(b"tamper")
                    with self.assertRaises(ValueError):
                        drive.restore(str(remote), 123, 3)
                finally:
                    receipt.unlink(missing_ok=True)
