"""Independent time-series back-test primitives for paleoclimate proxy validation.

All splits are chronological. Significance uses Ebisuzaki-style Fourier phase
randomization, preserving each series' periodogram while breaking cross-series
phase alignment. These statistics are diagnostics, not scientific approval.
"""
from __future__ import annotations

import cmath
import math
import random
import statistics
from typing import Any, Iterable

MIN_TRAIN_YEARS = 15
MIN_TEST_YEARS = 5


def _paired(
    proxy: dict[int, float], target: dict[int, float]
) -> tuple[list[int], list[float], list[float]]:
    years = sorted(set(proxy) & set(target))
    clean = [
        year for year in years
        if math.isfinite(proxy[year]) and math.isfinite(target[year])
    ]
    return clean, [float(proxy[y]) for y in clean], [float(target[y]) for y in clean]


def pearson(x: list[float], y: list[float]) -> float | None:
    if len(x) != len(y) or len(x) < 3:
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    sx = math.sqrt(sum(v * v for v in dx))
    sy = math.sqrt(sum(v * v for v in dy))
    if sx == 0 or sy == 0:
        return None
    return sum(a * b for a, b in zip(dx, dy)) / (sx * sy)


def _ols(x: list[float], y: list[float]) -> tuple[float, float] | None:
    if len(x) != len(y) or len(x) < 3:
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    denominator = sum((value - mx) ** 2 for value in x)
    if denominator <= 0:
        return None
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / denominator
    return my - slope * mx, slope


def _metrics(
    observed: list[float], predicted: list[float], baseline: float | list[float]
) -> dict[str, float | int | None]:
    if not observed:
        return {"n": 0, "rmse": None, "mae": None, "bias": None, "r": None, "ce": None}
    errors = [p - o for p, o in zip(predicted, observed)]
    rmse = math.sqrt(statistics.mean(error * error for error in errors))
    mae = statistics.mean(abs(error) for error in errors)
    baselines = [baseline] * len(observed) if isinstance(baseline, (int, float)) else baseline
    baseline_sse = sum((value - reference) ** 2 for value, reference in zip(observed, baselines))
    validation_mean = statistics.mean(observed)
    validation_sse = sum((value - validation_mean) ** 2 for value in observed)
    residual_sse = sum(error * error for error in errors)
    re = 1 - residual_sse / baseline_sse if baseline_sse > 0 else None
    ce = 1 - residual_sse / validation_sse if validation_sse > 0 else None
    baseline_rmse = math.sqrt(baseline_sse / len(observed))
    skill_score = 1 - (rmse * rmse) / (baseline_rmse * baseline_rmse) if baseline_rmse > 0 else None
    return {
        "n": len(observed),
        "rmse": rmse,
        "mae": mae,
        "bias": statistics.mean(errors),
        "r": pearson(observed, predicted),
        "re": re,
        "ce": ce,
        "baseline_rmse": baseline_rmse,
        "skill_score_vs_training_climatology": skill_score,
    }


def probabilistic_metrics(
    observed: list[float],
    ensemble_predictions: list[list[float]],
    *,
    interval_lower: list[float] | None = None,
    interval_upper: list[float] | None = None,
) -> dict[str, Any]:
    """Score predictive ensembles with empirical CRPS and optional interval diagnostics.

    Each inner ensemble is the predictive sample for the matching observation.
    Coverage and width are reported only when explicit lower/upper bounds are supplied.
    """
    if len(observed) != len(ensemble_predictions) or not observed:
        raise ValueError("observed and ensemble_predictions must have equal non-zero lengths")
    clean_observed = [float(value) for value in observed]
    ensembles = [[float(value) for value in row] for row in ensemble_predictions]
    if any(not math.isfinite(value) for value in clean_observed):
        raise ValueError("observed values must be finite")
    if any(len(row) < 2 for row in ensembles):
        raise ValueError("each predictive ensemble must contain at least two members")
    if any(not math.isfinite(value) for row in ensembles for value in row):
        raise ValueError("ensemble predictions must be finite")
    crps_values = []
    for actual, members in zip(clean_observed, ensembles):
        first_term = statistics.mean(abs(member - actual) for member in members)
        pairwise = statistics.mean(
            abs(left - right) for left in members for right in members
        )
        crps_values.append(first_term - 0.5 * pairwise)
    result: dict[str, Any] = {
        "status": "ASSESSED",
        "n": len(clean_observed),
        "crps": statistics.mean(crps_values),
        "crps_definition": "Mean empirical ensemble CRPS; lower is better.",
        "coverage": None,
        "mean_interval_width": None,
    }
    if (interval_lower is None) != (interval_upper is None):
        raise ValueError("interval_lower and interval_upper must be supplied together")
    if interval_lower is not None and interval_upper is not None:
        lower = [float(value) for value in interval_lower]
        upper = [float(value) for value in interval_upper]
        if len(lower) != len(clean_observed) or len(upper) != len(clean_observed):
            raise ValueError("interval bounds must match observed length")
        if any(not math.isfinite(value) for value in lower + upper):
            raise ValueError("interval bounds must be finite")
        if any(lo > hi for lo, hi in zip(lower, upper)):
            raise ValueError("each lower interval bound must be <= its upper bound")
        result["coverage"] = statistics.mean(
            lo <= actual <= hi
            for actual, lo, hi in zip(clean_observed, lower, upper)
        )
        result["mean_interval_width"] = statistics.mean(
            hi - lo for lo, hi in zip(lower, upper)
        )
        result["interval_n"] = len(clean_observed)
    else:
        result["interval_unavailable_reason"] = (
            "Explicit predictive interval bounds were not supplied; coverage and width are not estimable."
        )
    return result


