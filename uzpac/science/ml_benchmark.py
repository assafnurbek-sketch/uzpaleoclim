"""Leakage-aware exploratory RF/GBR/GPR benchmarks for proxy calibration."""
from __future__ import annotations

import math
import warnings
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import sklearn
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import ConstantKernel, RBF, WhiteKernel
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from uzpac.science.ml_readiness import assess_ml_training_readiness


def _metrics(observed: np.ndarray, predicted: np.ndarray) -> dict[str, float | int | None]:
    errors = predicted - observed
    return {
        "n": int(observed.size),
        "mae": float(mean_absolute_error(observed, predicted)),
        "rmse": float(math.sqrt(mean_squared_error(observed, predicted))),
        "bias": float(np.mean(errors)),
        "r2": float(r2_score(observed, predicted)) if observed.size > 1 and np.var(observed) > 0 else None,
    }


def _models(seed: int) -> dict[str, Any]:
    return {
        "random_forest": lambda: RandomForestRegressor(
            n_estimators=300, max_features=1.0, min_samples_leaf=2,
            random_state=seed, n_jobs=1,
        ),
        "gradient_boosting": lambda: GradientBoostingRegressor(
            n_estimators=150, learning_rate=0.03, max_depth=2,
            loss="huber", random_state=seed,
        ),
        "gaussian_process": lambda: make_pipeline(
            StandardScaler(),
            GaussianProcessRegressor(
                kernel=ConstantKernel(1.0, (1e-2, 1e2)) * RBF(1.0, (1e-2, 1e2))
                + WhiteKernel(1e-2, (1e-5, 1e1)),
                alpha=1e-8, normalize_y=True, n_restarts_optimizer=0,
                random_state=seed,
            ),
        ),
    }


