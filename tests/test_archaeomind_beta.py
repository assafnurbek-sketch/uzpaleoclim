"""Static Beta endpoint, privacy boundaries and integration wiring."""
import hashlib
import json
import shutil
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from unittest.mock import patch

from uzpac.api import archaeomind_beta as beta

ROOT = Path(__file__).resolve().parents[1]

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/archaeomind":
            beta.serve_archaeomind_beta(self)
        else:
            self.send_error(404)
    def log_message(self, *args):
        pass

class BetaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1",0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/archaeomind"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_static_route(self):
        with urlopen(self.url) as r:
            self.assertEqual(r.status,200)
            self.assertEqual(r.headers["Cache-Control"],"no-store")
            self.assertEqual(r.headers["X-Content-Type-Options"],"nosniff")
            self.assertIn("connect-src 'none'",r.headers["Content-Security-Policy"])
            self.assertIn("frame-ancestors 'none'",r.headers["Content-Security-Policy"])
            html=r.read().decode()
            self.assertIn("ArchaeoMind",html)
            self.assertIn("NOT VALIDATED",html)
            self.assertNotIn("drive.google.com",html)
            self.assertNotIn("innerHTML",html)
            self.assertNotIn("localStorage",html)

    def test_missing_page_fails_closed(self):
        from urllib.error import HTTPError
        with patch.object(beta,"PAGE",ROOT/"missing.html"):
            with self.assertRaises(HTTPError) as e:
                urlopen(self.url)
        self.assertEqual(e.exception.code,503)

    def test_integration_navigation(self):
        s=(ROOT/"app_web.py").read_text()
        self.assertEqual(s.count("window.location.href='/archaeomind'"),3)
        self.assertIn('if _uzp_path == "/archaeomind":',s)
        self.assertIn("return serve_archaeomind_beta(self)",s)

    def test_javascript_integrity_rules(self):
        if not shutil.which("node"):
            self.skipTest("Node.js unavailable")
        script = r"""
const fs=require('fs'), vm=require('vm'), assert=require('assert');
const code=fs.readFileSync(process.argv[1],'utf8').split('<script>')[1].split('</script>')[0];
const stub=()=>({addEventListener(){},replaceChildren(){},append(){},setAttribute(){}});
const context=vm.createContext({document:{getElementById:stub,createElement:stub},console});
vm.runInContext(code,context);
vm.runInContext(`
const h='a'.repeat(64), sh='b'.repeat(64), quote='Archaeological pottery was recorded.';
const r={schema_version:1,source_sha256:sh,source_name:'synthetic',page_number_basis:'original',pages:[{page:1,text:'𐌀 '+quote,status:'ok'}]};
validateReader(r);
documents.set(h,{hash:h,report:r});
const c={reader_report_sha256:h,source_sha256:sh,page_basis:'original',page:1,start:2,end:2+quote.length,quote};
if(!verifiedCitation(c))throw Error('Valid citation rejected');
if(verifiedCitation({...c,quote:'Fabricated archaeological claim.'}))throw Error('Fake citation accepted');
if(verifiedCitation({...c,page:2}))throw Error('Wrong page accepted');
if(verifiedCitation({...c,reader_report_sha256:'c'.repeat(64)}))throw Error('Wrong hash accepted');
bibliographies.push({source_sha256:sh,reader_report_sha256:h,metadata_candidates:{title:[{page:1,line_start:1,line_end:1,evidence:r.pages[0].text,value:'fake'}]}});
if(verifiedMetadata(documents.get(h))[0].excerpt!==r.pages[0].text)throw Error('Original excerpt not retained');
`,context);
"""
        subprocess.run(["node","-e",script,str(beta.PAGE)],check=True)

    def test_browser_local_import_search_and_citations(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Browser test requires playwright")
        chromium=shutil.which("chromium") or shutil.which("google-chrome")
        source=hashlib.sha256(b"synthetic source").hexdigest()
        quote="Archaeological pottery was recorded."
        text="𐌀 "+quote
        report={"schema_version":1,"source_sha256":source,"source_name":"<script>test</script>.pdf","page_number_basis":"original","status":"ok","pages":[{"page":1,"text":text,"status":"ok"},{"page":2,"text":"Stratigraphy and pollen","status":"ok"}]}
        raw=json.dumps(report,ensure_ascii=False).encode()
        digest=hashlib.sha256(raw).hexdigest()
        metadata={"source_sha256":source,"reader_report_sha256":digest,"metadata_candidates":{"title":[{"value":"Unverified value","page":1,"line_start":1,"line_end":1,"evidence":text}]}}
        cite={"source_sha256":source,"reader_report_sha256":digest,"page_basis":"original","page":1,"start":2,"end":2+len(quote),"quote":quote}
        fake={**cite,"quote":"Invented quotation from a fake page."}
        ai={"status":"EXTRACTS_ONLY_NOT_VALIDATED","citations":[cite,fake]}
        files=[{"name":"reader.json","mimeType":"application/json","buffer":raw},
               {"name":"bib.json","mimeType":"application/json","buffer":json.dumps(metadata).encode()},
               {"name":"ai.json","mimeType":"application/json","buffer":json.dumps(ai).encode()}]
        with sync_playwright() as pw:
            bundled=Path(pw.chromium.executable_path)
            if not bundled.is_file() and (not chromium or (chromium=="/usr/bin/chromium" and not Path("/usr/lib/chromium/chromium").is_file())):
                self.skipTest("Chromium executable unavailable in this environment")
            browser=pw.chromium.launch(executable_path=None if bundled.is_file() else chromium,headless=True,args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1280,"height":900})
            errors=[]; requests=[]
            page.on("pageerror",lambda e: errors.append(str(e)))
            page.on("request",lambda r:requests.append(r.url))
            page.goto(self.url)
            page.locator("#importFiles").set_input_files(files)
            page.wait_for_function("document.querySelector('#docCount').textContent === '1'")
            self.assertEqual(page.locator("#pageCount").inner_text(),"2")
            self.assertIn("<script>test</script>.pdf",page.locator("#documentTitle").inner_text())
            self.assertNotIn("Unverified value",page.locator("#metadata").inner_text())
            self.assertIn(quote,page.locator("#citations").inner_text())
            self.assertIn("1 ta mos kelmagan",page.locator("#aiSummary").inner_text())
            self.assertNotIn("Invented quotation",page.locator("#citations").inner_text())
            page.locator("#query").fill("pollen")
            page.get_by_role("button",name="Qidirish").click()
            page.locator("#results button").click()
            self.assertIn("Stratigraphy",page.locator("#pageText").inner_text())
            page.locator("#prev").click()
            self.assertIn(quote,page.locator("#pageText").inner_text())
            self.assertEqual(errors,[])
            self.assertTrue(all(u in {self.url,self.url.rsplit("/",1)[0]+"/favicon.ico"} for u in requests), requests)
            page.locator("#clear").click()
            self.assertEqual(page.locator("#docCount").inner_text(),"0")
            self.assertEqual(page.locator("#citations").inner_text(),"")
            browser.close()

if __name__=="__main__":
    unittest.main()
