"""Constrained Monte Carlo age-depth ensembles for speleothem U-Th chronologies.

The ensemble samples source-reported marginal U-Th 2-sigma errors as independent
Gaussian date likelihoods, conditions on stratigraphic age ordering, and uses
piecewise-linear interpolation only between dated horizons in the same growth
segment. It is an explicit approximation, not a recovered full covariance
posterior or a replacement for the authors' original age-model code.
"""
from __future__ import annotations

import math
import random
from typing import Any, Iterable, Mapping


METHOD = "MONTE_CARLO_MONOTONIC_AGE_DEPTH_ENSEMBLE"
DEFAULT_DRAWS = 4000
BP_REFERENCE_YEAR = 1950


def _get(item: Any, key: str) -> Any:
    if isinstance(item, Mapping):
        return item.get(key)
    return getattr(item, key, None)


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _quantile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("Cannot calculate a quantile from an empty sample.")
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _sample_age_at_depth(
    depth: float,
    sampled_horizons: list[tuple[float, float]],
    hiatuses: tuple[float, ...],
    tolerance: float,
) -> float | None:
    exact = [age for horizon_depth, age in sampled_horizons
             if abs(horizon_depth - depth) <= tolerance]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        return None

    lower = [(d, age) for d, age in sampled_horizons if d < depth]
    upper = [(d, age) for d, age in sampled_horizons if d > depth]
    if not lower or not upper:
        return None
    d0, a0 = lower[-1]
    d1, a1 = upper[0]
    if any(d0 < hiatus < d1 for hiatus in hiatuses):
        return None
    if d1 <= d0 or a1 <= a0:
        return None
    fraction = (depth - d0) / (d1 - d0)
    return a0 + fraction * (a1 - a0)


def build_age_depth_ensemble(
    horizons: Iterable[Any],
    sample_depths: Iterable[float],
    hiatus_boundaries_mm: Iterable[float] = (),
    *,
    draws: int = DEFAULT_DRAWS,
    seed: int = 20261216,
    tolerance_mm: float = 1e-8,
) -> dict[float, dict[str, Any]]:
    """Estimate per-depth age distributions without crossing hiatuses/extrapolating.

    Reported 2-sigma widths are converted to Gaussian sigma by dividing by two.
    Independent horizon errors and a flat prior over monotonic age sequences are
    assumed. Rejection sampling enforces increasing age with increasing depth.
    """
    if draws < 100:
        raise ValueError("At least 100 Monte Carlo draws are required.")
    if tolerance_mm < 0:
        raise ValueError("tolerance_mm cannot be negative.")

    dated: list[tuple[float, float, float]] = []
    for item in horizons:
        depth = _finite(_get(item, "depth_mm"))
        age = _finite(_get(item, "age_years_bp"))
        uncertainty = _finite(_get(item, "uncertainty_2sigma_years"))
        if depth is None or age is None or uncertainty is None or uncertainty < 0:
            continue
        dated.append((depth, age, uncertainty / 2.0))
    dated.sort(key=lambda row: row[0])
    if len(dated) < 2:
        raise ValueError("At least two U-Th horizons with reported 2-sigma errors are required.")
    if len({row[0] for row in dated}) != len(dated):
        raise ValueError("Duplicate dated-horizon depths must be resolved before modelling.")
    if any(dated[index + 1][1] <= dated[index][1] for index in range(len(dated) - 1)):
        raise ValueError("Median U-Th ages are not strictly increasing with depth.")

    depths = []
    for value in sample_depths:
        depth = _finite(value)
        if depth is None:
            raise ValueError("All sample depths must be finite numbers.")
        depths.append(depth)
    hiatuses = tuple(sorted(set(float(value) for value in hiatus_boundaries_mm)))

    # Resolve each sample's interpolation bracket once; only sampled ages vary
    # across Monte Carlo iterations.
    plans: dict[float, tuple[str, int, int, float] | None] = {}
    for depth in depths:
        exact = [i for i, row in enumerate(dated)
                 if abs(row[0] - depth) <= tolerance_mm]
        if len(exact) == 1:
            plans[depth] = ("exact", exact[0], exact[0], 0.0)
            continue
        if len(exact) > 1:
            plans[depth] = None
            continue
        lower = [i for i, row in enumerate(dated) if row[0] < depth]
        upper = [i for i, row in enumerate(dated) if row[0] > depth]
        if not lower or not upper:
            plans[depth] = None
            continue
        lo, hi = lower[-1], upper[0]
        d0, d1 = dated[lo][0], dated[hi][0]
        if any(d0 < hiatus < d1 for hiatus in hiatuses) or d1 <= d0:
            plans[depth] = None
            continue
        plans[depth] = ("linear", lo, hi, (depth - d0) / (d1 - d0))

    rng = random.Random(seed)
    draws_by_depth: dict[float, list[float]] = {depth: [] for depth in depths}
    accepted = 0
    attempts = 0
    max_attempts = draws * 200

    while accepted < draws and attempts < max_attempts:
        attempts += 1
        sampled_ages = [
            rng.gauss(age, sigma) if sigma > 0 else age
            for _depth, age, sigma in dated
        ]
        if any(sampled_ages[index + 1] <= sampled_ages[index]
               for index in range(len(sampled_ages) - 1)):
            continue
        accepted += 1
        for depth, plan in plans.items():
            if plan is None:
                continue
            kind, lower_index, upper_index, fraction = plan
            if kind == "exact":
                age = sampled_ages[lower_index]
            else:
                age = (
                    sampled_ages[lower_index] * (1.0 - fraction)
                    + sampled_ages[upper_index] * fraction
                )
            draws_by_depth[depth].append(age)

    if accepted < draws:
        raise RuntimeError(
            f"Only {accepted} monotonic chronology draws accepted after {attempts} attempts."
        )

    result: dict[float, dict[str, Any]] = {}
    for depth, values in draws_by_depth.items():
        if not values:
            if any(abs(depth - hiatus) <= tolerance_mm for hiatus in hiatuses):
                status = "AT_HIATUS_BOUNDARY"
            else:
                status = "OUTSIDE_DATED_RANGE_OR_HIATUS_GAP"
            result[depth] = {
                "status": status,
                "method": METHOD,
                "posterior_draw_count": 0,
                "age_median_calBP": None,
                "age_95ci_lower_calBP": None,
                "age_95ci_upper_calBP": None,
            }
            continue
        result[depth] = {
            "status": "ENSEMBLE_ESTIMATED",
            "method": METHOD,
            "posterior_draw_count": len(values),
            "age_median_calBP": _quantile(values, 0.5),
            "age_95ci_lower_calBP": _quantile(values, 0.025),
            "age_95ci_upper_calBP": _quantile(values, 0.975),
        }
    return result