def chronological_folds(
    years: list[int],
    block_years: int = 5,
    step_years: int = 5,
    min_train_years: int = MIN_TRAIN_YEARS,
    embargo_years: int = 1,
) -> list[dict[str, int]]:
    """Expanding-window folds; every test block is later than its training data."""
    if block_years < 1 or step_years < 1 or embargo_years < 0:
        raise ValueError("fold widths and step must be positive; embargo cannot be negative")
    ordered = sorted(set(years))
    if len(ordered) < min_train_years + embargo_years + MIN_TEST_YEARS:
        return []
    first_test_index = min_train_years + embargo_years
    folds: list[dict[str, int]] = []
    for index in range(first_test_index, len(ordered) - MIN_TEST_YEARS + 1, step_years):
        test = ordered[index:index + block_years]
        if len(test) < MIN_TEST_YEARS:
            continue
        train = ordered[: index - embargo_years]
        if len(train) < min_train_years:
            continue
        folds.append({
            "train_start": train[0],
            "train_end": train[-1],
            "test_start": test[0],
            "test_end": test[-1],
            "n_train": len(train),
            "n_test": len(test),
            "embargo_years": embargo_years,
        })
    return folds


def _dft(values: list[float]) -> list[complex]:
    n = len(values)
    return [
        sum(value * cmath.exp(-2j * math.pi * k * t / n) for t, value in enumerate(values))
        for k in range(n)
    ]


def _idft(values: list[complex]) -> list[float]:
    n = len(values)
    return [
        (sum(value * cmath.exp(2j * math.pi * k * t / n) for k, value in enumerate(values)) / n).real
        for t in range(n)
    ]


