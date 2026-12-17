import signal
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import audit_talisman_f11_source_access as audit

@unittest.skipUnless(hasattr(signal,'SIGALRM'),'Linux CI deadline')
class DeadlineTests(unittest.TestCase):
    @patch("scripts.talisman_http.time.sleep")
    def test_deadline_is_visible_and_handler_restored(self, sleep):
        old=signal.getsignal(signal.SIGALRM)
        def expire(*args,**kwargs):
            signal.raise_signal(signal.SIGALRM)
        with tempfile.TemporaryDirectory() as d, patch.object(audit.urllib.request,'urlopen',side_effect=expire):
            r=audit.bounded_fetch(audit.SOURCES[0],Path(d))
            self.assertEqual(r['download_status'],'FETCH_FAILED')
            self.assertIn('exceeded 120s',r['error'])
            self.assertFalse(list(Path(d).iterdir()))
        self.assertEqual(sleep.call_count,4)
        self.assertEqual(signal.getsignal(signal.SIGALRM),old)
        self.assertEqual(signal.alarm(0),0)
