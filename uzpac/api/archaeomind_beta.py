"""Public static workspace only; no access to private research data or model runtime."""
from pathlib import Path

PAGE = Path(__file__).resolve().parents[2] / "frontend" / "archaeomind_beta.html"
CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
       "connect-src 'none'; img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def serve_archaeomind_beta(handler):
    try:
        body = PAGE.read_bytes()
    except OSError:
        handler.send_error(503, "ArchaeoMind Beta workspace unavailable")
        return
    handler.send_response(200)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header("Content-Security-Policy", CSP)
    handler.end_headers()
    handler.wfile.write(body)
