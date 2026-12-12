#!/usr/bin/env python3
"""Runtime provenance recorder for UzPaC model runs.

This module records where inputs came from and whether fallback,
interpolation, extrapolation, or synthetic data were used. It deliberately
never changes model values or selects replacement data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Canonical vocabulary is the union of the runtime recorder and the
# versioned scientific evidence registry. Keep legacy SYNTHETIC for
# backwards-compatible audit records; new generated/test data should use
# SYNTHETIC_TEST so it cannot be confused with a measured proxy.
PROVENANCE_CLASSES = {
    "OBSERVED",
    "PROXY",
    "EXTERNAL_DATA",
    "DERIVED",
    "RECONSTRUCTED",
    "MODELLED",
    "SCENARIO",
    "IMPUTED",
    "SYNTHETIC_TEST",
    "SYNTHETIC",  # legacy compatibility; never implies observed evidence
    "UNAVAILABLE",
    "UNKNOWN",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: str | Path) -> str | None:
    """Return a file's SHA-256, or None when the file is absent/unreadable."""
    file_path = Path(path)
    if not file_path.is_file():
        return None
    digest = hashlib.sha256()
    try:
        with file_path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


class ProvenanceRun:
    """Collect append-only provenance events for one calculation run."""

    def __init__(
        self,
        *,
        site_name: str,
        site_id: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        start_year: int | None = None,
        end_year: int | None = None,
        code_version: str | None = None,
        run_id: str | None = None,
    ) -> None:
        self.run_id = run_id or str(uuid.uuid4())
        self.started_at_utc = utc_now()
        self.site = {
            "site_id": site_id,
            "site_name": site_name,
            "latitude": latitude,
            "longitude": longitude,
        }
        self.period = {"start_year": start_year, "end_year": end_year}
        self.code_version = code_version or os.environ.get("UZPAC_CODE_VERSION")
        self.events: list[dict[str, Any]] = []

    def record(
        self,
        event_type: str,
        *,
        dataset_id: str,
        provenance_class: str = "UNKNOWN",
        source_kind: str | None = None,
        source_ref: str | None = None,
        file_path: str | Path | None = None,
        status: str = "used",
        method: str | None = None,
        temporal_coverage: str | None = None,
        version: str | None = None,
        units: str | None = None,
        fallback_type: str | None = None,
        fallback_reason: str | None = None,
        target_year: int | None = None,
        interpolation_bounds: tuple[int, int] | None = None,
        parameters: dict[str, Any] | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        """Append a source/fallback/interpolation/transformation event."""
        if provenance_class not in PROVENANCE_CLASSES:
            raise ValueError(f"Unknown provenance class: {provenance_class}")
        path_text = str(file_path) if file_path is not None else None
        event: dict[str, Any] = {
            "event_id": len(self.events) + 1,
            "timestamp_utc": utc_now(),
            "event_type": event_type,
            "dataset_id": dataset_id,
            "provenance_class": provenance_class,
            "source_kind": source_kind,
            "source_ref": source_ref,
            "file_path": path_text,
            "file_sha256": sha256_file(path_text) if path_text else None,
            "status": status,
            "method": method,
            "temporal_coverage": temporal_coverage,
            "version": version,
            "units": units,
            "fallback_type": fallback_type,
            "fallback_reason": fallback_reason,
            "target_year": target_year,
            "interpolation_bounds": list(interpolation_bounds) if interpolation_bounds else None,
            "parameters": parameters or {},
            "note": note,
        }
        self.events.append(event)
        return event

    def record_source(self, dataset_id: str, **metadata: Any) -> dict[str, Any]:
        return self.record("source", dataset_id=dataset_id, **metadata)

    def record_fallback(
        self, dataset_id: str, *, fallback_type: str, reason: str,
        provenance_class: str = "SYNTHETIC", **metadata: Any,
    ) -> dict[str, Any]:
        return self.record(
            "fallback", dataset_id=dataset_id,
            provenance_class=provenance_class, status="fallback_used",
            fallback_type=fallback_type, fallback_reason=reason, **metadata,
        )

    def record_interpolation(
        self, dataset_id: str, *, method: str, target_year: int,
        bounds: tuple[int, int] | None, extrapolation: bool = False,
        **metadata: Any,
    ) -> dict[str, Any]:
        return self.record(
            "interpolation", dataset_id=dataset_id,
            provenance_class=metadata.pop("provenance_class", "RECONSTRUCTED"),
            method=method, target_year=target_year,
            interpolation_bounds=bounds,
            status="extrapolation_used" if extrapolation else "interpolation_used",
            **metadata,
        )

    def record_missing(self, dataset_id: str, *, reason: str) -> dict[str, Any]:
        return self.record(
            "missing_source", dataset_id=dataset_id,
            provenance_class="UNAVAILABLE", status="unavailable", note=reason,
        )

    def summary(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for event in self.events:
            key = event["provenance_class"]
            counts[key] = counts.get(key, 0) + 1
        cache_events = [e for e in self.events if e["event_type"] == "cache"]
        cache_read_events = [e for e in cache_events if e["method"] == "json_cache_read"]
        cache_write_events = [e for e in cache_events if e["method"] == "json_cache_write"]
        cache_status_counts: dict[str, int] = {}
        for event in cache_events:
            status = event["status"]
            cache_status_counts[status] = cache_status_counts.get(status, 0) + 1

        return {
            "event_count": len(self.events),
            "fallback_count": sum(e["event_type"] == "fallback" for e in self.events),
            "interpolation_count": sum(e["event_type"] == "interpolation" for e in self.events),
            "extrapolation_count": sum(e["status"] == "extrapolation_used" for e in self.events),
            "missing_source_count": sum(e["event_type"] == "missing_source" for e in self.events),
            "cache_event_count": len(cache_events),
            "cache_read_count": len(cache_read_events),
            "cache_write_count": len(cache_write_events),
            "cache_read_error_count": sum(
                e["status"] in {"corrupt_json", "invalid_structure", "read_error"}
                for e in cache_read_events
            ),
            "cache_write_error_count": sum(e["status"] == "write_error" for e in cache_write_events),
            "cache_status_counts": cache_status_counts,
            "provenance_class_counts": counts,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "run_id": self.run_id,
            "started_at_utc": self.started_at_utc,
            "site": self.site,
            "period": self.period,
            "code_version": self.code_version,
            "summary": self.summary(),
            "events": self.events,
            "audit_note": (
                "This record describes provenance events observed by instrumented code. "
                "An absent event is not proof that a source or fallback was not used."
            ),
        }

    def write_json(self, path: str | Path) -> Path:
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return output


def _self_test() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        source = Path(temp_dir) / "input.csv"
        source.write_text("year,value\n2000,1\n", encoding="utf-8")
        run = ProvenanceRun(site_name="Axsikent", start_year=1900, end_year=2020)
        run.record_source(
            "TEST-CSV", provenance_class="PROXY", source_kind="local_file",
            file_path=source, version="test-v1", units="permil",
        )
        run.record_interpolation(
            "TEST-CSV", method="linear", target_year=1950, bounds=(1940, 1960),
        )
        run.record_fallback(
            "TEST-CLIMATE", fallback_type="synthetic_series",
            reason="test only: upstream source unavailable",
        )
        run.record_missing("TEST-SOIL", reason="test only: no source available")
        out = run.write_json(Path(temp_dir) / "audit" / "run.json")
        loaded = json.loads(out.read_text(encoding="utf-8"))
        assert loaded["summary"]["event_count"] == 4
        assert loaded["summary"]["fallback_count"] == 1
        assert loaded["summary"]["interpolation_count"] == 1
        assert loaded["summary"]["missing_source_count"] == 1
        assert loaded["events"][0]["file_sha256"] == sha256_file(source)
        assert loaded["events"][2]["provenance_class"] == "SYNTHETIC"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true", help="Run a temporary-file smoke test.")
    args = parser.parse_args()
    if args.self_test:
        _self_test()
        print("Provenance recorder self-test: PASS")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
