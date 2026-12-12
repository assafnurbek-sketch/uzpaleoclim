"""Leakage-aware simple baselines for chronological climate-model validation."""

from __future__ import annotations

import math
from collections.abc import Sequence


def _finite_series(values: Sequence[float], name: str) -> list[float]:
    if not values:
        raise ValueError(f"{name} must not be empty.")
    result = [float(value) for value in values]
    if any(not math.isfinite(value) for value in result):
        raise ValueError(f"{name} must contain only finite numeric values.")
    return result


def regression_metrics(actual: Sequence[float], predicted: Sequence[float]) -> dict:
    """Return standard regression metrics for one identical validation window."""
    observed = _finite_series(actual, "actual")
    estimates = _finite_series(predicted, "predicted")
    if len(observed) != len(estimates):
        raise ValueError("actual and predicted must have equal lengths.")

    errors = [estimate - value for value, estimate in zip(observed, estimates)]
    mae = sum(abs(error) for error in errors) / len(errors)
    rmse = math.sqrt(sum(error * error for error in errors) / len(errors))
    bias = sum(errors) / len(errors)
    mean_actual = sum(observed) / len(observed)
    total_sum_squares = sum((value - mean_actual) ** 2 for value in observed)
    residual_sum_squares = sum(error * error for error in errors)
    r_squared = (
        1.0 - residual_sum_squares / total_sum_squares
        if total_sum_squares > 0
        else None
    )
    return {
        "mae": mae,
        "rmse": rmse,
        "bias": bias,
        "r2": r_squared,
        "n": len(observed),
    }


def evaluate_chronological_baselines(
    train_values: Sequence[float],
    validation_values: Sequence[float],
    train_years: Sequence[int],
    validation_years: Sequence[int],
) -> dict:
    """Evaluate training-climatology and rolling one-step persistence baselines.

    Persistence uses the previous year's observed value for each validation
    year. It is therefore a rolling one-step hindcast, not a multi-year
    forecast with unavailable future observations.
    """
    training = _finite_series(train_values, "train_values")
    validation = _finite_series(validation_values, "validation_values")
    years_train = [int(year) for year in train_years]
    years_valid = [int(year) for year in validation_years]

    if len(training) != len(years_train) or len(validation) != len(years_valid):
        raise ValueError("Year arrays must match their corresponding value arrays.")
    if not years_train or not years_valid:
        raise ValueError("Training and validation year arrays must not be empty.")

    climatology_value = sum(training) / len(training)
    climatology_predictions = [climatology_value] * len(validation)
    result = {
        "validation_n": len(validation),
        "climatology": {
            "prediction": climatology_value,
            "metrics": regression_metrics(validation, climatology_predictions),
        },
        "persistence_1step": None,
    }

    all_years = years_train + years_valid
    is_contiguous = all(
        right == left + 1 for left, right in zip(all_years, all_years[1:])
    )
    if is_contiguous:
        previous_values = [training[-1], *validation[:-1]]
        result["persistence_1step"] = {
            "protocol": "rolling_one_step_previous_observation",
            "metrics": regression_metrics(validation, previous_values),
        }
    else:
        result["persistence_unavailable_reason"] = (
            "Persistence requires consecutive annual observations across "
            "the training/validation boundary; no values were imputed."
        )

    return result


def trailing_proxy_mean(
    values: dict[int, float],
    target_year: int,
    radius: int = 1,
) -> float:
    """Average proxy observations at or before target_year; never look ahead."""
    if radius < 0:
        raise ValueError("radius must be zero or greater.")
    selected = [
        float(values[year])
        for year in range(target_year - radius, target_year + 1)
        if year in values
    ]
    if not selected:
        raise ValueError(
            f"No tree-ring observations at or before target year {target_year} "
            f"within trailing radius {radius}."
        )
    if any(not math.isfinite(value) for value in selected):
        raise ValueError("Proxy window must contain only finite numeric values.")
    return sum(selected) / len(selected)
