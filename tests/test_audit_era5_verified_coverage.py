import gzip
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from scripts.audit_era5_verified_coverage import verify_recovery, sha

class TestVerifiedCoverage(unittest.TestCase):
    def test_partial_and_hash_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"artifact.zip"
            raw=gzip.compress(b"date,temperature_2m_max,temperature_2m_min,precipitation_sum\n1950-01-01,3,1,0\n")
            m={"model":"ERA5 via Open-Meteo; reanalysis not observations",
               "sites":[{"site_id":"uzpac_site_001","output_sha256":sha(raw),"complete_core":False}]}
            def write():
                with zipfile.ZipFile(p,"w") as z:
                    z.writestr("manifest.json",json.dumps(m))
                    z.writestr("uzpac_site_001.csv.gz",raw)
            write()
            self.assertEqual(verify_recovery(p)["uzpac_site_001"]["core_days"],1)
            m["sites"][0]["output_sha256"]="bad"
            write()
            with self.assertRaises(ValueError):
                verify_recovery(p)

    def test_cooldown_does_not_count_as_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"artifact.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("audit.json",'{"complete":false,"reason":"HTTP 429 cooldown"}')
            self.assertEqual(verify_recovery(p),{})
