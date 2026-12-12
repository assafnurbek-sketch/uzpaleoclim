"""Stable API error taxonomy, independent of HTTP framework details."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class APIError(Exception):
    message: str
    code: str
    status: int


class RequestValidationError(APIError):
    def __init__(self, message: str):
        super().__init__(message, "invalid_request", 400)


class ScientificInputUnavailable(APIError):
    def __init__(self, message: str):
        super().__init__(message, "scientific_input_unavailable", 422)


class UpstreamDataUnavailable(APIError):
    def __init__(self, message: str):
        super().__init__(message, "upstream_data_unavailable", 503)


class InternalAnalysisError(APIError):
    def __init__(self, message: str = "The analysis could not be completed."):
        super().__init__(message, "internal_analysis_error", 500)


def error_payload(error: APIError) -> tuple[int, dict[str, object]]:
    return error.status, {"ok": False, "error": error.code, "message": error.message}
