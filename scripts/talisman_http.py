"""Network policy shared by the F11 access audit and verified importer."""
import http.client
import signal
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.request

RETRIES = 4
RETRY_DELAY = 60


def transient(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in (408, 425, 429, 500, 502, 503, 504)
    if isinstance(exc, urllib.error.URLError):
        return transient(exc.reason)
    if isinstance(exc, ssl.SSLCertVerificationError):
        return False
    if isinstance(exc, socket.gaierror):
        return exc.errno == socket.EAI_AGAIN
    return isinstance(exc, (TimeoutError, ConnectionError, ssl.SSLEOFError,
                            http.client.IncompleteRead, http.client.RemoteDisconnected)) or (
        isinstance(exc, ssl.SSLError) and
        getattr(exc, 'reason', None) == 'UNEXPECTED_EOF_WHILE_READING'
    )


def _read(request, timeout, seconds):
    def deadline(signum, frame):
        raise TimeoutError(f"Live source exceeded {seconds}s total time")

    armed = hasattr(signal, "SIGALRM") and threading.current_thread() is threading.main_thread()
    if armed:
        previous = signal.signal(signal.SIGALRM, deadline)
        signal.alarm(seconds)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
            length = response.headers.get('Content-Length')
            if length and length.isdigit() and len(payload) < int(length):
                raise http.client.IncompleteRead(payload, int(length)-len(payload))
            return payload, response.status, response.headers
    finally:
        if armed:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)


def read_with_retry(request, timeout, seconds=120):
    for attempt in range(RETRIES + 1):
        try:
            return _read(request, timeout, seconds)
        except (OSError, http.client.HTTPException) as exc:
            if attempt == RETRIES or not transient(exc):
                raise
            if isinstance(exc, urllib.error.HTTPError):
                exc.close()
            print(f"F11 {request.host}: {type(exc).__name__}; retry "
                  f"{attempt+1}/{RETRIES} in {RETRY_DELAY}s", file=sys.stderr, flush=True)
            time.sleep(RETRY_DELAY)
