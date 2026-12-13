"""Read-only Phase 3/4 calibration, validation, and uncertainty status report.

This endpoint reports recorded evidence and available methods. It does not fit
models, fetch data, or promote exploratory results to scientific reconstructions.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from uzpac.science.chronology_uncertainty import assess_bayesian_hierarchical_readiness

ROOT = Path(__file__).resolve().parents[2]


def _load(relative_path: str) -> dict[str, Any]:
    path = (ROOT / relative_path).resolve()
    if ROOT not in path.parents or not path.is_file():
        raise ValueError(f"Required registry is unavailable: {relative_path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Registry must contain a JSON object: {relative_path}")
    return value


def build_calibration_validation_report() -> dict[str, Any]:
    """Summarize calibration provenance, archive readiness and validation methods."""
    registry = _load("data/calibration_registry.json")
    policy = registry.get("policy", {})
    datasets = registry.get("datasets", [])
    if not isinstance(datasets, list):
        raise ValueError("Calibration registry datasets must be a list.")

    def summarize(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "id": item.get("id"),
                "status": item.get("status"),
                "calibration_eligibility": item.get("calibration_eligibility"),
                "proxy_use_status": item.get("proxy_use_status"),
                "paleo_reconstruction_eligibility": item.get("paleo_reconstruction_eligibility"),
                "instrumental_transfer_calibration": item.get("instrumental_transfer_calibration"),
                "reasons": item.get("reasons", []),
            }
            for item in items
        ]

    speleo = [
        item for item in datasets
        if isinstance(item, dict) and item.get("id") in {
            "SPELEOTHEM-DELTA18O", "SPELEOTHEM-DELTA13C"
        }
    ]
    tree = [
        item for item in datasets
        if isinstance(item, dict) and item.get("id") in {
            "TREE-RING-KYRG", "TREE-RING-RAW-RWL-KYRG012-KYRG015",
            "TREE-RING-PAGES2K-V2-KYRG"
        }
    ]
    bayesian = assess_bayesian_hierarchical_readiness({}).as_dict()

    return {
        "analysis_kind": "PHASE3_PHASE4_CALIBRATION_VALIDATION_AUDIT",
        "audit_date": registry.get("audit_date"),
        "scientific_status": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        "scientifically_calibrated_models": policy.get("scientifically_calibrated_models", 0),
        "source_data_modified": policy.get("source_data_modified"),
        "result_data_modified": policy.get("result_data_modified"),
        "no_coefficients_replaced": policy.get("no_coefficients_replaced"),
        "no_synthetic_observations_created": policy.get("no_synthetic_observations_created"),
        "instrumental_provenance": {
            "era5_is_reanalysis_not_station_observation": True,
            "legacy_era5_records": summarize([
                item for item in datasets
                if isinstance(item, dict)
                and str(item.get("id", "")).startswith("ERA5-")
                and item.get("id") != "ERA5-DAILY-SITES-1950-2025"
            ]),
            "new_site_daily_era5": summarize([
                item for item in datasets
                if isinstance(item, dict) and item.get("id") == "ERA5-DAILY-SITES-1950-2025"
            ]),
            "station_observation_status": "INVENTORY_ONLY_NO_VERIFIED_STATION_SERIES",
        },
        "archive_specific_calibration": {
            "tree_ring": {
                "status": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
                "datasets": summarize(tree),
                "calibration_period_ce": [1959, 1980],
                "chronological_holdout_ce": [1981, 2005],
                "raw_rwl_and_pages2k_are_separate_sources": True,
            },
            "speleothem_delta18o_delta13c": {
                "status": "PROXY_USE_ALLOWED_TRANSFER_CALIBRATION_PENDING",
                "proxy_based_paleo_interpretation_allowed": True,
                "instrumental_transfer_calibration": "PENDING_TARGET_SITE_MODERN_MONITORING_AND_INDEPENDENT_VALIDATION",
                "datasets": summarize(speleo),
                "archive_specific_response_functions_approved": False,
                "interpretation_note": (
                    "Published δ18O and δ13C archives may be used as separate proxy evidence "
                    "streams with explicit proxy-specific interpretation and chronology limits. "
                    "They are not direct temperature or precipitation measurements."
                ),
            },
            "archaeobotanical_evidence": {
                "status": "CONTEXTUAL_INVENTORY_ONLY",
                "direct_annual_instrumental_target": False,
            },
        },
        "proxy_based_paleo_interpretation": {
            "status": "ALLOWED_WITH_EXPLICIT_PROXY_INTERPRETATION_AND_CHRONOLOGY_LIMITS",
            "source_observation_count": 12978,
            "core_isotope_series_count": 10,
            "source_cores": ["TON-1", "TON-2", "KS06A-H", "KS08-2-H", "KS08-6"],
            "output_product": "results/speleothem_proxy_evidence_indices.csv",
            "runtime_api": "/api/speleothem_proxy_evidence.csv?start=...&end=...",
            "within_core_standardization": True,
            "climate_variable_conversion": False,
            "cross_core_averaging": False,
            "interpolation_or_extrapolation": False,
        },
        "independent_validation": {
            "status": "EXPERIMENTAL_BACKTEST_PIPELINE_AVAILABLE",
            "methods": [
                "leave_one_site_out_raw_tree_ring_transfer",
                "leave_one_proxy_out_pages2k_transfer",
                "expanding_window_rolling_origin_blocked_validation",
                "5_and_10_year_contiguous_test_blocks",
                "Ebisuzaki_phase_randomized_autocorrelation_aware_significance",
                "Benjamini_Hochberg_false_discovery_rate_control",
                "RE_CE_RMSE_MAE_bias_and_skill_scores",
            ],
            "calibration_and_holdout_are_chronologically_separated": True,
            "execution_artifacts": "Generated by CI workflows; not represented as a permanent repository dataset.",
        },
        "uncertainty": {
            "bayesian_hierarchical_readiness": bayesian,
            "monte_carlo_residual_bootstrap": {
                "implementation": "uzpac.science.monte_carlo_uncertainty",
                "status": "EXPLORATORY_METHOD_AVAILABLE",
                "age_depth_uncertainty_propagation": "BLOCKED_CROSS_DEPTH_COVARIANCE_NOT_PROVIDED",
                "interpretation": "Residual-block ensembles do not substitute for chronology ensembles or full proxy-system uncertainty.",
            },
            "reported_speleothem_age_links": {
                "delta18o": {
                    "linked_observations": 85,
                    "previously_audited_observations": 6443,
                    "total_observations": 6489,
                    "new_ks08_6_observations_without_rowwise_age_uncertainty": 46,
                },
                "delta13c": {
                    "linked_observations": 84,
                    "previously_audited_observations": 6443,
                    "total_observations": 6489,
                    "new_ks08_6_observations_without_rowwise_age_uncertainty": 46,
                },
                "basis": "Unique exact-depth links to source-reported marginal uncertainty for the previously audited 6,443-row subset only; KS08-6 has four published 230Th dates but no per-row age uncertainty attached in the NOAA isotope table.",
            },
        },
        "pseudoproxy": {
            "status": "SYNTHETIC_METHOD_DEMONSTRATION_ONLY",
            "scenario_count": 54,
            "real_proxy_validation": False,
            "known_limitation": "Site-bootstrap interval coverage was 5.8%–57.2%, below nominal 90%; these intervals are not calibrated total uncertainty.",
        },
        "release_gate": {
            "scientific_approval": False,
            "production_reconstruction_allowed": False,
            "proxy_evidence_use_allowed": True,
            "quantitative_climate_reconstruction_allowed": False,
            "reason": (
                "Published speleothem records are eligible for proxy-based paleo interpretation "
                "with explicit limits. Quantitative production climate reconstruction remains "
                "disallowed until site-specific transfer functions, chronology uncertainty "
                "propagation, full proxy-system uncertainty and independent scientific review are complete."
            ),
        },
    }
