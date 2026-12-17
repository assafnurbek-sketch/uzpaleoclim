from pathlib import Path
import tempfile,unittest,os,json,shutil
from unittest.mock import patch
from uzpac.api import drive_read as m

class ReaderTests(unittest.TestCase):
    def test_denied(self):
        with patch.dict(os.environ,{'UZPAC_DRIVE_READ_CONFIG':''}):
            with self.assertRaises(KeyError),m.verified_table('../x'): pass
            with self.assertRaises(RuntimeError),m.verified_table('terrain'): pass
    def test_integrity(self):
        with tempfile.NamedTemporaryFile() as config, patch.dict(os.environ,{'UZPAC_DRIVE_READ_CONFIG':config.name}):
            def copy(args,**kw):
                shutil.copyfile(m.ROOT/'data/dem_integration'/m.TABLES['stations'],args[5])
            with patch.object(m.subprocess,'run',side_effect=copy):
                with m.verified_table('stations') as (p,digest):
                    self.assertTrue(p.exists())
                    self.assertEqual(len(digest),64)
                self.assertFalse(p.exists())
            with patch.object(m.subprocess,'run',side_effect=lambda args,**kw: Path(args[5]).write_bytes(b'bad')):
                with self.assertRaises(RuntimeError),m.verified_table('stations'):pass
