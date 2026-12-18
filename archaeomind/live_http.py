"""Loopback-only UI and API. Never expose this service publicly."""
import json
import shutil
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, quote

PAGE=Path(__file__).with_name("live_workspace.html")
CSP="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

def handler(lib):
    class PrivateHandler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def permitted(self):
            return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}" and (self.headers.get("Sec-Fetch-Site") not in {"cross-site","same-site"} or (self.path=="/" and self.headers.get("Sec-Fetch-Mode")=="navigate"))
        def response(self,status,body,mime="application/json; charset=utf-8",filename=None):
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Cross-Origin-Resource-Policy","same-origin")
            self.send_header("Content-Security-Policy",CSP)
            if filename: self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+quote(filename,safe=""))
            self.end_headers()
            self.wfile.write(body)
        def json(self,status,data):
            self.response(status,json.dumps(data,ensure_ascii=False).encode())
        def do_GET(self):
            if not self.permitted(): return self.json(403,{"error":"Local origin required"})
            try:
                u=urlsplit(self.path); q=parse_qs(u.query)
                if u.path=="/": return self.response(200,PAGE.read_bytes(),"text/html; charset=utf-8")
                if u.path=="/api/status": return self.json(200,lib.status())
                if u.path=="/api/catalog": return self.json(200,lib.catalog())
                if u.path=="/api/page": return self.json(200,lib.page(q["id"][0],int(q["page"][0])))
                if u.path=="/api/original":
                    p,name=lib.original(q["id"][0])
                    self.send_response(200)
                    self.send_header("Content-Type","application/octet-stream")
                    self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+quote(name,safe=""))
                    self.send_header("Content-Length",str(p.stat().st_size))
                    self.send_header("Cache-Control","no-store")
                    self.send_header("X-Content-Type-Options","nosniff")
                    self.send_header("Cross-Origin-Resource-Policy","same-origin")
                    self.end_headers()
                    with p.open("rb") as f: shutil.copyfileobj(f,self.wfile)
                    return
                if u.path=="/api/image":
                    rh,num=q["id"][0],int(q["page"][0])
                    lib.page(rh,num)
                    p,_=lib.original(rh)
                    with tempfile.TemporaryDirectory() as td:
                        out=Path(td)/"page.png"
                        if p.suffix==".pdf":
                            args=["pdftoppm","-f",str(num),"-l",str(num),"-scale-to","1500","-singlefile","-png",str(p),str(out.with_suffix(""))]
                        elif p.suffix in {".djvu",".djv"}:
                            args=["ddjvu","-format=ppm",f"-page={num}","-scale=100",str(p),str(out.with_suffix(".ppm"))]
                            subprocess.run(args,check=True,timeout=60,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                            from PIL import Image
                            with Image.open(out.with_suffix(".ppm")) as img:
                                img.thumbnail((1500,1500)); img.save(out)
                            args=None
                        else: return self.json(422,{"error":"Word: original download and extracted page text only"})
                        if args: subprocess.run(args,check=True,timeout=60,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                        return self.response(200,out.read_bytes(),"image/png")
                return self.json(404,{"error":"Not found"})
            except (KeyError,StopIteration,ValueError): return self.json(404,{"error":"Document/page unavailable"})
            except Exception: return self.json(503,{"error":"Operation unavailable"})
        def do_POST(self):
            if not self.permitted() or self.headers.get("Origin")!=f"http://127.0.0.1:{self.server.server_port}":
                return self.json(403,{"error":"Local origin required"})
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=16000 or self.headers.get("Content-Type")!="application/json": raise ValueError()
                q=json.loads(self.rfile.read(n))["question"]
                if not isinstance(q,str) or not q.strip() or len(q)>2000: raise ValueError()
                if self.path=="/api/search": result=lib.search(q)
                elif self.path=="/api/ask": result=lib.ask(q)
                else: return self.json(404,{"error":"Not found"})
                return self.json(200,result)
            except (ValueError,KeyError,TypeError): return self.json(422,{"error":"Invalid request or model unavailable"})
            except Exception: return self.json(503,{"error":"Operation unavailable; no unverified output"})
    return PrivateHandler

def serve(lib):
    with ThreadingHTTPServer(("127.0.0.1",8765),handler(lib)) as server:
        print("Private ArchaeoMind: http://127.0.0.1:8765",flush=True)
        server.serve_forever()
