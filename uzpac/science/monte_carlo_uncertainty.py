"""Deterministic moving-block Monte Carlo ensembles for exploratory residual uncertainty.

Residuals must be calculated from calibration/training years only. The method
preserves short-range residual dependence within sampled contiguous blocks but
does not propagate chronology, proxy-process, spatial or model-structure error.
"""
from __future__ import annotations

import math
import random
from typing import Any, Sequence


def moving_block_residual_ensemble(
    point_predictions: Sequence[float],
    calibration_residuals: Sequence[float],
    *,
    residual_role: str,
    draws: int = 1000,
    block_length: int = 3,
    seed: int = 20261213,
) -> dict[str, Any]:
    """Add seeded contiguous-block-resampled calibration residuals to predictions."""
    predictions = [float(value) for value in point_predictions]
    residuals = [float(value) for value in calibration_residuals]
    if residual_role != "calibration_training":
        raise ValueError("residual_role must explicitly be calibration_training; holdout residuals are forbidden")
    if not predictions:
        raise ValueError("point_predictions must contain at least one value")
    if len(residuals) < 10:
        raise ValueError("at least 10 calibration residuals are required")
    if any(not math.isfinite(value) for value in predictions + residuals):
        raise ValueError("predictions and residuals must be finite")
    if type(draws) is not int or draws < 100:
        raise ValueError("draws must be an integer of at least 100")
    if type(block_length) is not int or block_length < 2 or block_length > len(residuals):
        raise ValueError("block_length must be between 2 and the residual count")
    if type(seed) is not int:
        raise ValueError("seed must be an integer")

    rng = random.Random(seed)
    ensemble: list[list[float]] = []
    for _ in range(draws):
        sampled: list[float] = []
        while len(sampled) < len(predictions):
            start = rng.randrange(0, len(residuals) - block_length + 1)
            sampled.extend(residuals[start:start + block_length])
        ensemble.append([
            prediction + residual
            for prediction, residual in zip(predictions, sampled)
        ])

    return {
        "status": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        "method": "moving-block residual Monte Carlo",
        "draws": draws,
        "block_length": block_length,
        "seed": seed,
        "ensemble_predictions": ensemble,
        "residual_source_requirement": "Calibration/training residuals only; never use holdout residuals.",
        "residual_role_declared": residual_role,
        "limitations": [
            "Block resampling preserves only local residual dependence represented by the chosen block length.",
            "Does not propagate age-depth chronology covariance or proxy formation/process uncertainty.",
            "Does not account for spatial representativeness, forcing, or model-structure uncertainty.",
            "Intervals require empirical coverage assessment on independent chronological holdouts.",
        ],
    }
