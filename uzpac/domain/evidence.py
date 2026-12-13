"""Strict evidence vocabulary and fail-closed dataset eligibility rules."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class EvidenceClass(str, Enum):
    OBSERVED = "OBSERVED"
    PROXY = "PROXY"
    EXTERNAL_DATA = "EXTERNAL_DATA"
    DERIVED = "DERIVED"
    RECONSTRUCTED = "RECONSTRUCTED"
    MODELLED = "MODELLED"
    SCENARIO = "SCENARIO"
    IMPUTED = "IMPUTED"
    SYNTHETIC_TEST = "SYNTHETIC_TEST"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


class ScientificEvidenceError(ValueError):
    """Raised when an input does not meet the declared scientific evidence policy."""


@dataclass(frozen=True)
class DatasetEvidence:
    dataset_id: str
    evidence_class: EvidenceClass
    units: str
    source_ref: str
    sha256: str
    review_status: str
    temporal_coverage: str | None = None
    spatial_coverage: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("dataset_id", "units", "source_ref", "sha256", "review_status"):
            if not str(getattr(self, field_name)).strip():
                raise ScientificEvidenceError(f"{field_name} is required")
        digest = self.sha256.lower()
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ScientificEvidenceError("sha256 must be a 64-character hexadecimal digest")
        object.__setattr__(self, "sha256", digest)

    @property
    def calibration_eligible(self) -> bool:
        return (
            self.review_status.upper() == "VERIFIED"
            and self.evidence_class in {
                EvidenceClass.OBSERVED,
                EvidenceClass.PROXY,
                EvidenceClass.EXTERNAL_DATA,
                EvidenceClass.RECONSTRUCTED,
            }
        )

    def require_calibration_eligible(self) -> None:
        if not self.calibration_eligible:
            raise ScientificEvidenceError(
                f"Dataset {self.dataset_id!r} is not approved for calibration "
                f"(class={self.evidence_class.value}, review={self.review_status})"
            )
