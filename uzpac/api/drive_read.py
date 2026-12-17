"""Read-only, manifest-pinned research data; never silently use local fallback."""
import hashlib
import json
import logging
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from contextlib import contextmanager
from threading import BoundedSemaphore

ROOT = Path(__file__).resolve().parents[2]
TABLES = {
    "terrain": "terrain_points.csv",
    "stations": "noaa_station_input.csv",
    "basins": "modern_basins.csv",
}
PREFIX = "dem_integration/data/dem_integration/"
ARCHIVE = "UzPac:UzPaC/12_Research/2026-12-17/files/"
SLOT = BoundedSemaphore(1)
MAX_BYTES = 16 * 1024 * 1024
ID = re.compile(r"[A-Za-z0-9_-]{1,200}")
DRIVE_API = "https://www.googleapis.com/drive/v3/files"
FOLDER = "application/vnd.google-apps.folder"
READONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"


def _records():
    rows = json.loads((ROOT / "data/drive_research/sources.json").read_text())
    records = {}
    for row in rows:
        path = row["path"]
        if not path.startswith(PREFIX):
            continue
        name = path[len(PREFIX):]
        if (not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
                or name in (".", "..") or name in records
                or type(row["bytes"]) is not int or not 0 < row["bytes"] <= MAX_BYTES
                or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"])):
            raise RuntimeError("Invalid archive manifest")
        records[name] = row
    if not records:
        raise RuntimeError("Empty approved manifest")
    return records


def _verify(p, row):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    if p.stat().st_size != row["bytes"] or h.hexdigest() != row["sha256"]:
        raise RuntimeError("Drive data mismatch")
    return h.hexdigest()


class _GoogleReader:
    """Only GET/list/media, with a service account token scoped to drive.readonly."""
    def __init__(self, session, root_id):
        if not ID.fullmatch(root_id):
            raise RuntimeError("Invalid Drive folder ID")
        self.session = session
        self.root_id = root_id
        self.folders = {}

    def _find(self, parent, name, folder):
        if not ID.fullmatch(parent) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            raise RuntimeError("Invalid approved Drive path")
        query = f"'{parent}' in parents and name = '{name}' and trashed = false"
        matches = []
        params = dict(q=query, fields="nextPageToken,files(id,name,mimeType,size)",
                      pageSize=100, supportsAllDrives="true",
                      includeItemsFromAllDrives="true")
        for _ in range(10):
            with self.session.get(DRIVE_API, params=params, timeout=(10, 20),
                                  allow_redirects=False) as response:
                if response.status_code != 200:
                    raise RuntimeError("Drive lookup unavailable")
                body = response.json()
            matches.extend(body.get("files", []))
            if len(matches) > 1:
                raise RuntimeError("Ambiguous Drive source")
            if not body.get("nextPageToken"):
                break
            params["pageToken"] = body["nextPageToken"]
        else:
            raise RuntimeError("Drive lookup exceeded page limit")
        if len(matches) != 1:
            raise RuntimeError("Drive source not found")
        item = matches[0]
        mime = item.get("mimeType", "")
        if (not ID.fullmatch(item.get("id", "")) or item.get("name") != name
                or (folder and mime != FOLDER)
                or (not folder and (not mime or mime.startswith("application/vnd.google-apps.")))):
            raise RuntimeError("Unexpected Drive source")
        return item

    def copy_path(self, relative, dest, max_bytes, expected_bytes=None):
        parts = relative.split("/")
        if not parts or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", part)
                            or part in (".", "..") for part in parts):
            raise RuntimeError("Invalid approved Drive path")
        parent = self.root_id
        for part in parts[:-1]:
            key = parent, part
            if key not in self.folders:
                self.folders[key] = self._find(parent, part, True)["id"]
            parent = self.folders[key]
        item = self._find(parent, parts[-1], False)
        try:
            size = int(item["size"])
        except (KeyError, ValueError, TypeError):
            raise RuntimeError("Drive size unavailable") from None
        if not 0 < size <= max_bytes or (expected_bytes is not None and size != expected_bytes):
            raise RuntimeError("Drive size mismatch")
        deadline = time.monotonic() + 180
        with self.session.get(DRIVE_API + "/" + item["id"],
                              params={"alt": "media", "supportsAllDrives": "true"},
                              stream=True, timeout=(10, 20), allow_redirects=False) as response:
            if response.status_code != 200:
                raise RuntimeError("Drive download unavailable")
            total = 0
            with dest.open("wb") as stream:
                for block in response.iter_content(65536):
                    total += len(block)
                    if total > size or time.monotonic() > deadline:
                        raise RuntimeError("Drive download exceeded manifest size")
                    stream.write(block)
            if total != size:
                raise RuntimeError("Drive download incomplete")

    def copy(self, row, dest):
        self.copy_path(row["path"], dest, row["bytes"], row["bytes"])


@contextmanager
def service_reader(config, root_id):
    # The credential stays in Render's secret file. No write scope is requested.
    try:
        from google.oauth2.service_account import Credentials
        from google.auth.transport.requests import AuthorizedSession
        info = json.loads(Path(config).read_text())
        if (info.get("type") != "service_account"
                or info.get("token_uri") != "https://oauth2.googleapis.com/token"):
            raise RuntimeError("Expected dedicated Google service account")
        credentials = Credentials.from_service_account_info(info, scopes=[READONLY_SCOPE])
        session = AuthorizedSession(credentials, refresh_timeout=20)
    except Exception:
        raise RuntimeError("Read-only Drive credentials unavailable") from None
    try:
        yield _GoogleReader(session, root_id)
    finally:
        session.close()


@contextmanager
def _reader():
    config = os.environ.get("UZPAC_DRIVE_READ_CONFIG")
    if not config or not Path(config).is_file():
        raise RuntimeError("No Drive reader configured")
    root_id = os.environ.get("UZPAC_DRIVE_FOLDER_ID")
    if root_id:
        with service_reader(config, root_id) as reader:
            yield reader.copy
    else:
        # Existing archive verification runner. Production should use a dedicated
        # service account (above), never copy the archive writer credential there.
        def copy(row, dest):
            subprocess.run(
                ["rclone", "--config", config, "copyto", ARCHIVE + row["path"], str(dest),
                 "--max-transfer", str(row["bytes"]) + "B", "--cutoff-mode", "HARD", "--retries", "1",
                 "--low-level-retries", "2", "--timeout", "15s", "--contimeout", "10s"],
                timeout=40, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        yield copy


@contextmanager
def verified_snapshot(names):
    """Yield a complete, verified temporary directory, or no directory at all."""
    names = tuple(names)
    records = _records()
    if not names or len(set(names)) != len(names) or any(n not in records for n in names):
        raise KeyError("Unapproved source")
    if not SLOT.acquire(blocking=False):
        raise RuntimeError("Reader busy")
    try:
        with tempfile.TemporaryDirectory() as d, _reader() as copy:
            root = Path(d)
            try:
                for name in names:
                    copy(records[name], root / name)
                    _verify(root / name, records[name])
            except Exception as exc:
                logging.getLogger(__name__).warning("Drive verification failed for approved table %s (%s)", name, type(exc).__name__)
                # The public API must never expose credential or transport details.
                raise RuntimeError("Verified Drive source unavailable") from None
            yield root
    finally:
        SLOT.release()


@contextmanager
def verified_table(key):
    if key not in TABLES:
        raise KeyError(key)
    name = TABLES[key]
    with verified_snapshot([name]) as root:
        yield root / name, _records()[name]["sha256"]
