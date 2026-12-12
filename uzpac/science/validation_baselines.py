"""Leakage-aware simple baselines for chronological climate-model validation."""

from __future__ import annotations

import math
from collections.abc import Sequence


def _finite_series(values: Sequence[float], name: str) -> list[float]:
    if not values:
        raise ValueError(f"{name} must not be empty.")
    try:
        result = [float(value) for value in values]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must contain finite numeric values.") from exc
    if any(not math.isfinite(value) for value in result):
        raise ValueError(f"{name} must contain only finite numeric values.")
    return result


def regression_metrics(actual: Sequence[float], predicted: Sequence[float]) -> dict:
    """Return regression metrics for predictions over one identical validation window."""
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


def _validate_years(years: Sequence[int], name: str) -> list[int]:
    try:
        result = [int(year) for year in years]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must contain integer calendar years.") from exc
    if not result:
        raise ValueError(f"{name} must not be empty.")
    if any(right <= left for left, right in zip(result, result[1:])):
        raise ValueError(f"{name} must be strictly increasing and unique.")
    return result


def evaluate_chronological_baselines(
    train_values: Sequence[float],
    validation_values: Sequence[float],
    train_years: Sequence[int],
    validation_years: Sequence[int],
) -> dict:
    """Evaluate training climatology and rolling one-step persistence.

    Persistence uses the previous year's observed value for each validation
    year. It is a rolling one-step hindcast, not a multi-year forecast.
    """
    training = _finite_series(train_values, "train_values")
    validation = _finite_series(validation_values, "validation_values")
    years_train = _validate_years(train_years, "train_years")
    years_valid = _validate_years(validation_years, "validation_years")

    if len(training) != len(years_train) or len(validation) != len(years_valid):
        raise ValueError("Year arrays must match their corresponding value arrays.")
    if years_train[-1] >= years_valid[0]:
        raise ValueError("Training years must end before validation years begin.")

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
