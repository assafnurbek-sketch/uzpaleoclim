"""Filesystem boundary helpers for user-requested result downloads."""
from __future__ import annotations

from pathlib import Path
from uzpac.science.quarantine_policy import is_quarantined


ALLOWED_RESULT_SUFFIXES = {".csv", ".html"}


def resolve_result_download(requested: str, results_root: str | Path = "results") -> Path:
    """Resolve an allowed result file while preventing traversal and symlink escape."""
    if not requested or "\x00" in requested:
        raise FileNotFoundError("No valid result path was supplied")
    root = Path(results_root).resolve()
    candidate = (Path.cwd() / requested).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise FileNotFoundError("Requested file is outside the results directory") from exc
    if is_quarantined("results/" + candidate.relative_to(root).as_posix()):
        raise FileNotFoundError("Quarantined legacy result")
    if candidate.suffix.lower() not in ALLOWED_RESULT_SUFFIXES or not candidate.is_file():
        raise FileNotFoundError("Requested result file does not exist or is not allowed")
    return candidate
