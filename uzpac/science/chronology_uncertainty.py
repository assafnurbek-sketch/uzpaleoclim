"""Conservative age-uncertainty intervals for proxy observations.

This module converts source-reported marginal 2-sigma age uncertainties into
explicit age bounds. It deliberately does not invent an age-depth model,
interpolate uncertainties between dated horizons, or sample independent
chronology ensembles when cross-depth covariance is unavailable.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Iterable, Mapping


BP_REFERENCE_YEAR = 1950
_UNCERTAINTY_TO_YEARS = {
    "ka (2σ)": 1000.0,
    "yr (2σ)": 1.0,
}


@dataclass(frozen=True)
class AgeInterval:
    """A source-reported marginal age interval, expressed in calendar years BP."""

    age_years_bp: float
    lower_years_bp: float
    upper_years_bp: float
    uncertainty_2sigma_years: float
    source_uncertainty_unit: str
    basis: str = "reported_2sigma"
    dependence_status: str = "cross_depth_covariance_not_provided"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BayesianReadiness:
    """Evidence gate for fitting a proxy-specific hierarchical Bayesian model."""

    status: str
    blockers: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {"status": self.status, "blockers": list(self.blockers)}


def _finite_number(value: Any, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a finite number.") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite number.")
    return number


def age_interval_from_reported_uncertainty(
    age_years_bp: float,
    uncertainty_value: float | None,
    uncertainty_unit: str | None,
) -> AgeInterval | None:
    """Return a marginal interval only when a source explicitly reports 2-sigma.

    The interval is age +/- reported 2-sigma width. No Gaussian probability
    interpretation is added, and no relationship between different depths is
    assumed. Missing or unsupported uncertainty metadata returns None.
    """
    age = _finite_number(age_years_bp, "age_years_bp")
    if uncertainty_value is None or uncertainty_unit is None:
        return None
    if uncertainty_unit not in _UNCERTAINTY_TO_YEARS:
        return None

    uncertainty = _finite_number(uncertainty_value, "uncertainty_value")
    if uncertainty < 0:
        raise ValueError("uncertainty_value cannot be negative.")
    width = uncertainty * _UNCERTAINTY_TO_YEARS[uncertainty_unit]
    lower = age - width
    upper = age + width
    return AgeInterval(
        age_years_bp=age,
        lower_years_bp=lower,
        upper_years_bp=upper,
        uncertainty_2sigma_years=width,
        source_uncertainty_unit=uncertainty_unit,
    )


def age_interval_to_ce(interval: AgeInterval) -> tuple[float, float]:
    """Convert BP bounds to ordered CE bounds using the source's 1950 BP origin."""
    lower_ce = BP_REFERENCE_YEAR - interval.upper_years_bp
    upper_ce = BP_REFERENCE_YEAR - interval.lower_years_bp
    return lower_ce, upper_ce


def summarize_observation_uncertainty(
    observations: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """Summarize linked/unlinked records without imputing missing uncertainties."""
    total = 0
    linked = 0
    unsupported = 0
    by_source: dict[str, dict[str, int]] = {}

    for observation in observations:
        total += 1
        source_id = str(observation.get("source_id") or "UNKNOWN")
        bucket = by_source.setdefault(source_id, {"total": 0, "linked": 0, "unlinked": 0})
        bucket["total"] += 1
        interval = age_interval_from_reported_uncertainty(
            observation.get("age_years_bp"),
            observation.get("age_uncertainty"),
            observation.get("age_uncertainty_unit"),
        )
        if interval is None:
            bucket["unlinked"] += 1
            unsupported += 1
        else:
            bucket["linked"] += 1
            linked += 1

    return {
        "total_observations": total,
        "observations_with_reported_2sigma_interval": linked,
        "observations_without_usable_interval": unsupported,
        "coverage_fraction": linked / total if total else None,
        "by_source": by_source,
        "policy": (
            "Intervals are marginal source-reported 2-sigma bounds only. "
            "No interpolation, age-depth covariance, or chronology ensemble is inferred."
        ),
    }


def assess_bayesian_hierarchical_readiness(
    evidence: Mapping[str, Any],
) -> BayesianReadiness:
    """Fail closed unless proxy-specific calibration and hierarchical evidence exist."""
    requirements = (
        ("proxy_response_function_documented", "proxy-specific response function is not documented"),
        ("instrumental_calibration_available", "overlapping instrumental calibration is unavailable"),
        ("independent_validation_available", "independent validation evidence is unavailable"),
        ("chronology_covariance_available", "age-depth chronology covariance is unavailable"),
        ("measurement_error_characterized", "proxy measurement error is not characterized"),
        ("site_metadata_verified", "site and archive metadata are not fully verified"),
    )
    blockers = [message for key, message in requirements if evidence.get(key) is not True]
    site_count = evidence.get("independent_site_count", 0)
    try:
        enough_sites = int(site_count) >= 2
    except (TypeError, ValueError):
        enough_sites = False
    if not enough_sites:
        blockers.append("at least two independently characterized sites are required for partial pooling")
    return BayesianReadiness("READY_FOR_MODEL_FIT" if not blockers else "BLOCKED", tuple(blockers))


def summarize_dataset(dataset: Mapping[str, Any]) -> dict[str, Any]:
    """Create a compact chronology summary from the existing ingestion audit."""
    observations = dataset.get("observations", [])
    summary = summarize_observation_uncertainty(observations)
    summary["source_id"] = dataset.get("source", {}).get("source_id", "UNKNOWN")
    summary["site"] = dataset.get("source", {}).get("site", "UNKNOWN")
    summary["source_file"] = dataset.get("source", {}).get("noaa_path")
    summary["clean_file"] = dataset.get("source", {}).get("clean_path")
    source = dataset.get("source", {})
    summary["age_model_method_status"] = (
        source.get("age_model_method_status")
        or "NOT_DOCUMENTED_IN_INSPECTED_NOAA_EXPORT"
    )
    summary["age_model_method_source"] = source.get("age_model_method_source")
    summary["reported_u_th_horizon_count"] = source.get("reported_u_th_horizon_count")
    summary["age_unit_verification_status"] = (
        source.get("age_unit_verification_status")
        or source.get("age_unit_source_status")
    )
    summary["age_unit_source_url"] = source.get("age_unit_source_url")
    summary["repository_file_header_status"] = source.get("repository_file_header_status")
    summary["source_copy_integrity_status"] = source.get("source_copy_integrity_status")
    summary["noaa_age_model_method_field_status"] = (
        source.get("noaa_age_model_method_field_status")
        or "NOT_RECORDED"
    )
    summary["age_uncertainty_status"] = (
        source.get("age_uncertainty_status")
        or "SOURCE_REPORTED_INTERVALS_ONLY_WHERE_EXACTLY_LINKED"
    )
    summary["chronology_ensemble_status"] = (
        source.get("chronology_ensemble_status")
        or "BLOCKED_COVARIANCE_NOT_AVAILABLE"
    )
    return summary
