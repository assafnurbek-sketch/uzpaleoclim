#!/usr/bin/env python3
"""Controlled Phase-7 pseudoproxy experiments using a labelled synthetic truth field.

This is deliberately a transparent tpwn-style benchmark, not a VS-Lite implementation
and not a reproduction of pseudoPAGES2k. It uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"
PROVENANCE = "SYNTHETIC/MODELLED"
DESIGN = "tpwn_reference"


def mean(values: list[float]) -> float:
    return statistics.fmean(values) if values else 0.0


def std(values: list[float]) -> float:
    return statistics.stdev(values) if len(values) > 1 else 0.0


def generate_truth_field(n_years: int = 120, n_cells: int = 9) -> list[list[float]]:
    """Return a deterministic annual anomaly field (years x 1-D grid cells)."""
    if n_years < 30 or n_cells < 3:
        raise ValueError("truth field requires at least 30 years and 3 grid cells")
    common = [
        0.75 * math.sin(2 * math.pi * t / 19.0)
        + 0.35 * math.sin(2 * math.pi * t / 7.0)
        + 0.18 * math.cos(2 * math.pi * t / 43.0)
        + 0.004 * (t - (n_years - 1) / 2)
        for t in range(n_years)
    ]
    loadings = [0.72 + 0.055 * cell for cell in range(n_cells)]
    offsets = [0.12 * math.cos(cell / 2.0) for cell in range(n_cells)]
    return [
        [
            offsets[cell] + loadings[cell] * common[t]
            + 0.08 * math.sin(2 * math.pi * t / (11.0 + cell))
            for cell in range(n_cells)
        ]
        for t in range(n_years)
    ]


def generate_pseudoproxies(
    truth: list[list[float]],
    site_cells: list[int],
    snr: float,
    sampling_fraction: float = 1.0,
    seed: int = 7,
) -> list[dict[str, Any]]:
    """Create site series with iid Gaussian noise and explicit missing-year masks.

    SNR is defined as sd(signal) / sd(noise), matching the standard-deviation
    convention used in pseudoPAGES2k. Infinite SNR means zero added white noise.
    """
    if not truth or not truth[0]:
        raise ValueError("truth field is empty")
    if not (math.isinf(snr) or snr > 0):
        raise ValueError("SNR must be positive or infinity")
    if not 0 < sampling_fraction <= 1:
        raise ValueError("sampling_fraction must be in (0, 1]")
    n_cells = len(truth[0])
    if any(cell < 0 or cell >= n_cells for cell in site_cells):
        raise ValueError("site grid index outside truth field")
    rng = random.Random(seed)
    rows = []
    for site_no, cell in enumerate(site_cells, start=1):
        signal = [row[cell] for row in truth]
        signal_sd = std(signal)
        noise_sd = 0.0 if math.isinf(snr) else signal_sd / snr
        values: list[float | None] = []
        realized_noise = []
        for value in signal:
            if rng.random() > sampling_fraction:
                values.append(None)
            else:
                noise = rng.gauss(0.0, noise_sd) if noise_sd else 0.0
                realized_noise.append(noise)
                values.append(value + noise)
        realized_noise_sd = std(realized_noise)
        rows.append({
            "site_id": f"SYNTH_SITE_{site_no:02d}",
            "grid_cell": cell,
            "provenance": PROVENANCE,
            "design": DESIGN,
            "snr_target": "inf" if math.isinf(snr) else snr,
            "signal_sd": signal_sd,
            "noise_sd_target": noise_sd,
            "noise_sd_realized": realized_noise_sd,
            "snr_realized": (
                "inf" if realized_noise_sd == 0 else signal_sd / realized_noise_sd
            ),
            "sampling_fraction_target": sampling_fraction,
            "values": values,
        })
    return rows


def fit_ols(x: list[float], y: list[float]) -> tuple[float, float]:
    if len(x) != len(y) or len(x) < 3:
        raise ValueError("OLS requires at least three paired values")
    xbar, ybar = mean(x), mean(y)
    denominator = sum((value - xbar) ** 2 for value in x)
    if denominator <= 1e-14:
        raise ValueError("proxy calibration series has zero variance")
    slope = sum((a - xbar) * (b - ybar) for a, b in zip(x, y)) / denominator
    return ybar - slope * xbar, slope


def fit_site_models(
    truth: list[list[float]], proxies: list[dict[str, Any]], train_end: int
) -> list[dict[str, float | int | str]]:
    models = []
    for proxy in proxies:
        cell = int(proxy["grid_cell"])
        pairs = [
            (float(value), truth[year][cell])
            for year, value in enumerate(proxy["values"][:train_end])
            if value is not None
        ]
        if len(pairs) < 12:
            continue
        intercept, slope = fit_ols([p[0] for p in pairs], [p[1] for p in pairs])
        models.append({
            "site_id": str(proxy["site_id"]), "grid_cell": cell,
            "intercept": intercept, "slope": slope,
        })
    return models


def reconstruct_field(
    truth: list[list[float]],
    proxies: list[dict[str, Any]],
    train_end: int,
    bandwidth: float = 1.8,
) -> list[list[float]]:
    """Calibrate site-specific proxy->local-climate OLS, then smooth spatially.

    Calibration is restricted to the initial chronological training segment.
    A Gaussian spatial kernel blends site estimates; the training climatology is
    the fallback when no proxy is available in a year.
    """
    if bandwidth <= 0:
        raise ValueError("bandwidth must be positive")
    n_years, n_cells = len(truth), len(truth[0])
    if not 3 <= train_end < n_years:
        raise ValueError("train_end must leave a non-empty verification interval")
    models = fit_site_models(truth, proxies, train_end)
    if len(models) < 2:
        raise ValueError("at least two calibrated proxy sites are required")
    climatology = [mean([truth[t][cell] for t in range(train_end)]) for cell in range(n_cells)]
    proxy_by_site = {str(proxy["site_id"]): proxy for proxy in proxies}
    result = []
    for year in range(n_years):
        site_estimates = []
        for model in models:
            proxy = proxy_by_site[str(model["site_id"])]
            value = proxy["values"][year]
            if value is not None:
                estimate = float(model["intercept"]) + float(model["slope"]) * float(value)
                site_estimates.append((int(model["grid_cell"]), estimate))
        field_row = []
        for cell in range(n_cells):
            weighted = []
            for site_cell, estimate in site_estimates:
                distance = abs(cell - site_cell)
                weight = math.exp(-0.5 * (distance / bandwidth) ** 2)
                weighted.append((weight, estimate - climatology[site_cell]))
            total_weight = sum(item[0] for item in weighted)
            anomaly = (
                sum(weight * value for weight, value in weighted) / total_weight
                if total_weight > 0 else 0.0
            )
            field_row.append(climatology[cell] + anomaly)
        result.append(field_row)
    return result


def metrics(
    observed: list[float], predicted: list[float],
    training_mean: float | list[float], persistence: list[float] | None = None,
) -> dict[str, Any]:
    pairs = [(o, p) for o, p in zip(observed, predicted) if math.isfinite(o) and math.isfinite(p)]
    if len(pairs) < 3:
        return {"status": "INSUFFICIENT_PAIRS", "n": len(pairs)}
    obs, pred = [p[0] for p in pairs], [p[1] for p in pairs]
    errors = [p - o for o, p in pairs]
    sse = sum(error * error for error in errors)
    baseline_values = (
        training_mean if isinstance(training_mean, list)
        else [training_mean] * len(observed)
    )
    if len(baseline_values) != len(observed):
        raise ValueError("climatology baseline length must match observed values")
    climatology_sse = sum(
        (baseline - observation) ** 2
        for observation, baseline in zip(observed, baseline_values)
    )
    validation_mean = mean(obs)
    total_sse = sum((o - validation_mean) ** 2 for o in obs)
    pred_mean, obs_mean = mean(pred), mean(obs)
    covariance = sum((o - obs_mean) * (p - pred_mean) for o, p in pairs)
    denom = math.sqrt(
        sum((o - obs_mean) ** 2 for o in obs)
        * sum((p - pred_mean) ** 2 for p in pred)
    )
    correlation = covariance / denom if denom > 0 else None
    rmse = math.sqrt(sse / len(pairs))
    result = {
        "status": "ASSESSED", "n": len(pairs), "mae": mean([abs(e) for e in errors]),
        "rmse": rmse, "bias_prediction_minus_truth": mean(errors),
        "correlation_r": correlation,
        "r_squared": correlation ** 2 if correlation is not None else None,
        "re_vs_training_climatology": 1 - sse / climatology_sse if climatology_sse > 0 else None,
        "ce_vs_validation_mean": 1 - sse / total_sse if total_sse > 0 else None,
        "skill_vs_climatology_rmse": (
            1 - rmse / math.sqrt(climatology_sse / len(pairs))
            if climatology_sse > 0 else None
        ),
    }
    if persistence is not None and len(persistence) == len(observed):
        persistence_errors = [p - o for o, p in zip(observed, persistence)]
        persistence_rmse = math.sqrt(mean([error * error for error in persistence_errors]))
        result["rmse_persistence_1step"] = persistence_rmse
        result["skill_vs_persistence_rmse"] = (
            1 - rmse / persistence_rmse if persistence_rmse > 0 else None
        )
    return result


def bootstrap_intervals(
    truth: list[list[float]], proxies: list[dict[str, Any]], train_end: int,
    replicates: int = 100, seed: int = 101,
) -> tuple[list[list[float]], list[list[float]]]:
    """Site-bootstrap 90% intervals; not a total uncertainty decomposition."""
    if replicates < 20:
        raise ValueError("at least 20 bootstrap replicates are required")
    rng = random.Random(seed)
    samples = []
    for _ in range(replicates):
        selected = [proxies[rng.randrange(len(proxies))] for _ in range(len(proxies))]
        try:
            samples.append(reconstruct_field(truth, selected, train_end))
        except ValueError:
            continue
    if len(samples) < max(10, replicates // 2):
        raise ValueError("too few successful site-bootstrap replicates")
    n_years, n_cells = len(truth), len(truth[0])
    lower, upper = [], []
    for year in range(n_years):
        low_row, high_row = [], []
        for cell in range(n_cells):
            values = sorted(sample[year][cell] for sample in samples)
            low_row.append(values[int(0.05 * (len(values) - 1))])
            high_row.append(values[int(0.95 * (len(values) - 1))])
        lower.append(low_row)
        upper.append(high_row)
    return lower, upper


def run_experiment(
    snr: float, sampling_fraction: float, seed: int = 7,
    n_years: int = 120, n_cells: int = 9, site_cells: list[int] | None = None,
    bootstrap_replicates: int = 100,
) -> dict[str, Any]:
    truth = generate_truth_field(n_years, n_cells)
    site_cells = site_cells or [0, 2, 4, 6, 8]
    proxies = generate_pseudoproxies(truth, site_cells, snr, sampling_fraction, seed)
    train_end = int(n_years * 0.6)
    reconstruction = reconstruct_field(truth, proxies, train_end)
    lower, upper = bootstrap_intervals(
        truth, proxies, train_end, bootstrap_replicates, seed + 1000
    )
    cell_metrics = []
    for cell in range(n_cells):
        obs = [truth[t][cell] for t in range(train_end, n_years)]
        pred = [reconstruction[t][cell] for t in range(train_end, n_years)]
        persistence = [truth[t - 1][cell] for t in range(train_end, n_years)]
        cell_metrics.append({"grid_cell": cell, **metrics(
            obs, pred, mean([truth[t][cell] for t in range(train_end)]), persistence
        )})
    obs_all = [truth[t][cell] for t in range(train_end, n_years) for cell in range(n_cells)]
    pred_all = [
        reconstruction[t][cell] for t in range(train_end, n_years) for cell in range(n_cells)
    ]
    persistence_all = [
        truth[t - 1][cell] for t in range(train_end, n_years) for cell in range(n_cells)
    ]
    climatology_all = [
        mean([truth[t][cell] for t in range(train_end)])
        for t in range(train_end, n_years) for cell in range(n_cells)
    ]
    overall = metrics(obs_all, pred_all, climatology_all, persistence_all)
    validation_coverage = []
    interval_width = []
    for year in range(train_end, n_years):
        for cell in range(n_cells):
            validation_coverage.append(float(lower[year][cell] <= truth[year][cell] <= upper[year][cell]))
            interval_width.append(upper[year][cell] - lower[year][cell])
    site_coverage = [sum(v is not None for v in p["values"]) / n_years for p in proxies]
    return {
        "schema_version": SCHEMA_VERSION,
        "experiment": "phase7_controlled_synthetic_field_ppe",
        "provenance": PROVENANCE,
        "design": DESIGN,
        "scientific_status": "METHOD_DEMONSTRATION_NOT_REAL_PALEOCLIMATE_VALIDATION",
        "target_metadata": {
            "variable": "synthetic_climate_anomaly",
            "unit": "arbitrary_synthetic_units",
            "season": "annual_synthetic",
            "start_year": 0,
            "end_year": n_years - 1,
            "geography": "abstract_one_dimensional_synthetic_grid",
        },
        "snr_definition": "standard_deviation(signal) / standard_deviation(added_white_noise)",
        "snr": "inf" if math.isinf(snr) else snr,
        "sampling_fraction_target": sampling_fraction,
        "sampling_fraction_observed_mean": mean(site_coverage),
        "site_coverage": site_coverage,
        "seed": seed,
        "n_years": n_years,
        "n_grid_cells": n_cells,
        "site_grid_cells": site_cells,
        "network_design": (
            "3_site_wide" if site_cells == [0, 4, 8] else
            "5_site_wide" if site_cells == [0, 2, 4, 6, 8] else
            "5_site_clustered" if site_cells == [0, 1, 2, 3, 4] else "custom"
        ),
        "training_year_index_range": [0, train_end - 1],
        "verification_year_index_range": [train_end, n_years - 1],
        "calibration": "per-site OLS fitted only on first 60% chronological segment",
        "field_reconstruction": (
            "Gaussian distance-weighted blend of calibrated site anomalies; 1-D synthetic grid"
        ),
        "uncertainty": {
            "method": "site bootstrap percentile interval",
            "replicates_requested": bootstrap_replicates,
            "interval": "90%",
            "mean_verification_coverage": mean(validation_coverage),
            "mean_verification_width": mean(interval_width),
            "limitation": (
                "site-sampling interval only; excludes chronology, proxy formation, "
                "model and climate-forcing uncertainty"
            ),
        },
        "overall_verification_metrics": overall,
        "cell_verification_metrics": cell_metrics,
        "proxies": [{k: v for k, v in p.items() if k != "values"} for p in proxies],
        "truth_field": truth,
        "reconstructed_field": reconstruction,
        "interval_lower": lower,
        "interval_upper": upper,
    }


def compare_independent_reference(
    reconstructed: list[float], reference: list[float],
    reconstruction_metadata: dict[str, Any], reference_metadata: dict[str, Any],
) -> dict[str, Any]:
    """Compare only exact variable/season/time/geography matches; otherwise block."""
    required = ("variable", "unit", "season", "start_year", "end_year", "geography")
    mismatches = {
        key: {
            "reconstruction": reconstruction_metadata.get(key),
            "reference": reference_metadata.get(key),
        }
        for key in required if reconstruction_metadata.get(key) != reference_metadata.get(key)
    }
    if mismatches:
        return {"status": "NOT_COMPARABLE_METADATA_MISMATCH", "mismatches": mismatches}
    if len(reconstructed) != len(reference):
        return {
            "status": "NOT_COMPARABLE_LENGTH_MISMATCH",
            "n_reconstruction": len(reconstructed), "n_reference": len(reference),
        }
    score = metrics(reference, reconstructed, mean(reference))
    for key in (
        "re_vs_training_climatology", "ce_vs_validation_mean", "skill_vs_climatology_rmse"
    ):
        score.pop(key, None)
    return {
        "status": "COMPARABLE_EXPLORATORY_ONLY", "metrics": score,
        "warning": (
            "Published-reference comparison is not an independent validation if the reference "
            "shares input data or model ancestry."
        ),
    }


def run_suite(seed: int = 7, bootstrap_replicates: int = 40) -> list[dict[str, Any]]:
    """Run the SNR x coverage matrix; each case uses the same deterministic truth."""
    scenarios = []
    networks = ([0, 4, 8], [0, 2, 4, 6, 8], [0, 1, 2, 3, 4])
    for site_cells in networks:
        for snr in (math.inf, 10.0, 2.0, 1.0, 0.5, 0.25):
            for sampling_fraction in (1.0, 0.65, 0.35):
                scenarios.append(run_experiment(
                    snr, sampling_fraction, seed=seed, site_cells=site_cells,
                    bootstrap_replicates=bootstrap_replicates
                ))
    return scenarios


def write_suite(scenarios: list[dict[str, Any]], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = []
    for result in scenarios:
        score = result["overall_verification_metrics"]
        uncertainty = result["uncertainty"]
        summary.append({
            "provenance": result["provenance"], "design": result["design"],
            "snr": result["snr"], "sampling_fraction_target": result["sampling_fraction_target"],
            "sampling_fraction_observed_mean": result["sampling_fraction_observed_mean"],
            "network_design": result["network_design"],
            "n_sites": len(result["site_grid_cells"]), "n_grid_cells": result["n_grid_cells"],
            "mae": score.get("mae"), "rmse": score.get("rmse"),
            "bias": score.get("bias_prediction_minus_truth"),
            "r_squared": score.get("r_squared"),
            "re": score.get("re_vs_training_climatology"),
            "ce": score.get("ce_vs_validation_mean"),
            "skill_vs_climatology": score.get("skill_vs_climatology_rmse"),
            "skill_vs_persistence": score.get("skill_vs_persistence_rmse"),
            "interval_coverage_90": uncertainty.get("mean_verification_coverage"),
            "interval_width_90": uncertainty.get("mean_verification_width"),
        })
    (output_dir / "phase7_ppe_suite.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    with (output_dir / "phase7_ppe_suite.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)


def write_outputs(result: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "phase7_ppe_experiment.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    rows = []
    for cell in result["cell_verification_metrics"]:
        rows.append({
            "snr": result["snr"], "sampling_fraction": result["sampling_fraction_target"],
            "grid_cell": cell["grid_cell"],
            **{k: v for k, v in cell.items() if k != "grid_cell"},
        })
    with (output_dir / "phase7_ppe_cell_metrics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="results/phase7-pseudoproxy")
    parser.add_argument("--snr", type=str, default="1", help="positive number or inf")
    parser.add_argument("--sampling-fraction", type=float, default=0.65)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--bootstrap-replicates", type=int, default=100)
    parser.add_argument("--suite", action="store_true", help="run all 54 SNR/coverage/network scenarios")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    if args.suite:
        scenarios = run_suite(args.seed, args.bootstrap_replicates)
        write_suite(scenarios, output_dir)
        print(json.dumps({
            "suite_scenarios": len(scenarios), "provenance": PROVENANCE,
            "output_dir": str(output_dir),
        }, indent=2))
    else:
        snr = math.inf if args.snr.lower() in {"inf", "infinity"} else float(args.snr)
        result = run_experiment(
            snr, args.sampling_fraction, args.seed,
            bootstrap_replicates=args.bootstrap_replicates,
        )
        write_outputs(result, output_dir)
        print(json.dumps({
            "experiment": result["experiment"], "provenance": result["provenance"],
            "snr": result["snr"], "sampling_fraction": result["sampling_fraction_target"],
            "overall_verification_metrics": result["overall_verification_metrics"],
            "uncertainty": result["uncertainty"], "output_dir": str(output_dir),
        }, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
