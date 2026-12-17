from io import BytesIO
import ssl
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from unittest.mock import patch, call
from urllib.error import URLError, HTTPError
from scripts import talisman_http as http
from scripts import audit_talisman_f11_source_access as audit
from scripts import import_talisman_f11_sources as importer

URL = importer.SOURCES[0]["url"]


def response(payload=b"verified", length="8"):
    stream = BytesIO(payload)
    stream.status = 200
    stream.headers = {"Content-Length": length}
    return stream


@patch.object(http.time, "sleep")
@patch.object(http.urllib.request, "urlopen")
class RetryTests(unittest.TestCase):
    def test_ssl_eof_then_success_on_fifth(self, open_url, sleep):
        open_url.side_effect = [URLError(ssl.SSLEOFError("EOF")) for _ in range(4)] + [response()]
        self.assertEqual(importer.download(URL), b"verified")
        self.assertEqual(open_url.call_count, 5)
        self.assertEqual(sleep.call_args_list, [call(60)] * 4)

    def test_final_error_propagates(self, open_url, sleep):
        open_url.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            importer.download(URL)
        self.assertEqual(open_url.call_count, 5)
        self.assertEqual(sleep.call_args_list, [call(60)] * 4)

    def test_permanent_errors(self, open_url, sleep):
        for error in [HTTPError(URL,403,"denied",{},None),
                      URLError(ssl.SSLCertVerificationError("invalid cert"))]:
            open_url.side_effect = error
            with self.assertRaises(type(error)):
                importer.download(URL)
        self.assertEqual(open_url.call_count, 2)
        sleep.assert_not_called()

    def test_partial_bytes_not_combined(self, open_url, sleep):
        open_url.side_effect = [response(b"xx"),response()]
        self.assertEqual(importer.download(URL), b"verified")
        sleep.assert_called_once_with(60)

    def test_audit_keeps_fetch_failed(self, open_url, sleep):
        open_url.side_effect = [HTTPError(URL,503,"unavailable",{},None) for _ in range(5)]
        with TemporaryDirectory() as d:
            result = audit.bounded_fetch(audit.SOURCES[0],Path(d))
            self.assertEqual(result["download_status"],"FETCH_FAILED")
            self.assertEqual(result["http_status"],503)
            self.assertFalse(list(Path(d).iterdir()))
        self.assertEqual(sleep.call_args_list,[call(60)]*4)
