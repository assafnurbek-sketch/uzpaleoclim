"""Versioned method and run-manifest contracts; no model calculations occur here."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .evidence import DatasetEvidence


@dataclass(frozen=True)
class MethodCard:
    method_id: str
    module_id: str
    version: str
    rationale: str
    references: tuple[str, ...]
    equations_and_parameters: dict[str, Any]
    calibration_period: str
    validation_design: str
    outputs_and_units: dict[str, str]
    uncertainty_method: str
    failure_modes: tuple[str, ...]
    acceptance_tests: tuple[str, ...]
    implementation_status: str

    def validate(self) -> None:
        required = (
            "method_id", "module_id", "version", "rationale",
            "calibration_period", "validation_design", "uncertainty_method",
            "implementation_status",
        )
        missing = [name for name in required if not str(getattr(self, name)).strip()]
        if missing:
            raise ValueError(f"MethodCard missing required fields: {', '.join(missing)}")
        if not self.module_id.startswith("M") or len(self.module_id) != 3:
            raise ValueError("module_id must use the M01–M15 form")
        if not self.outputs_and_units:
            raise ValueError("outputs_and_units must declare at least one output")


@dataclass
class RunManifest:
    site_id: str
    site_name: str
    latitude: float
    longitude: float
    start_year: int
    end_year: int
    code_version: str
    method: MethodCard
    parameters: dict[str, Any] = field(default_factory=dict)
    inputs: list[DatasetEvidence] = field(default_factory=list)
    outputs: list[dict[str, Any]] = field(default_factory=list)
    unavailable_events: list[dict[str, str]] = field(default_factory=list)
    regional_context: dict[str, Any] | None = None
    run_id: str = field(default_factory=lambda: str(uuid4()))
    started_at_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def validate(self) -> None:
        if not self.site_id or not self.site_name or not self.code_version:
            raise ValueError("site identity and code_version are required")
        if not (-90 <= self.latitude <= 90 and -180 <= self.longitude <= 180):
            raise ValueError("coordinates are outside valid latitude/longitude bounds")
        if self.start_year > self.end_year:
            raise ValueError("start_year must not exceed end_year")
        self.method.validate()
        if self.regional_context is not None:
            context = self.regional_context
            required = {"region_id", "membership_status", "period", "feature_values",
                        "model_role", "proxy_adjustment_applied", "regional_correction_coefficients"}
            missing = required - set(context)
            if missing:
                raise ValueError(f"regional_context missing fields: {', '.join(sorted(missing))}")
            status = context["membership_status"]
            if status not in {"confirmed_with_citation", "candidate", "unresolved"}:
                raise ValueError("regional_context membership_status is invalid")
            if status == "confirmed_with_citation" and not context.get("membership_evidence_id"):
                raise ValueError("confirmed regional context requires membership_evidence_id")
            if status != "confirmed_with_citation" and context["feature_values"]:
                raise ValueError("candidate/unresolved regional context cannot inject feature values")
            if status == "confirmed_with_citation":
                for feature in context["feature_values"]:
                    if not context.get("source_ids", {}).get(feature):
                        raise ValueError(f"regional context feature {feature} requires source_ids")
                    if not context.get("evidence_classes", {}).get(feature):
                        raise ValueError(f"regional context feature {feature} requires evidence_classes")
                    if feature not in context.get("uncertainty", {}):
                        raise ValueError(f"regional context feature {feature} requires uncertainty")
            if context["proxy_adjustment_applied"] is not False:
                raise ValueError("regional context cannot adjust proxy values")
            if context["regional_correction_coefficients"] is not None:
                raise ValueError("regional correction coefficients require a separately validated method")
            expected_role = (
                "contextual_covariates_and_stratification"
                if status == "confirmed_with_citation"
                else "candidate_context_only_not_injected"
            )
            if context["model_role"] != expected_role:
                raise ValueError("regional_context model_role conflicts with membership status")

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return {
            "schema_version": "1.0.0",
            "run_id": self.run_id,
            "started_at_utc": self.started_at_utc,
            "site": {
                "site_id": self.site_id,
                "site_name": self.site_name,
                "latitude": self.latitude,
                "longitude": self.longitude,
            },
            "period": {"start_year": self.start_year, "end_year": self.end_year},
            "code_version": self.code_version,
            "method": asdict(self.method),
            "parameters": self.parameters,
            "inputs": [
                {
                    **asdict(item),
                    "evidence_class": item.evidence_class.value,
                    "calibration_eligible": item.calibration_eligible,
                }
                for item in self.inputs
            ],
            "outputs": self.outputs,
            "unavailable_events": self.unavailable_events,
            "regional_context": self.regional_context,
        }