def phase_randomized_surrogate(values: list[float], rng: random.Random) -> list[float]:
    """Ebisuzaki Fourier surrogate: retain the spectrum, randomize phases."""
    n = len(values)
    if n < 4:
        raise ValueError("at least four observations are required for phase randomization")
    spectrum = _dft(values)
    randomized = spectrum[:]
    upper = (n - 1) // 2
    for frequency in range(1, upper + 1):
        phase = rng.uniform(-math.pi, math.pi)
        randomized[frequency] = abs(spectrum[frequency]) * cmath.exp(1j * phase)
        randomized[n - frequency] = randomized[frequency].conjugate()
    if n % 2 == 0:
        randomized[n // 2] = complex(spectrum[n // 2].real, 0.0)
    return _idft(randomized)


def lag1_autocorrelation(values: list[float]) -> float | None:
    if len(values) < 4:
        return None
    return pearson(values[:-1], values[1:])


def effective_sample_size(x: list[float], y: list[float]) -> float | None:
    """AR(1)-style diagnostic effective n; not used as the sole p-value test."""
    if len(x) != len(y) or len(x) < 4:
        return None
    rx, ry = lag1_autocorrelation(x), lag1_autocorrelation(y)
    if rx is None or ry is None:
        return None
    denominator = 1 + rx * ry
    if denominator <= 0:
        return float(len(x))
    value = len(x) * (1 - rx * ry) / denominator
    return max(3.0, min(float(len(x)), value))


def autocorrelation_aware_significance(
    x: list[float],
    y: list[float],
    *,
    iterations: int = 999,
    seed: int = 20261212,
) -> dict[str, Any]:
    """Two-sided surrogate p-value with each series' autocorrelation spectrum retained."""
    if len(x) != len(y) or len(x) < 12:
        return {
            "status": "INSUFFICIENT_DATA",
            "method": "Ebisuzaki Fourier phase-randomized surrogates",
            "n": min(len(x), len(y)),
            "p_value": None,
            "iterations": 0,
        }
    if iterations < 99:
        raise ValueError("at least 99 surrogate iterations are required")
    observed = pearson(x, y)
    if observed is None:
        return {
            "status": "UNDEFINED_CORRELATION",
            "method": "Ebisuzaki Fourier phase-randomized surrogates",
            "n": len(x),
            "p_value": None,
            "iterations": 0,
        }
    rng = random.Random(seed)
    exceedances = 0
    for _ in range(iterations):
        surrogate_x = phase_randomized_surrogate(x, rng)
        surrogate_y = phase_randomized_surrogate(y, rng)
        surrogate_r = pearson(surrogate_x, surrogate_y)
        if surrogate_r is not None and abs(surrogate_r) >= abs(observed):
            exceedances += 1
    return {
        "status": "ASSESSED",
        "method": "Ebisuzaki Fourier phase-randomized surrogates",
        "null_hypothesis": "No cross-series phase relationship; each series' periodogram is retained.",
        "n": len(x),
        "observed_r": observed,
        "p_value": (exceedances + 1) / (iterations + 1),
        "iterations": iterations,
        "exceedances": exceedances,
        "proxy_lag1": lag1_autocorrelation(x),
        "target_lag1": lag1_autocorrelation(y),
        "effective_sample_size_ar1_diagnostic": effective_sample_size(x, y),
        "seed": seed,
    }


def chronological_backtest(
    proxy: dict[int, float],
    target: dict[int, float],
    *,
    block_years: int = 5,
    step_years: int = 5,
    min_train_years: int = MIN_TRAIN_YEARS,
    embargo_years: int = 1,
) -> dict[str, Any]:
    """Run expanding chronological multi-fold OLS validation without random splits."""
    years, x, y = _paired(proxy, target)
    folds = chronological_folds(
        years, block_years, step_years, min_train_years, embargo_years
    )
    fold_results: list[dict[str, Any]] = []
    pooled_observed: list[float] = []
    pooled_predicted: list[float] = []
    pooled_baselines: list[float] = []
    for fold in folds:
        train_indices = [i for i, year in enumerate(years) if year <= fold["train_end"]]
        test_indices = [
            i for i, year in enumerate(years)
            if fold["test_start"] <= year <= fold["test_end"]
        ]
        fit = _ols([x[i] for i in train_indices], [y[i] for i in train_indices])
        if fit is None:
            continue
        intercept, slope = fit
        observed = [y[i] for i in test_indices]
        predicted = [intercept + slope * x[i] for i in test_indices]
        baseline = statistics.mean(y[i] for i in train_indices)
        metrics = _metrics(observed, predicted, baseline)
        pooled_observed.extend(observed)
        pooled_predicted.extend(predicted)
        pooled_baselines.extend([baseline] * len(observed))
        fold_results.append({**fold, "metrics": metrics})
    if not fold_results:
        return {
            "status": "INSUFFICIENT_OVERLAP",
            "method": "expanding chronological blocked validation",
            "n_paired": len(years),
            "fold_count": 0,
            "folds": [],
            "pooled_metrics": None,
            "cvre": None,
        }
    return {
        "status": "ASSESSED",
        "method": "expanding chronological blocked validation",
        "n_paired": len(years),
        "fold_count": len(fold_results),
        "folds": fold_results,
        "pooled_metrics": _metrics(
            pooled_observed, pooled_predicted, pooled_baselines
        ),
        "cvre": statistics.mean(
            fold["metrics"]["re"] for fold in fold_results
            if fold["metrics"]["re"] is not None
        ) if any(fold["metrics"]["re"] is not None for fold in fold_results) else None,
        "cvre_definition": "Arithmetic mean of estimable fold-wise reduction-of-error scores; folds with undefined RE are excluded.",
    }


def multi_cross_validation(
    proxy: dict[int, float], target: dict[int, float]
) -> dict[str, Any]:
    """Repeat blocked validation across 5- and 10-year contiguous test windows."""
    runs = [
        chronological_backtest(proxy, target, block_years=width, step_years=width)
        for width in (5, 10)
    ]
    assessed = [run for run in runs if run["status"] == "ASSESSED"]
    return {
        "status": "ASSESSED" if assessed else "INSUFFICIENT_OVERLAP",
        "method": "repeated expanding-window contiguous blocked validation",
        "window_scenarios": runs,
    }


def backtest_model(
    proxy: dict[int, float],
    target: dict[int, float],
    *,
    significance_iterations: int = 999,
    seed: int = 20261212,
) -> dict[str, Any]:
    years, x, y = _paired(proxy, target)
    return {
        "chronological_blocked": chronological_backtest(proxy, target),
        "multi_cross_validation": multi_cross_validation(proxy, target),
        "autocorrelation_aware_significance": autocorrelation_aware_significance(
            x, y, iterations=significance_iterations, seed=seed
        ),
        "paired_years": years,
        "interpretation": (
            "Independent statistical back-test diagnostics only; not scientific approval "
            "of a proxy transfer function or production reconstruction."
        ),
    }


def records_to_series(records: Iterable[dict[str, Any]], year_key: str, value_key: str) -> dict[int, float]:
    """Strict helper for CSV/JSON adapters; duplicate years are rejected."""
    result: dict[int, float] = {}
    for record in records:
        year = int(record[year_key])
        value = float(record[value_key])
        if not math.isfinite(value):
            continue
        if year in result:
            raise ValueError(f"duplicate year in annual series: {year}")
        result[year] = value
    return result
