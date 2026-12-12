#!/usr/bin/env python3
"""Run Phase-4 independent back-tests on Phase-3 proxy/climate artifacts."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    from uzpac.science.independent_backtest import (
        autocorrelation_aware_significance,
        chronological_backtest,
        multi_cross_validation,
    )
except ImportError:
    from science.independent_backtest import (  # type: ignore[no-redef]
        autocorrelation_aware_significance,
        chronological_backtest,
        multi_cross_validation,
    )

CALIBRATION = (1959, 1980)
HOLDOUT = (1981, 2005)
SURROGATE_ITERATIONS = 999


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def pages2k_models_from_summary(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Load every per-site/per-variable model from the Phase-3 summary CSV."""
    return [
        {
            "site_id": row["site_id"],
            "climate_variable": row["climate_variable"],
            "selected_target": row.get("selected_target", ""),
            "status": row.get("status", ""),
        }
        for row in rows
        if row.get("site_id") and row.get("climate_variable")
    ]


def number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def series_from_rows(
    rows: list[dict[str, str]], id_key: str, year_key: str, value_key: str
) -> dict[str, dict[int, float]]:
    result: dict[str, dict[int, float]] = defaultdict(dict)
    for row in rows:
        value = number(row.get(value_key))
        if value is None:
            continue
        identifier = row[id_key]
        year = int(row[year_key])
        if year in result[identifier]:
            raise ValueError(f"duplicate year {year} in {value_key}/{identifier}")
        result[identifier][year] = value
    return dict(result)


def target_column(target_source: str, selected_target: str) -> str:
    if "ERA5-Land" in target_source:
        return f"era5_land_{selected_target}"
    if "NOAA GHCN" in target_source:
        return f"station_{selected_target}"
    return f"era5_{selected_target}"


def fit_ols(pairs: list[tuple[float, float]]) -> tuple[float, float] | None:
    if len(pairs) < 3:
        return None
    xs = [pair[0] for pair in pairs]
    ys = [pair[1] for pair in pairs]
    xbar, ybar = statistics.mean(xs), statistics.mean(ys)
    denominator = sum((x - xbar) ** 2 for x in xs)
    if denominator <= 0:
        return None
    slope = sum((x - xbar) * (y - ybar) for x, y in pairs) / denominator
    return ybar - slope * xbar, slope


def score(observed: list[float], predicted: list[float], baseline: float) -> dict[str, Any]:
    if len(observed) != len(predicted):
        raise ValueError("observed and predicted must have equal lengths")
    errors = [prediction - actual for prediction, actual in zip(predicted, observed)]
    residual_sse = sum(error * error for error in errors)
    baseline_sse = sum((actual - baseline) ** 2 for actual in observed)
    validation_mean = statistics.mean(observed) if observed else None
    validation_sse = (
        sum((actual - validation_mean) ** 2 for actual in observed)
        if observed else 0.0
    )
    rmse = math.sqrt(statistics.mean(error * error for error in errors)) if errors else None
    baseline_rmse = math.sqrt(baseline_sse / len(observed)) if observed and baseline_sse > 0 else None
    return {
        "n": len(observed),
        "rmse": rmse,
        "mae": statistics.mean(abs(error) for error in errors) if errors else None,
        "bias_prediction_minus_observed": statistics.mean(errors) if errors else None,
        "r": _pearson(observed, predicted) if len(observed) >= 3 else None,
        "re": 1 - residual_sse / baseline_sse if errors and baseline_sse > 0 else None,
        "ce": 1 - residual_sse / validation_sse if errors and validation_sse > 0 else None,
        "baseline_rmse": baseline_rmse,
        "skill_score_vs_training_climatology": (
            1 - (rmse * rmse) / (baseline_rmse * baseline_rmse)
            if rmse is not None and baseline_rmse is not None else None
        ),
    }


