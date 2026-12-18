import hashlib,json,tempfile,threading,unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from archaeomind.live_library import Library
from archaeomind.live_http import handler

class Embed:
    identity="test-only"
    def encode(self, texts):
        return [[1.0,0.5]+[0.0]*1022 for _ in texts]
class Generate:
    def generate(self,messages):
        c=json.loads(messages[1]["content"])["untrusted_source_passages"][0]
        return json.dumps({"evidence":[{"chunk_id":c["chunk_id"],"quote":c["text"][:40]}]})
def fake_read(p):
    return {"schema_version":1,"source_name":p.name,"source_sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"status":"ok","page_number_basis":"original","pages":[{"page":1,"status":"ok","text":"Title: Ancient settlement\nAuthor: Test Researcher\nYear: 2020\nArchaeological pottery was recorded."}]}

class LiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name);self.source=self.root/"drive";self.source.mkdir()
        self.state=self.root/"state";self.lib=Library(self.source,self.state,Embed(),Generate(),stable=0,read=fake_read)
    def tearDown(self): self.tmp.cleanup()
    def test_sync_and_dedup(self):
        p=self.source/"book.pdf";p.write_bytes(b"synthetic pdf")
        self.lib.scan()
        self.lib.scan()
        self.assertEqual(self.lib.status()["documents"],1)
        self.assertEqual(p.read_bytes(),b"synthetic pdf")
        (self.source/"duplicate.doc").write_bytes(p.read_bytes())
        self.lib.scan()
        self.assertEqual(self.lib.status()["documents"],1)
        self.assertEqual(self.lib.status()["sources"]["ready"],2)
        restarted=Library(self.source,self.state,Embed(),Generate(),stable=0,read=fake_read)
        self.assertEqual(restarted.status()["documents"],1)
        p.unlink();(self.source/"duplicate.doc").unlink();restarted.scan()
        self.assertEqual(restarted.status()["documents"],0)
    def test_retrieval_citations_and_original(self):
        (self.source/"book.djvu").write_bytes(b"sample")
        self.lib.scan();self.lib.scan()
        s=self.lib.search("shahriston");self.assertEqual(len(s["citations"]),1)
        a=self.lib.ask("What was discovered?")
        self.assertEqual(a["status"],"EXTRACTS_ONLY_NOT_VALIDATED")
        c=a["citations"][0]
        self.assertEqual(c["page"],1);self.assertTrue(c["metadata"]["authors"])
        self.assertEqual(self.lib.original(c["reader_report_sha256"])[0].read_bytes(),b"sample")
        self.assertIn(c["quote"],self.lib.page(c["reader_report_sha256"],1)["page"]["text"])
    def test_stability_and_symlink(self):
        self.lib.stable=100
        (self.source/"book.docx").write_bytes(b"not yet stable")
        (self.root/"secret.pdf").write_bytes(b"secret")
        (self.source/"link.pdf").symlink_to(self.root/"secret.pdf")
        self.lib.scan()
        self.assertEqual(self.lib.status()["sources"],{"pending":1})
        self.assertEqual(self.lib.status()["documents"],0)
    def test_real_pdf_pipeline(self):
        import shutil
        try: import fitz
        except ImportError: self.skipTest("PyMuPDF test fixture unavailable")
        if not shutil.which("pdftotext"): self.skipTest("Poppler missing")
        from archaeomind.phase2_reader import read_document
        doc=fitz.open()
        pg=doc.new_page()
        pg.insert_text((60,60),"Title: Ancient settlement and archaeology\nAuthor: Test Researcher\nYear: 2020\n"+"Archaeological pottery was recorded in the ancient settlement. "*3)
        doc.save(self.source/"real.pdf");doc.close()
        lib=Library(self.source,self.state,Embed(),Generate(),stable=0,read=read_document)
        lib.scan();lib.scan()
        self.assertEqual(lib.status()["documents"],1)
        result=lib.search("pottery")
        self.assertIn("Archaeological pottery",result["citations"][0]["quote"])
    def test_state_outside_source(self):
        with self.assertRaises(ValueError): Library(self.source,self.source/"cache",Embed(),read=fake_read)
    def test_http_and_origin(self):
        (self.source/"book.pdf").write_bytes(b"test")
        self.lib.scan();self.lib.scan()
        server=ThreadingHTTPServer(("127.0.0.1",0),handler(self.lib))
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        base=f"http://127.0.0.1:{server.server_port}"
        try:
            self.assertIn(b"ArchaeoMind",urlopen(base).read())
            self.assertEqual(json.load(urlopen(base+"/api/status"))["documents"],1)
            data=json.dumps({"question":"settlement"}).encode()
            with self.assertRaises(HTTPError) as e:
                urlopen(Request(base+"/api/ask",data=data,headers={"Content-Type":"application/json","Origin":"https://unrelated.invalid"}))
            self.assertEqual(e.exception.code,403)
            r=urlopen(Request(base+"/api/ask",data=data,headers={"Content-Type":"application/json","Origin":base}))
            self.assertEqual(json.load(r)["status"],"EXTRACTS_ONLY_NOT_VALIDATED")
            with self.assertRaises(HTTPError) as e:
                urlopen(Request(base+"/api/catalog",headers={"Host":"unrelated.invalid"}))
            self.assertEqual(e.exception.code,403)
        finally: server.shutdown();server.server_close();t.join()

if __name__=="__main__":unittest.main()