def benchmark_exploratory_models(
    *, years: Sequence[int], target_values: Sequence[float],
    target_metadata: Mapping[str, Any], features: Sequence[Mapping[str, Any]],
    min_train_years: int = 20, block_years: int = 5, step_years: int = 5,
    embargo_years: int = 1, min_folds: int = 3, random_state: int = 42,
) -> dict[str, Any]:
    """Fit fixed candidates on identical expanding blocked folds after readiness.

    Persistence is rolling one-step (previous year's observed target), not a
    multi-year forecast. GP intervals are native, uncalibrated model intervals.
    """
    if step_years < block_years:
        raise ValueError("step_years must be >= block_years so test folds do not overlap")
    readiness = assess_ml_training_readiness(
        years=years, target_values=target_values, target_metadata=target_metadata,
        features=features, min_train_years=min_train_years, block_years=block_years,
        step_years=step_years, embargo_years=embargo_years, min_folds=min_folds,
    )
    blocked = {
        "status": "BLOCKED", "readiness": readiness, "models": {}, "ensemble": None,
        "benchmark_executed": False, "production_execution_allowed": False,
        "scientific_approval": False,
        "claim_level": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
    }
    if readiness["status"] != "READY_FOR_EXPLORATORY_VALIDATION":
        return blocked

    year = np.asarray(years, dtype=int)
    y = np.asarray(target_values, dtype=float)
    ids = [str(item["id"]) for item in features]
    x = np.column_stack([np.asarray(item["values"], dtype=float) for item in features])
    factories = _models(random_state)
    records = {name: [] for name in factories}
    ensemble_records = []
    warnings_seen = []
    importances = {"random_forest": [], "gradient_boosting": []}

    for number, fold in enumerate(readiness["folds"], 1):
        train = year <= fold["train_end"]
        test = (year >= fold["test_start"]) & (year <= fold["test_end"])
        tx, ty, vx, vy = x[train], y[train], x[test], y[test]
        vy_years = year[test]
        if len(ty) < min_train_years or len(vy) < 5:
            raise RuntimeError("Readiness and benchmark fold selection disagree.")
        climatology = np.full(vy.shape, float(np.mean(ty)))
        persistence = np.asarray([y[np.flatnonzero(year == yr - 1)[0]] for yr in vy_years])
        predictions = {}

        for name, factory in factories.items():
            model = factory()
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                model.fit(tx, ty)
                if name == "gaussian_process":
                    pred, std = model.predict(vx, return_std=True)
                else:
                    pred = model.predict(vx)
            warnings_seen.extend({
                "fold": number, "model": name,
                "category": item.category.__name__, "message": str(item.message),
            } for item in caught)
            pred = np.asarray(pred, dtype=float)
            if pred.shape != vy.shape or not np.isfinite(pred).all():
                raise RuntimeError(f"{name} returned invalid predictions in fold {number}.")
            predictions[name] = pred
            row = {
                "fold": number,
                "train_period": [fold["train_start"], fold["train_end"]],
                "test_period": [int(vy_years[0]), int(vy_years[-1])],
                "metrics": _metrics(vy, pred),
                "climatology_baseline": _metrics(vy, climatology),
                "persistence_baseline": _metrics(vy, persistence),
                "predictions": [
                    {"year": int(a), "observed": float(b), "predicted": float(c)}
                    for a, b, c in zip(vy_years, vy, pred)
                ],
            }
            if name == "gaussian_process":
                if not np.isfinite(std).all() or (std < 0).any():
                    raise RuntimeError("GPR returned invalid predictive standard deviations.")
                lo, hi = pred - 1.96 * std, pred + 1.96 * std
                row["predictive_interval"] = {
                    "kind": "uncalibrated_model_based_95pct",
                    "coverage": float(np.mean((vy >= lo) & (vy <= hi))),
                    "mean_width": float(np.mean(hi - lo)), "n": int(len(vy)),
                }
                for item, lower, upper in zip(row["predictions"], lo, hi):
                    item.update(interval_lower=float(lower), interval_upper=float(upper))
            elif hasattr(model, "feature_importances_"):
                importances[name].append(np.asarray(model.feature_importances_, dtype=float))
            records[name].append(row)

        ens = np.mean(np.column_stack(list(predictions.values())), axis=1)
        ensemble_records.append({
            "fold": number,
            "train_period": [fold["train_start"], fold["train_end"]],
            "test_period": [int(vy_years[0]), int(vy_years[-1])],
            "metrics": _metrics(vy, ens),
            "climatology_baseline": _metrics(vy, climatology),
            "persistence_baseline": _metrics(vy, persistence),
            "predictions": [
                {"year": int(a), "observed": float(b), "predicted": float(c)}
                for a, b, c in zip(vy_years, vy, ens)
            ],
        })

    results = {}
    for name, folds in records.items():
        rows = [item for fold in folds for item in fold["predictions"]]
        obs = np.asarray([item["observed"] for item in rows])
        pred = np.asarray([item["predicted"] for item in rows])
        clim = np.concatenate([
            np.full(fold["metrics"]["n"], np.mean(y[year <= fold["train_period"][1]]))
            for fold in folds
        ])
        persist = np.concatenate([
            np.asarray([y[np.flatnonzero(year == item["year"] - 1)[0]] for item in fold["predictions"]])
            for fold in folds
        ])
        results[name] = {
            "folds": folds, "pooled_out_of_fold_metrics": _metrics(obs, pred),
            "pooled_climatology_baseline": _metrics(obs, clim),
            "pooled_persistence_baseline": _metrics(obs, persist),
        }
        if name == "gaussian_process":
            lo = np.asarray([item["interval_lower"] for item in rows])
            hi = np.asarray([item["interval_upper"] for item in rows])
            results[name]["pooled_predictive_interval"] = {
                "kind": "uncalibrated_model_based_95pct",
                "coverage": float(np.mean((obs >= lo) & (obs <= hi))),
                "mean_width": float(np.mean(hi - lo)), "n": int(len(obs)),
            }
        if importances.get(name):
            mean = np.mean(np.vstack(importances[name]), axis=0)
            results[name]["mean_fold_feature_importance"] = dict(zip(ids, map(float, mean)))

    ens_rows = [item for fold in ensemble_records for item in fold["predictions"]]
    obs = np.asarray([item["observed"] for item in ens_rows])
    pred = np.asarray([item["predicted"] for item in ens_rows])
    clim = np.concatenate([
        np.full(fold["metrics"]["n"], np.mean(y[year <= fold["train_period"][1]]))
        for fold in ensemble_records
    ])
    persist = np.concatenate([
        np.asarray([y[np.flatnonzero(year == item["year"] - 1)[0]] for item in fold["predictions"]])
        for fold in ensemble_records
    ])
    readiness_report = dict(readiness)
    readiness_report["note"] = (
        "Readiness checks passed and RF/GBR/GPR exploratory models were fitted "
        "using the reported chronological blocked folds. Predictions and metrics "
        "are exploratory only; scientific approval and production execution remain disabled."
    )
    return {
        "status": "EXPLORATORY_BENCHMARK_COMPLETE", "readiness": readiness_report,
        "target": {key: target_metadata[key] for key in ("source_id", "unit", "spatial_support", "temporal_support")},
        "feature_ids": ids, "years": [int(year[0]), int(year[-1])],
        "fold_count": len(readiness["folds"]), "models": results,
        "ensemble": {
            "folds": ensemble_records, "pooled_out_of_fold_metrics": _metrics(obs, pred),
            "pooled_climatology_baseline": _metrics(obs, clim),
            "pooled_persistence_baseline": _metrics(obs, persist),
            "composition": "fixed equal-weight RF/GBR/GPR; no validation-fitted weights",
        },
        "benchmark_executed": True, "production_execution_allowed": False,
        "scientific_approval": False,
        "claim_level": "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        "software": {"scikit_learn": sklearn.__version__, "random_state": random_state},
        "model_warnings": warnings_seen,
        "model_specifications": {
            "random_forest": {"n_estimators": 300, "max_features": 1.0, "min_samples_leaf": 2},
            "gradient_boosting": {"n_estimators": 150, "learning_rate": 0.03, "max_depth": 2, "loss": "huber"},
            "gaussian_process": {"kernel": "ConstantKernel * RBF + WhiteKernel", "interval": "mean +/- 1.96 predictive standard deviations"},
        },
        "limitations": [
            "Exploratory blocked-CV only; not a millennial transfer-function validation.",
            "Persistence is a rolling one-step hindcast, not a multi-year forecast.",
            "GPR intervals are uncalibrated model intervals, not total paleoclimate uncertainty.",
            "Fixed equal-weight ensemble is exploratory, not optimized or scientifically approved.",
        ],
    }