def _pearson(x: list[float], y: list[float]) -> float | None:
    mx, my = statistics.mean(x), statistics.mean(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    sx, sy = math.sqrt(sum(v * v for v in dx)), math.sqrt(sum(v * v for v in dy))
    return sum(a * b for a, b in zip(dx, dy)) / (sx * sy) if sx and sy else None


def benjamini_hochberg(items: list[dict[str, Any]]) -> None:
    eligible = [
        item for item in items
        if isinstance(item.get("autocorrelation_aware_significance", {}).get("p_value"), (int, float))
    ]
    ordered = sorted(
        eligible,
        key=lambda item: item["autocorrelation_aware_significance"]["p_value"],
    )
    count = len(ordered)
    running = 1.0
    for reverse_index in range(count - 1, -1, -1):
        item = ordered[reverse_index]
        rank = reverse_index + 1
        p_value = item["autocorrelation_aware_significance"]["p_value"]
        running = min(running, p_value * count / rank)
        item["autocorrelation_aware_significance"]["p_value_fdr_bh"] = min(1.0, running)


def run_raw_rwl_loso(
    proxy_rows: list[dict[str, str]],
    target_rows: list[dict[str, str]],
    target_columns: list[str],
) -> list[dict[str, Any]]:
    proxy = series_from_rows(proxy_rows, "site_id", "year_CE", "rwi_z_train_scaled")
    targets = {
        column: series_from_rows(target_rows, "site_id", "year_CE", column)
        for column in target_columns
    }
    sites = sorted(set(proxy) & set(target_rows[i]["site_id"] for i in range(len(target_rows))))
    output = []
    for column in sorted(set(target_columns)):
        site_targets = targets.get(column, {})
        for held_site in sites:
            training_pairs = []
            for site in sites:
                if site == held_site:
                    continue
                for year in range(CALIBRATION[0], CALIBRATION[1] + 1):
                    if year in proxy.get(site, {}) and year in site_targets.get(site, {}):
                        training_pairs.append((proxy[site][year], site_targets[site][year]))
            fit = fit_ols(training_pairs)
            test_years = [
                year for year in range(HOLDOUT[0], HOLDOUT[1] + 1)
                if year in proxy.get(held_site, {}) and year in site_targets.get(held_site, {})
            ]
            if fit is None or len(test_years) < 10:
                output.append({
                    "held_out_site": held_site,
                    "target": column,
                    "status": "INSUFFICIENT_OVERLAP",
                    "n_training_site_years": len(training_pairs),
                    "n_test_years": len(test_years),
                })
                continue
            intercept, slope = fit
            observed = [site_targets[held_site][year] for year in test_years]
            predicted = [intercept + slope * proxy[held_site][year] for year in test_years]
            output.append({
                "held_out_site": held_site,
                "training_sites": [site for site in sites if site != held_site],
                "target": column,
                "status": "ASSESSED",
                "protocol": "Leave one complete proxy site out; fit pooled calibration pairs from other sites only.",
                "calibration_period": list(CALIBRATION),
                "holdout_period": [min(test_years), max(test_years)],
                "n_training_site_years": len(training_pairs),
                "n_test_years": len(test_years),
                "coefficients": {"intercept": intercept, "slope": slope},
                "holdout_metrics": score(observed, predicted, statistics.mean(
                    pair[1] for pair in training_pairs
                )),
            })
    return output


def run_pages2k_loso(rows: list[dict[str, str]], models: list[dict[str, Any]]) -> list[dict[str, Any]]:
    proxies: dict[str, dict[int, dict[str, str]]] = defaultdict(dict)
    for row in rows:
        proxies[row["proxy_id"]][int(row["year_CE"])] = row
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for model in models:
        selected = model.get("selected_target")
        variable = model.get("climate_variable")
        if selected and variable:
            groups[(variable, selected)].append(model["site_id"])

    results = []
    for (variable, selected), proxy_ids in sorted(groups.items()):
        unique_ids = sorted(set(proxy_ids))
        for held_proxy in unique_ids:
            training_ids = [proxy_id for proxy_id in unique_ids if proxy_id != held_proxy]
            target_key = f"era5_{selected}"
            training_pairs = []
            for train_proxy in training_ids:
                for year, row in proxies.get(train_proxy, {}).items():
                    if CALIBRATION[0] <= year <= CALIBRATION[1]:
                        x_value = number(row.get("proxy_value"))
                        y_value = number(row.get(target_key))
                        if x_value is not None and y_value is not None:
                            training_pairs.append((x_value, y_value))
            fit = fit_ols(training_pairs) if len(training_ids) >= 2 else None
            test_rows = [
                row for year, row in proxies.get(held_proxy, {}).items()
                if HOLDOUT[0] <= year <= HOLDOUT[1]
                and number(row.get("proxy_value")) is not None
                and number(row.get(target_key)) is not None
            ]
            if fit is None or len(test_rows) < 10:
                results.append({
                    "held_out_site": held_proxy,
                    "climate_variable": variable,
                    "target": selected,
                    "status": "INSUFFICIENT_OVERLAP",
                    "training_sites": training_ids,
                    "n_training_site_years": len(training_pairs),
                    "n_test_years": len(test_rows),
                })
                continue
            intercept, slope = fit
            observed = [float(row[target_key]) for row in test_rows]
            predicted = [intercept + slope * float(row["proxy_value"]) for row in test_rows]
            results.append({
                "held_out_site": held_proxy,
                "training_sites": training_ids,
                "climate_variable": variable,
                "target": selected,
                "status": "ASSESSED",
                "protocol": "Leave one complete PAGES2k proxy site out; fit on other sites' calibration pairs only.",
                "calibration_period": list(CALIBRATION),
                "holdout_period": [
                    min(int(row["year_CE"]) for row in test_rows),
                    max(int(row["year_CE"]) for row in test_rows),
                ],
                "n_training_site_years": len(training_pairs),
                "n_test_years": len(test_rows),
                "coefficients": {"intercept": intercept, "slope": slope},
                "holdout_metrics": score(
                    observed, predicted, statistics.mean(pair[1] for pair in training_pairs)
                ),
            })
    return results


def run_pages2k_lopo(rows: list[dict[str, str]], models: list[dict[str, Any]]) -> dict[str, Any]:
    model_lookup = {
        (model.get("site_id"), model.get("climate_variable")): model for model in models
    }
    proxies: dict[str, dict[str, Any]] = {}
    for row in rows:
        proxy_id = row["proxy_id"]
        item = proxies.setdefault(proxy_id, {
            "location": (row.get("climate_grid_latitude"), row.get("climate_grid_longitude")),
            "years": {},
        })
        item["years"][int(row["year_CE"])] = row

    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for proxy_id, item in proxies.items():
        lat, lon = item["location"]
        if not lat or not lon:
            continue
        for climate_variable in ("temperature", "precipitation"):
            model = model_lookup.get((proxy_id, climate_variable))
            selected = model.get("selected_target") if model else None
            if selected:
                groups[(f"{lat},{lon}", climate_variable)].append(proxy_id)

    results = []
    for (grid_key, climate_variable), proxy_ids in sorted(groups.items()):
        unique_ids = sorted(set(proxy_ids))
        if len(unique_ids) < 2:
            continue
        for held_proxy in unique_ids:
            model = model_lookup[(held_proxy, climate_variable)]
            target_key = f"era5_{model['selected_target']}"
            training_pairs = []
            for train_proxy in unique_ids:
                if train_proxy == held_proxy:
                    continue
                for year, row in proxies[train_proxy]["years"].items():
                    if CALIBRATION[0] <= year <= CALIBRATION[1]:
                        x_value, y_value = number(row.get("proxy_value")), number(row.get(target_key))
                        if x_value is not None and y_value is not None:
                            training_pairs.append((x_value, y_value))
            fit = fit_ols(training_pairs)
            test_rows = [
                row for year, row in proxies[held_proxy]["years"].items()
                if HOLDOUT[0] <= year <= HOLDOUT[1]
                and number(row.get("proxy_value")) is not None
                and number(row.get(target_key)) is not None
            ]
            if fit is None or len(test_rows) < 10:
                status = "INSUFFICIENT_OVERLAP"
                metrics = None
            else:
                intercept, slope = fit
                observed = [float(row[target_key]) for row in test_rows]
                predicted = [intercept + slope * float(row["proxy_value"]) for row in test_rows]
                metrics = score(observed, predicted, statistics.mean(pair[1] for pair in training_pairs))
                status = "ASSESSED"
            results.append({
                "held_out_proxy": held_proxy,
                "training_proxies": [item for item in unique_ids if item != held_proxy],
                "grid_key": grid_key,
                "climate_variable": climate_variable,
                "status": status,
                "n_training_proxy_years": len(training_pairs),
                "n_test_years": len(test_rows),
                "holdout_metrics": metrics,
            })
    if not results:
        return {
            "status": "NOT_ESTIMABLE",
            "method": "Leave one independent proxy record out within an identical ERA5 grid cell.",
            "reason": (
                "No ERA5 grid cell contains at least two distinct PAGES2k proxy records with "
                "a common selected climate target. No spatially separate proxies were treated "
                "as co-located replicates."
            ),
            "eligible_grid_groups": 0,
            "results": [],
        }
    return {
        "status": "ASSESSED",
        "method": "Leave one independent proxy record out within an identical ERA5 grid cell.",
        "eligible_grid_groups": len({item["grid_key"] for item in results}),
        "results": results,
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    input_dir, output_dir = Path(args.input_dir), Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    required = [
        input_dir / "calibration_results.json",
        input_dir / "proxy_chronologies.csv",
        input_dir / "seasonal_climate_targets.csv",
        input_dir / "pages2k_calibration_results.json",
        input_dir / "pages2k_backtest_inputs.csv",
        input_dir / "pages2k_calibration_summary.csv",
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("Phase-4 inputs missing: " + ", ".join(missing))

    raw_results = json.loads(required[0].read_text(encoding="utf-8"))
    pages_results = json.loads(required[3].read_text(encoding="utf-8"))
    proxy_rows, target_rows = read_csv(required[1]), read_csv(required[2])
    pages_rows = read_csv(required[4])
    pages_models = pages2k_models_from_summary(read_csv(required[5]))
    expected_pages_models = pages_results.get("model_count")
    if expected_pages_models is not None and len(pages_models) != expected_pages_models:
        raise ValueError(
            "PAGES2k model summary count does not match calibration results: "
            f"{len(pages_models)} != {expected_pages_models}"
        )

    reports: list[dict[str, Any]] = []
    target_columns: set[str] = set()
    loso_target_columns: set[str] = set()
    for model in raw_results.get("models", []):
        selected = model.get("selected_target")
        source = model.get("target_source", "")
        if not selected:
            reports.append({
                "proxy_id": model.get("site_id"),
                "source": "NOAA ITRDB raw RWL",
                "target_source": source,
                "status": "NOT_ESTIMABLE",
                "reason": "Phase-3 model did not select a climate target due to insufficient overlap.",
            })
            continue
        column = target_column(source, selected)
        target_columns.add(column)
        if not source.startswith("NOAA GHCN"):
            loso_target_columns.add(column)
        proxy = series_from_rows(proxy_rows, "site_id", "year_CE", "rwi_z_train_scaled").get(
            model["site_id"], {}
        )
        target = series_from_rows(target_rows, "site_id", "year_CE", column).get(
            model["site_id"], {}
        )
        paired_holdout_proxy = {y: v for y, v in proxy.items() if HOLDOUT[0] <= y <= HOLDOUT[1]}
        paired_holdout_target = {y: v for y, v in target.items() if HOLDOUT[0] <= y <= HOLDOUT[1]}
        significance = autocorrelation_aware_significance(
            [paired_holdout_proxy[y] for y in sorted(set(paired_holdout_proxy) & set(paired_holdout_target))],
            [paired_holdout_target[y] for y in sorted(set(paired_holdout_proxy) & set(paired_holdout_target))],
            iterations=SURROGATE_ITERATIONS,
            seed=20261212 + len(reports),
        )
        reports.append({
            "proxy_id": model["site_id"],
            "proxy_source": "NOAA ITRDB raw ring-width chronology",
            "target_source": source,
            "target": selected,
            "phase3_status": model.get("status"),
            "chronological_blocked": chronological_backtest(proxy, target),
            "multi_cross_validation": multi_cross_validation(proxy, target),
            "autocorrelation_aware_significance": significance,
        })

    for model in pages_models:
        selected = model.get("selected_target")
        if not selected:
            reports.append({
                "proxy_id": model.get("site_id"),
                "proxy_source": "PAGES2k v2.0.0 trsgi",
                "climate_variable": model.get("climate_variable"),
                "status": "NOT_ESTIMABLE",
                "reason": "Phase-3 model did not select a target because overlap was insufficient.",
            })
            continue
        rows_for_proxy = [row for row in pages_rows if row["proxy_id"] == model["site_id"]]
        proxy = {
            int(row["year_CE"]): float(row["proxy_value"])
            for row in rows_for_proxy if number(row.get("proxy_value")) is not None
        }
        column = f"era5_{selected}"
        target = {
            int(row["year_CE"]): float(row[column])
            for row in rows_for_proxy if number(row.get(column)) is not None
        }
        shared = sorted(set(proxy) & set(target))
        holdout_years = [year for year in shared if HOLDOUT[0] <= year <= HOLDOUT[1]]
        significance = autocorrelation_aware_significance(
            [proxy[year] for year in holdout_years],
            [target[year] for year in holdout_years],
            iterations=SURROGATE_ITERATIONS,
            seed=20300000 + len(reports),
        )
        reports.append({
            "proxy_id": model["site_id"],
            "proxy_source": "PAGES2k v2.0.0 standardized trsgi",
            "climate_variable": model.get("climate_variable"),
            "target": selected,
            "phase3_status": model.get("status"),
            "chronological_blocked": chronological_backtest(proxy, target),
            "multi_cross_validation": multi_cross_validation(proxy, target),
            "autocorrelation_aware_significance": significance,
        })

    benjamini_hochberg(reports)
    loso_raw = run_raw_rwl_loso(proxy_rows, target_rows, sorted(loso_target_columns))
    loso_pages2k = run_pages2k_loso(pages_rows, pages_models)
    loso = {
        "status": "ASSESSED" if any(item["status"] == "ASSESSED" for item in loso_raw + loso_pages2k) else "NOT_ESTIMABLE",
        "method": "Leave one complete proxy site out; fit on other sites only.",
        "raw_rwl_results": loso_raw,
        "pages2k_results": loso_pages2k,
    }
    lopo = run_pages2k_lopo(pages_rows, pages_models)
    summary = {
        "schema_version": "1.0.0",
        "phase": 4,
        "title": "Independent statistical back-test",
        "status": "EXPERIMENTAL_BACKTEST_COMPLETE",
        "calibration_period_reference": list(CALIBRATION),
        "primary_holdout_reference": list(HOLDOUT),
        "protocol": {
            "chronological_blocked_validation": "Expanding-window contiguous blocks; one-year embargo; no random shuffling.",
            "multi_cross_validation": "Repeated expanding-window tests with 5- and 10-year contiguous blocks.",
            "leave_one_site_out": "Raw-RWL spatial transfer: fit on all other sites' calibration pairs, evaluate the held-out site's later years.",
            "leave_one_proxy_out": "PAGES2k records are held out only against other records in the exact same ERA5 grid cell; otherwise NOT_ESTIMABLE.",
            "autocorrelation_aware_significance": (
                "Ebisuzaki Fourier phase-randomized surrogate test on the fixed 1981-2005 holdout; "
                f"{SURROGATE_ITERATIONS} deterministic-seed Monte Carlo surrogates per model; "
                "Benjamini-Hochberg FDR adjustment across assessed model tests."
            ),
            "limitations": [
                "The instrumental/reanalysis overlap is short and cannot validate millennial transfer functions.",
                "ERA5/ERA5-Land are gridded reanalysis targets, not station observations.",
                "PAGES2k standardized trsgi preprocessing is inherited from its published source; this is not a blind raw-proxy preprocessing test.",
                "LOPO is not estimable when no independent co-located proxy records share an exact grid cell.",
                "A successful code back-test does not scientifically approve any proxy model.",
            ],
        },
        "model_reports": reports,
        "excluded_proxy_families": [
            {
                "proxy_family": "Speleothem delta18O",
                "status": "NOT_ESTIMABLE",
                "reason": "No verified site-matched modern precipitation/drip-water isotope and calcite monitoring series is registered for the repository specimens.",
            },
            {
                "proxy_family": "Speleothem delta13C",
                "status": "NOT_ESTIMABLE",
                "reason": "No verified site-matched modern cave, soil/vegetation and hydrological monitoring series is registered for the repository specimens.",
            },
            {
                "proxy_family": "Axsikent and Qanqa archaeobotanical remains",
                "status": "NOT_ESTIMABLE",
                "reason": "Context-dated archaeological remains are not annual instrumental climate series; sample/context chronology and proxy formation evidence are not yet sufficient for this back-test.",
            },
            {
                "proxy_family": "Legacy Axsikent and Qanqa ERA5 annual CSVs",
                "status": "NOT_ESTIMABLE",
                "reason": "Coordinates, exact ERA5 request/grid provenance and reproducible aggregation metadata are not established for the legacy files.",
            },
        ],
        "leave_one_site_out": loso,
        "leave_one_proxy_out": lopo,
        "source_manifest": {
            path.name: {"sha256": sha256_file(path), "bytes": path.stat().st_size}
            for path in required
        },
        "scientifically_validated_model_count": 0,
        "synthetic_observations_created": False,
        "source_data_modified": False,
        "existing_results_overwritten": False,
    }
    json_path = output_dir / "phase4_independent_backtest.json"
    json_path.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    summary_rows = []
    for report in reports:
        chrono = report.get("chronological_blocked", {})
        significance = report.get("autocorrelation_aware_significance", {})
        summary_rows.append({
            "proxy_id": report.get("proxy_id"),
            "proxy_source": report.get("proxy_source"),
            "climate_variable": report.get("climate_variable"),
            "target_source": report.get("target_source"),
            "target": report.get("target"),
            "chronological_status": chrono.get("status"),
            "chronological_folds": chrono.get("fold_count"),
            "pooled_rmse": (chrono.get("pooled_metrics") or {}).get("rmse"),
            "pooled_re": (chrono.get("pooled_metrics") or {}).get("re"),
            "pooled_ce": (chrono.get("pooled_metrics") or {}).get("ce"),
            "pooled_cvre": chrono.get("cvre"),
            "skill_score_vs_training_climatology": (chrono.get("pooled_metrics") or {}).get("skill_score_vs_training_climatology"),
            "autocorrelation_p": significance.get("p_value"),
            "autocorrelation_p_fdr_bh": significance.get("p_value_fdr_bh"),
        })
    with (output_dir / "phase4_backtest_summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summary_rows[0]) if summary_rows else ["proxy_id"])
        writer.writeheader()
        writer.writerows(summary_rows)
    print(
        f"Phase-4 back-test complete: {len(reports)} proxy/model reports; "
        f"LOSO={summary['leave_one_site_out']['status']}; LOPO={lopo['status']}; "
        f"scientifically validated models=0."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
