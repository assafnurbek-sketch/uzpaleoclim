import io, tempfile, unittest, tracemalloc
from pathlib import Path
from unittest.mock import patch
from uzpac.api import csv_provenance as api

class StreamTests(unittest.TestCase):
    @patch.object(api,'load_site_registry',return_value=([{'site_id':'site_a','legacy_master_site_id':1,'name':'A','lat':40,'lon':60}],None))
    def test_csv_equivalence(self, registry):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data.csv'
            for data in [b'',b'abc,bar\r\n1,2\r\n',b'site_id,x\nsite_a,"a\nb"\nunknown,y\n',b'\xef\xbb\xbfsite_id,x\nsite_a,1\n',b'site_id,b\n1,\xff\n',b'\r\n']:
                p.write_bytes(data)
                out=io.BytesIO()
                api.send_result_file(p,out)
                try: expected=api.enrich_site_csv_with_coordinates(data.decode('utf-8-sig')).encode('utf-8-sig')
                except UnicodeDecodeError: expected=data
                self.assertEqual(out.getvalue(),expected)
    def test_memory(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'big.csv'
            with p.open('wb') as f:
                for _ in range(1024): f.write(b'abc,def\n'*1024)
            with tempfile.TemporaryFile() as output:
                tracemalloc.start()
                try:
                    api.send_result_file(p,output)
                    peak=tracemalloc.get_traced_memory()[1]
                finally: tracemalloc.stop()
                self.assertEqual(output.tell(),p.stat().st_size+3)
                self.assertLess(peak,3*1024*1024)
                print('CSV bytes, traced peak:',p.stat().st_size,peak)
