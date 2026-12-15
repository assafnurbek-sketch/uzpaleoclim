"""Authenticated, revision-checked edits for the canonical archaeological registry."""
from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .site_registry import (
    REGION_CATALOG,
    RegistryContractError,
    canonical_registry_path,
    interval_to_astronomical,
    SITE_ID_PATTERN,
    validate_crosswalk,
    validate_occupation_chronology,
)


MAX_EDITOR_BODY_BYTES = 131_072
EDITABLE_FIELDS = {
    "region_id",
    "candidate_region_ids",
    "classification_status",
    "classification_source",
    "occupation_chronology",
}
_WRITE_LOCK = threading.RLock()


class RegistryEditError(ValueError):
    def __init__(self, message: str, code: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.status = status


def _read_document(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RegistryEditError(
            "The site registry could not be read as valid JSON.",
            "registry_unavailable",
            503,
        ) from exc


def _revision(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _is_https_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value.strip())
    except ValueError:
        return False
    return parsed.scheme == "https" and bool(parsed.netloc)


def get_admin_token() -> str:
    token = os.environ.get("UZPAC_REGISTRY_ADMIN_TOKEN", "")
    if len(token) < 32:
        raise RegistryEditError(
            "Registry editing is disabled: set UZPAC_REGISTRY_ADMIN_TOKEN to a secret of at least 32 characters.",
            "registry_editor_disabled",
            503,
        )
    return token


def authorize_admin(headers: Any, host: str, require_same_origin: bool = False) -> None:
    expected = get_admin_token()
    supplied = headers.get("Authorization", "")
    scheme, separator, token = supplied.partition(" ")
    if (
        not separator
        or scheme.casefold() != "bearer"
        or not hmac.compare_digest(token, expected)
    ):
        raise RegistryEditError("Registry admin authorization is required.", "unauthorized", 401)

    if require_same_origin:
        origin = headers.get("Origin", "")
        try:
            parsed = urlsplit(origin)
        except ValueError:
            parsed = None
        if (
            parsed is None
            or parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.netloc.casefold() != host.casefold()
        ):
            raise RegistryEditError(
                "Registry edits must come from this site.",
                "invalid_origin",
                403,
            )


def _require_persistent_path() -> Path:
    if not os.environ.get("UZPAC_SITE_REGISTRY_FILE", "").strip():
        raise RegistryEditError(
            "Registry editing is disabled until UZPAC_SITE_REGISTRY_FILE points to persistent storage.",
            "registry_storage_not_configured",
            503,
        )
    return canonical_registry_path()


def read_registry_for_editor() -> tuple[dict[str, Any], str]:
    path = _require_persistent_path()
    errors = validate_crosswalk()
    if errors:
        raise RegistryEditError(
            "The site registry crosswalk is invalid: " + "; ".join(errors[:3]),
            "registry_contract_invalid",
            503,
        )
    raw = path.read_bytes()
    sites = json.loads(raw.decode("utf-8"))
    regions = _read_document(REGION_CATALOG)
    return {"sites": sites, "regions": regions}, _revision(raw)


def _validate_source(source: Any, citation_required: bool = False) -> None:
    if not isinstance(source, dict):
        raise RegistryEditError("A source citation must be an object.", "invalid_citation")
    citation_status = source.get("citation_status")
    if citation_status is not None and citation_status not in {"verified", "unverified"}:
        raise RegistryEditError(
            "Citation status must be verified or unverified.",
            "invalid_citation",
        )
    url = source.get("url")
    if url not in (None, "") and not _is_https_url(url):
        raise RegistryEditError("Source URLs must use HTTPS.", "invalid_citation")
    if citation_required and (
        citation_status != "verified"
        or not isinstance(source.get("reference"), str)
        or not source["reference"].strip()
        or not _is_https_url(url)
    ):
        raise RegistryEditError(
            "Confirmed classifications and documented phases require a verified HTTPS citation.",
            "verified_citation_required",
        )
    for key in ("reference", "type", "locator", "notes"):
        value = source.get(key)
        if value is not None and (
            not isinstance(value, str) or len(value) > (4000 if key == "notes" else 1000)
        ):
            raise RegistryEditError(f"Source field {key!r} is invalid.", "invalid_citation")


def _validate_changes(
    site: dict[str, Any],
    changes: dict[str, Any],
    region_ids: set[str],
) -> dict[str, Any]:
    unknown = set(changes) - EDITABLE_FIELDS
    if unknown:
        raise RegistryEditError(
            "Only geographic classification and occupation chronology fields can be edited.",
            "immutable_site_field",
        )
    if not changes:
        raise RegistryEditError("At least one editable field is required.", "empty_update")

    updated = dict(site)
    updated.update(changes)
    region_id = updated.get("region_id")
    if region_id is not None and (not isinstance(region_id, str) or region_id not in region_ids):
        raise RegistryEditError("The selected region is not in the region catalog.", "invalid_region")
    candidates = updated.get("candidate_region_ids", [])
    if (
        not isinstance(candidates, list)
        or any(not isinstance(value, str) or value not in region_ids for value in candidates)
        or len(candidates) != len(set(candidates))
        or (region_id is not None and region_id in candidates)
    ):
        raise RegistryEditError("Candidate regions must be unique catalog IDs.", "invalid_region")

    classification_status = updated.get("classification_status")
    if classification_status not in {"verified", "needs_review"}:
        raise RegistryEditError("Geographic status must be verified or needs_review.", "invalid_region")
    source = updated.get("classification_source")
    if classification_status == "verified":
        if region_id is None:
            raise RegistryEditError("A verified classification requires a confirmed region.", "invalid_region")
        _validate_source(source, citation_required=True)
    elif source is not None:
        _validate_source(source)

    chronology = updated.get("occupation_chronology")
    if not isinstance(chronology, dict):
        raise RegistryEditError("Occupation chronology must be an object.", "invalid_chronology")
    try:
        validate_occupation_chronology(site["site_id"], chronology)
    except RegistryContractError as exc:
        raise RegistryEditError(str(exc), "invalid_chronology") from exc

    for phase in chronology["phases"]:
        phase_source = phase.get("source")
        if phase_source is not None:
            _validate_source(phase_source, citation_required=phase["status"] == "documented")
        elif phase["status"] == "documented":
            raise RegistryEditError(
                "Documented phases require a verified HTTPS citation.",
                "verified_citation_required",
            )
        date_range = phase.get("date_range")
        if date_range is not None:
            if not isinstance(date_range, dict):
                raise RegistryEditError("Phase date_range must be an object.", "invalid_chronology")
            try:
                interval_to_astronomical(
                    date_range["start"],
                    date_range["end"],
                    date_range["convention"],
                    date_range.get("start_uncertainty", 0),
                    date_range.get("end_uncertainty", 0),
                    date_range.get("bp_reference_year", 1950),
                )
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise RegistryEditError(
                    f"Invalid occupation phase bounds: {exc}",
                    "invalid_chronology",
                ) from exc

    return updated


def save_site_update(
    payload: Any,
    expected_revision: str | None,
) -> tuple[dict[str, Any], str]:
    if not isinstance(payload, dict):
        raise RegistryEditError("The edit payload must be a JSON object.", "invalid_payload")
    if not expected_revision:
        raise RegistryEditError(
            "A registry revision is required for every edit.",
            "precondition_required",
            428,
        )
    site_id = payload.get("site_id")
    changes = payload.get("changes")
    reason = payload.get("reason")
    editor = payload.get("editor", "")
    if not isinstance(site_id, str) or not SITE_ID_PATTERN.fullmatch(site_id):
        raise RegistryEditError("A canonical site ID is required.", "invalid_site_id")
    if not isinstance(changes, dict):
        raise RegistryEditError("Changes must be an object.", "invalid_payload")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 1000:
        raise RegistryEditError("A brief edit reason is required.", "invalid_reason")
    if not isinstance(editor, str) or len(editor) > 80:
        raise RegistryEditError("Editor name must be at most 80 characters.", "invalid_editor")

    path = _require_persistent_path()
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with _WRITE_LOCK, lock_path.open("a+b") as lock_stream:
        fcntl.flock(lock_stream.fileno(), fcntl.LOCK_EX)
        try:
            raw = path.read_bytes()
            current_revision = _revision(raw)
            if expected_revision.strip('"') != current_revision:
                raise RegistryEditError(
                    "The registry changed since it was loaded. Reload it before saving.",
                    "revision_conflict",
                    412,
                )
            sites = json.loads(raw.decode("utf-8"))
            catalog = _read_document(REGION_CATALOG)
            region_ids = {
                region["id"] for region in catalog.get("regions", [])
                if isinstance(region, dict) and isinstance(region.get("id"), str)
            }
            target_index = next(
                (index for index, site in enumerate(sites) if site.get("site_id") == site_id),
                None,
            )
            if target_index is None:
                raise RegistryEditError("The canonical site ID was not found.", "site_not_found", 404)

            old_site = sites[target_index]
            updated = _validate_changes(old_site, changes, region_ids)
            created_at = datetime.now(timezone.utc).isoformat()
            updated["curation_metadata"] = {
                "edited_at": created_at,
                "edited_by": editor.strip(),
                "change_reason": reason.strip(),
            }
            sites[target_index] = updated
            new_raw = (json.dumps(sites, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
            new_revision = _revision(new_raw)

            revision_dir = path.parent / (path.name + ".revisions")
            revision_dir.mkdir(parents=True, exist_ok=True)
            stamp = created_at.replace(":", "-").replace(".", "-")
            backup = revision_dir / f"{site_id}_{stamp}_{current_revision[:12]}.json"
            backup.write_text(
                json.dumps(
                    {
                        "site_id": site_id,
                        "revision_before": current_revision,
                        "created_at": created_at,
                        "edited_by": editor.strip(),
                        "reason": reason.strip(),
                        "site_before": old_site,
                    },
                    ensure_ascii=False,
                    indent=2,
                ) + "\n",
                encoding="utf-8",
            )

            descriptor, temporary_name = tempfile.mkstemp(
                prefix=path.name + ".",
                suffix=".tmp",
                dir=path.parent,
            )
            try:
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(new_raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.chmod(temporary_name, path.stat().st_mode & 0o777)
                os.replace(temporary_name, path)
            finally:
                if os.path.exists(temporary_name):
                    os.unlink(temporary_name)
            return {"site": updated}, new_revision
        finally:
            fcntl.flock(lock_stream.fileno(), fcntl.LOCK_UN)
