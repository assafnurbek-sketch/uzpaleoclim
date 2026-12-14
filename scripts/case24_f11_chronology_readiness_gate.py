#!/usr/bin/env python3
"""Validate F11 dated-horizon structure and report age-model readiness blockers."""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from scripts.reconcile_talisman_f11_chronology_versions import (
    ChronologyReconciliationError,
    parse_chronology,
)


class ReadinessError(ValueError):
    """Raised when the source chronology cannot be safely evaluated."""


def finite_decimal(value: str, field: str, sample_id: str) -> Decimal:
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ReadinessError(
            f"{sample_id}: non-numeric {field} value {value!r}"
        ) from exc
    if not number.is_finite():
        raise ReadinessError(f"{sample_id}: non-finite {field} value")
    return number


def inspect_chronology(source_file: Path) -> dict[str, Any]:
    try:
        text = source_file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ReadinessError(f"Cannot read original NOAA isotope file: {exc}") from exc

    try:
        header, rows = parse_chronology(text)
    except ChronologyReconciliationError as exc:
        raise ReadinessError(str(exc)) from exc

    indexed: dict[str, dict[str, str]] = {}
    numeric_rows = []
    for row in rows:
        sample_id = row["samp_id"]
        if sample_id in indexed:
            raise ReadinessError(f"Duplicate dated-horizon sample ID: {sample_id}")
        indexed[sample_id] = row
        depth = finite_decimal(row["depth_top_mm"], "depth_top_mm", sample_id)
        age = finite_decimal(row["age_corr_BP1950"], "age_corr_BP1950", sample_id)
        uncertainty = finite_decimal(row["age_corr_2s_yr"], "age_corr_2s_yr", sample_id)
        if uncertainty <= 0:
            raise ReadinessError(f"{sample_id}: age_corr_2s_yr must be positive")
        numeric_rows.append((depth, age, uncertainty, sample_id))

    by_depth = sorted(numeric_rows, key=lambda item: item[0])
    depths = [item[0] for item in by_depth]
    ages = [item[1] for item in by_depth]
    if len(set(depths)) != len(depths):
        raise ReadinessError("Duplicate dated-horizon depths prevent unique depth ordering")

    age_diffs = [right - left for left, right in zip(ages, ages[1:])]
    monotonic_increasing = all(delta > 0 for delta in age_diffs)
    monotonic_decreasing = all(delta < 0 for delta in age_diffs)
    monotonic = monotonic_increasing or monotonic_decreasing
    if not monotonic:
        raise ReadinessError(
            "Corrected ages are not strictly monotonic when ordered by depth; "
            "review possible reversals, hiatuses, or source issues before modelling"
        )

    return {
        "source_file": source_file.name,
        "chronology_header": header,
        "dated_horizon_count": len(rows),
        "sample_ids_unique": True,
        "depths_unique": True,
        "depth_order": "ascending",
        "age_monotonic_with_depth": True,
        "age_direction_with_ascending_depth": (
            "increasing" if monotonic_increasing else "decreasing"
        ),
        "age_uncertainty_field": "age_corr_2s_yr",
        "age_uncertainty_interpretation": "source-reported marginal 2σ at dated horizons only",
        "age_uncertainty_conversion": "NONE",
        "dated_horizons": [
            {
                "samp_id": item[3],
                "depth_top_mm": str(item[0]),
                "age_corr_BP1950": str(item[1]),
                "age_corr_2s_yr": str(item[2]),
            }
            for item in by_depth
        ],
    }


def build_report(source_file: Path) -> dict[str, Any]:
    chronology = inspect_chronology(source_file)
    return {
        "readiness_id": "UZPAC-TALISMAN-F11-CHRONOLOGY-READINESS-001",
        "status": "NOT_APPROVED_FOR_OBSERVATION_AGE_ASSIGNMENT",
        "structural_checks": chronology,
        "model_decision": {
            "age_depth_model_run": False,
            "copra_posterior_reproduced": False,
            "proxy_observation_ages_assigned": False,
            "reasons_blocked": [
                "Case 23 must first be run against the actual preserved NOAA observation files; their variable definitions and depth column have not yet been reviewed.",
                "The source table supplies marginal 2σ values at dated horizons, not a complete age-model posterior or cross-depth covariance.",
                "A distribution and dependence assumption for age uncertainty must be explicitly reviewed before any conversion or Monte Carlo sampling.",
                "Interpolation method, hiatus/reversal treatment, extrapolation policy, and model validation must be documented before assigning ages to proxy observations.",
            ],
        },
        "scientific_policy": [
            "The original NOAA age strings and reported 2σ values are retained without conversion.",
            "A monotonic dated-horizon table is a structural prerequisite, not proof that an age-depth model is scientifically accepted.",
            "No age interpolation, age-depth model, chronology posterior, resampling, or proxy-to-climate conversion is performed.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-file",
        type=Path,
        default=Path("data/raw/talisman_f11/tan2024-f11_iso.txt"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/case24/f11_chronology_readiness.json"),
    )
    args = parser.parse_args()
    try:
        report = build_report(args.source_file)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except (OSError, ReadinessError) as exc:
        print(f"F11 chronology readiness check stopped safely: {exc}", file=sys.stderr)
        return 2
    print(
        f"Checked {report['structural_checks']['dated_horizon_count']} dated horizons; "
        "observation age assignment remains blocked pending scientific review."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
