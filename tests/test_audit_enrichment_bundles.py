import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from scripts.audit_enrichment_bundles import verified_zip

class TestBundleVerification(unittest.TestCase):
    def test_hash_and_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"source.zip"
            def write(checks):
                with zipfile.ZipFile(p,"w") as z:
                    z.writestr("source.txt",b"data")
                    z.writestr("checksums.json",json.dumps(checks))
            write({"source.txt":hashlib.sha256(b"data").hexdigest()})
            z,n=verified_zip(p)
            z.close()
            self.assertEqual(n,1)
            write({"source.txt":"bad"})
            with self.assertRaises(ValueError):
                verified_zip(p)
            write({})
            with self.assertRaises(ValueError):
                verified_zip(p)
