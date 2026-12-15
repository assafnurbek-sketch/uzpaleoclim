#!/usr/bin/env python3
"""Reproduce the published Talisman F11 COPRA chronology with COPRA2.

This creates a new, explicitly exploratory ensemble. It does not import or claim
to reproduce the unavailable published posterior bit-for-bit.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HORIZONS_PATH = Path("data/external_sources/talisman2024/talisman_f11_u_th_horizons.csv")
PROXY_PATH = Path("data/external_sources/talisman2024/tan2024-f11_iso.txt.gz")
PUBLICATION_DOI = "10.1073/pnas.2321645121"
DATASET_DOI = "10.25921/wasd-k028"
COPRA2_VERSION = "2.0.0rc11"


@dataclass(frozen=True)
class Horizon:
    sample_id: str
    depth_mm: float
    age_cal_bp: float
    age_2sigma_years: float


@dataclass(frozen=True)
class ProxySample:
    depth_mm: float
    d18o_permil_vpdb: float


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _number(value: Any, label: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} is not numeric: {value!r}") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} is not finite: {value!r}")
    return result


def load_inputs(root: Path = ROOT) -> tuple[list[Horizon], list[ProxySample], int]:
    from scripts.build_speleothem_proxy_evidence import parse_noaa_speleothem_file

    horizons_file = root / HORIZONS_PATH
    proxy_file = root / PROXY_PATH
    with horizons_file.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))

    horizons: list[Horizon] = []
    for row in rows:
        if str(row.get("date_used") or "").strip().lower() == "no":
            continue
        if str(row.get("date_type") or "").strip().lower() == "hiatus":
            continue
        horizons.append(
            Horizon(
                sample_id=str(row.get("sample_id") or row.get("samp_id") or "").strip(),
                depth_mm=_number(row.get("depth_top_mm"), "depth_top_mm"),
                age_cal_bp=_number(row.get("age_corr_BP1950"), "age_corr_BP1950"),
                age_2sigma_years=_number(row.get("age_corr_2s_yr"), "age_corr_2s_yr"),
            )
        )
    horizons.sort(key=lambda item: item.depth_mm)
    if len(horizons) != 33:
        raise ValueError(f"Expected 33 active F11 U-Th horizons; found {len(horizons)}.")
    if any(item.age_2sigma_years <= 0 for item in horizons):
        raise ValueError("Every F11 U-Th horizon must have a positive reported 2σ width.")
    if any(b.depth_mm <= a.depth_mm for a, b in zip(horizons, horizons[1:])):
        raise ValueError("F11 U-Th depths must be unique and strictly increasing.")
    if any(b.age_cal_bp <= a.age_cal_bp for a, b in zip(horizons, horizons[1:])):
        raise ValueError("F11 corrected U-Th ages are not strictly increasing with depth.")

    parsed = parse_noaa_speleothem_file(proxy_file)
    all_proxy = [
        ProxySample(
            depth_mm=_number(row["depth_mm"], "proxy depth"),
            d18o_permil_vpdb=_number(row["d18OcarbVPDB"], "d18O"),
        )
        for row in parsed
        if row.get("d18OcarbVPDB") is not None
    ]
    minimum_depth = horizons[0].depth_mm
    maximum_depth = horizons[-1].depth_mm
    proxy = sorted(
        (
            item for item in all_proxy
            if minimum_depth <= item.depth_mm <= maximum_depth
        ),
        key=lambda item: item.depth_mm,
    )
    out_of_range = len(all_proxy) - len(proxy)
    if len(proxy) != 1926:
        raise ValueError(f"Expected 1,926 in-range F11 δ18O samples; found {len(proxy)}.")
    if any(b.depth_mm <= a.depth_mm for a, b in zip(proxy, proxy[1:])):
        raise ValueError("In-range F11 proxy depths must be unique and strictly increasing.")

    proxy_depths = [item.depth_mm for item in proxy]
    for horizon in horizons:
        matches = sum(abs(depth - horizon.depth_mm) <= 1e-8 for depth in proxy_depths)
        if matches != 1:
            raise ValueError(
                f"Expected one exact δ18O sample at U-Th horizon {horizon.sample_id}; found {matches}."
            )
    return horizons, proxy, out_of_range


def write_input_files(
    scenario_dir: Path,
    horizons: list[Horizon],
    proxy: list[ProxySample],
    sigma_divisor: float,
) -> tuple[Path, Path]:
    scenario_dir.mkdir(parents=True, exist_ok=True)
    dating_path = scenario_dir / "f11_dating.csv"
    proxy_path = scenario_dir / "f11_d18o_proxy.csv"
    with dating_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["depth_mm", "age_cal_bp", "age_error_1sigma_years"])
        for item in horizons:
            writer.writerow(
                [
                    f"{item.depth_mm:.8f}",
                    f"{item.age_cal_bp:.8f}",
                    f"{item.age_2sigma_years / sigma_divisor:.8f}",
                ]
            )
    with proxy_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["depth_mm", "d18O_permil_VPDB"])
        for item in proxy:
            writer.writerow([f"{item.depth_mm:.8f}", f"{item.d18o_permil_vpdb:.8f}"])
    return dating_path, proxy_path


def _number_allow_nan(value: Any, label: str) -> float:
    if str(value).strip().lower() in {"", "nan", "na", "null"}:
        return float("nan")
    result = _number(value, label)
    return result


def read_age_model_ensemble(path: Path, expected_realizations: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader, None)
        if header is None or len(header) < 3:
            raise ValueError(f"Invalid COPRA2 age-model ensemble header in {path}.")
        if len(header) - 2 != expected_realizations:
            raise ValueError(
                f"Expected {expected_realizations} age realizations; found {len(header) - 2}."
            )
        depths: list[float] = []
        proxy_values: list[float] = []
        realizations: list[list[float]] = []
        for line_number, row in enumerate(reader, start=2):
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"Unexpected column count at {path}:{line_number}.")
            depths.append(_number(row[0], "ensemble depth"))
            proxy_values.append(_number(row[1], "ensemble proxy value"))
            realizations.append([_number(value, "ensemble age") for value in row[2:]])
    matrix = np.asarray(realizations, dtype=float)
    if matrix.ndim != 2 or matrix.shape[1] != expected_realizations:
        raise ValueError("COPRA2 age-model ensemble has an unexpected shape.")
    if not np.isfinite(matrix).all():
        raise ValueError("COPRA2 age-model ensemble contains missing or non-finite ages.")
    order = np.argsort(np.asarray(depths))
    return np.asarray(depths)[order], np.asarray(proxy_values)[order], matrix[order]


def compress_proxy_ensemble(path: Path, expected_realizations: int) -> tuple[str, int, int, float]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader, None)
        if header is None or len(header) < 2:
            raise ValueError(f"Invalid COPRA2 proxy-ensemble header in {path}.")
        if len(header) - 1 != expected_realizations:
            raise ValueError(
                f"Expected {expected_realizations} proxy realizations; found {len(header) - 1}."
            )
        ages: list[float] = []
        values: list[list[float]] = []
        for line_number, row in enumerate(reader, start=2):
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"Unexpected proxy-ensemble column count at {path}:{line_number}.")
            ages.append(_number(row[0], "proxy ensemble age"))
            values.append([_number_allow_nan(value, "proxy ensemble value") for value in row[1:]])
    matrix = np.asarray(values, dtype=float)
    if matrix.ndim != 2 or matrix.shape[1] != expected_realizations:
        raise ValueError("COPRA2 proxy ensemble has an unexpected shape.")
    if np.isinf(matrix).any():
        raise ValueError("COPRA2 proxy ensemble contains infinite values.")
    if not np.isfinite(matrix).any():
        raise ValueError("COPRA2 proxy ensemble contains no finite proxy values.")
    if any(not np.isfinite(matrix[:, column]).any() for column in range(matrix.shape[1])):
        raise ValueError("At least one COPRA2 proxy realization contains no finite values.")
    missing_count = int(np.isnan(matrix).sum())
    finite_fraction = float(np.isfinite(matrix).mean())
    output_path = path.with_name("proxy_ensemble_full_age_axis.npz")
    np.savez_compressed(output_path, age_cal_bp=np.asarray(ages), proxy_draws=matrix)
    path.unlink(missing_ok=True)
    return output_path.name, len(ages), missing_count, finite_fraction


def summarize_scenario(
    scenario_dir: Path,
    horizons: list[Horizon],
    ensemble_path: Path,
    proxy_ensemble_path: Path,
    expected_realizations: int,
    scenario: str,
    sigma_divisor: float,
    check_output: str,
    uncertainty_check_output: str,
    run_output: str,
    interp_uncertainty_factor: float | None,
) -> dict[str, Any]:
    (scenario_dir / "copra_check.log").write_text(check_output, encoding="utf-8")
    (scenario_dir / "copra_uncertainty_check.log").write_text(
        uncertainty_check_output, encoding="utf-8"
    )
    (scenario_dir / "copra_run.log").write_text(run_output, encoding="utf-8")
    depths, proxy_values, age_draws = read_age_model_ensemble(
        ensemble_path, expected_realizations
    )
    (
        proxy_ensemble_file,
        proxy_ensemble_rows,
        proxy_ensemble_missing_count,
        proxy_ensemble_finite_fraction,
    ) = compress_proxy_ensemble(proxy_ensemble_path, expected_realizations)
    horizon_draws: list[np.ndarray] = []
    for horizon in horizons:
        matches = np.flatnonzero(np.abs(depths - horizon.depth_mm) <= 1e-8)
        if len(matches) != 1:
            raise ValueError(
                f"COPRA2 output does not contain one exact row for horizon {horizon.sample_id}."
            )
        horizon_draws.append(age_draws[int(matches[0])])
    horizon_matrix = np.vstack(horizon_draws)
    covariance = np.cov(horizon_matrix, rowvar=True, ddof=1)
    ensemble_npz_path = scenario_dir / "age_model_ensemble_full_in_range_proxy_depths.npz"
    np.savez_compressed(
        ensemble_npz_path,
        depth_mm=depths,
        proxy_values=proxy_values,
        age_draws=age_draws,
    )
    ensemble_path.unlink(missing_ok=True)

    horizon_ensemble_path = scenario_dir / "age_model_ensemble_at_33_u_th_horizons.csv"
    with horizon_ensemble_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["sample_id", "depth_mm", *[f"age_{i + 1}" for i in range(expected_realizations)]])
        for horizon, draws in zip(horizons, horizon_matrix, strict=True):
            writer.writerow([horizon.sample_id, f"{horizon.depth_mm:.8f}", *[f"{v:.8f}" for v in draws]])

    covariance_path = scenario_dir / "age_depth_covariance_at_33_u_th_horizons.csv"
    with covariance_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        sample_ids = [item.sample_id for item in horizons]
        writer.writerow(["sample_id", *sample_ids])
        for sample_id, row in zip(sample_ids, covariance, strict=True):
            writer.writerow([sample_id, *[f"{value:.8f}" for value in row]])

    median = np.quantile(age_draws, 0.5, axis=1)
    lower = np.quantile(age_draws, 0.025, axis=1)
    upper = np.quantile(age_draws, 0.975, axis=1)
    summary_path = scenario_dir / "age_model_summary.csv"
    with summary_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "depth_mm",
                "d18O_permil_VPDB",
                "age_median_calBP",
                "age_q2_5_calBP",
                "age_q97_5_calBP",
                "age_95pct_interval_width_years",
            ]
        )
        for depth, value, med, lo, hi in zip(depths, proxy_values, median, lower, upper, strict=True):
            writer.writerow(
                [
                    f"{depth:.8f}",
                    f"{value:.8f}",
                    f"{med:.8f}",
                    f"{lo:.8f}",
                    f"{hi:.8f}",
                    f"{hi - lo:.8f}",
                ]
            )

    return {
        "scenario": scenario,
        "status": "EXPLORATORY_REPRODUCTION_NOT_PUBLISHED_POSTERIOR",
        "copra2_version": importlib.metadata.version("copra2"),
        "monte_carlo_realizations": expected_realizations,
        "random_seed": 20261215,
        "interpolation": "pchip",
        "between_dating_growth_variability": (
            "OFF" if interp_uncertainty_factor is None else f"ON factor {interp_uncertainty_factor:g}"
        ),
        "dating_depth_error": "NOT_PROVIDED; COPRA2 default fixed dating depths",
        "proxy_sample_width": "NOT_PROVIDED; COPRA2 point-sample default",
        "proxy_value_error": "NOT_PROVIDED_PER_SAMPLE; no proxy error column supplied",
        "interp_uncertainty_factor": interp_uncertainty_factor,
        "reported_age_error_field": "age_corr_2s_yr",
        "reported_error_is_2sigma": True,
        "sigma_divisor": sigma_divisor,
        "error_interpretation": (
            "Reported marginal 2σ widths divided by 2 to supply COPRA2's required 1σ input; "
            "this is an explicit symmetric-Gaussian approximation, not a source-provided posterior."
            if sigma_divisor == 2.0
            else "Reported marginal 2σ widths passed unchanged as a conservative sensitivity scenario; "
            "not interpreted as a statistically calibrated 1σ distribution."
        ),
        "u_th_horizon_count": len(horizons),
        "proxy_sample_count": len(depths),
        "age_depth_covariance_dimension": int(covariance.shape[0]),
        "age_depth_covariance_file": covariance_path.name,
        "age_model_ensemble_full_file": ensemble_npz_path.name,
        "proxy_ensemble_full_file": proxy_ensemble_file,
        "proxy_ensemble_rows": proxy_ensemble_rows,
        "proxy_ensemble_missing_value_count": proxy_ensemble_missing_count,
        "proxy_ensemble_finite_fraction": proxy_ensemble_finite_fraction,
        "proxy_ensemble_dt_years": 4,
        "age_model_ensemble_at_horizons_file": horizon_ensemble_path.name,
        "age_model_summary_file": summary_path.name,
        "mean_95pct_age_interval_width_years": float(np.mean(upper - lower)),
        "copra_check_exit_code": 0,
        "copra_check_output": check_output[-12000:],
        "copra_uncertainty_check_exit_code": 0,
        "copra_uncertainty_check_output": uncertainty_check_output[-12000:],
        "copra_run_output": run_output[-12000:],
        "ensemble_source_file": ensemble_npz_path.name,
    }


def run_scenario(
    root: Path,
    output_dir: Path,
    horizons: list[Horizon],
    proxy: list[ProxySample],
    scenario: str,
    sigma_divisor: float,
    interp_uncertainty_factor: float | None,
    realizations: int,
    seed: int,
) -> dict[str, Any]:
    copra_cli = shutil.which("copra-cli")
    if copra_cli is None:
        raise RuntimeError("copra-cli was not found; install the pinned copra2 package first.")
    scenario_dir = output_dir / scenario
    scenario_dir.mkdir(parents=True, exist_ok=True)
    dating_path, proxy_path = write_input_files(
        scenario_dir, horizons, proxy, sigma_divisor
    )
    check = subprocess.run(
        [
            copra_cli,
            "check",
            "--dating",
            str(dating_path),
            "--proxy",
            str(proxy_path),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if check.returncode != 0:
        raise RuntimeError(
            f"COPRA2 check failed for {scenario}:\n{check.stdout}\n{check.stderr}"
        )
    uncertainty_check = subprocess.run(
        [
            copra_cli,
            "check-uncertainty",
            "--dating",
            str(dating_path),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if uncertainty_check.returncode != 0:
        raise RuntimeError(
            f"COPRA2 leave-one-out uncertainty check failed for {scenario}:\n"
            f"{uncertainty_check.stdout}\n{uncertainty_check.stderr}"
        )
    run_args = [
        copra_cli,
        "run",
        "--dating",
        str(dating_path),
        "--proxy",
        str(proxy_path),
        "--M",
        str(realizations),
        "--interp",
        "pchip",
        "--dt",
        "4",
        "--seed",
        str(seed),
        "--output-dir",
        str(scenario_dir),
    ]
    if interp_uncertainty_factor is not None:
        run_args.extend(["--interp-uncertainty", str(interp_uncertainty_factor)])
    run = subprocess.run(
        run_args,
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if run.returncode != 0:
        raise RuntimeError(
            f"COPRA2 run failed for {scenario}:\n{run.stdout}\n{run.stderr}"
        )
    csv_outputs = sorted(scenario_dir.glob("*.csv"))
    ensemble_files = [
        path for path in csv_outputs
        if "ensemble" in path.name.lower()
        and ("agemodel" in path.name.lower() or "age_model" in path.name.lower())
    ]
    proxy_ensemble_files = [
        path for path in csv_outputs
        if "ensemble" in path.name.lower() and "proxy" in path.name.lower()
    ]
    if len(ensemble_files) != 1:
        raise RuntimeError(
            f"Expected one COPRA2 age-model ensemble in {scenario_dir}; found {len(ensemble_files)}."
        )
    if len(proxy_ensemble_files) != 1:
        raise RuntimeError(
            f"Expected one COPRA2 proxy ensemble in {scenario_dir}; found {len(proxy_ensemble_files)}."
        )
    return summarize_scenario(
        scenario_dir,
        horizons,
        ensemble_files[0],
        proxy_ensemble_files[0],
        realizations,
        scenario,
        sigma_divisor,
        check.stdout + "\n" + check.stderr,
        uncertainty_check.stdout + "\n" + uncertainty_check.stderr,
        run.stdout + "\n" + run.stderr,
        interp_uncertainty_factor,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--realizations", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=20261215)
    args = parser.parse_args()
    if args.realizations < 100:
        raise ValueError("At least 100 Monte Carlo realizations are required.")

    installed_version = importlib.metadata.version("copra2")
    if installed_version != COPRA2_VERSION:
        raise RuntimeError(
            f"Expected copra2 {COPRA2_VERSION}; found {installed_version}."
        )
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    horizons, proxy, out_of_range = load_inputs()
    scenarios = [
        ("gaussian_2sigma_to_1sigma_baseline", 2.0, None),
        ("gaussian_2sigma_to_1sigma_growth_variability", 2.0, 1.0),
        ("reported_2sigma_as_1sigma_sensitivity", 1.0, None),
    ]
    results = [
        run_scenario(
            ROOT,
            output_dir,
            horizons,
            proxy,
            scenario,
            divisor,
            interp_factor,
            args.realizations,
            args.seed,
        )
        for scenario, divisor, interp_factor in scenarios
    ]
    report = {
        "schema_version": "1.0.0",
        "dataset_id": "UZPAC-TALISMAN-F11-TAN-2024",
        "publication_doi": PUBLICATION_DOI,
        "dataset_doi": DATASET_DOI,
        "copra2_package": {
            "name": "copra2",
            "version": COPRA2_VERSION,
            "license": "GPL-3.0",
            "release_status": "PRE_RELEASE",
            "execution": "external CLI dependency; no COPRA2 source code is vendored",
        },
        "published_method": "COPRA with 5,000 Monte Carlo simulations",
        "published_posterior_imported": False,
        "reproduction_status": "EXPLORATORY_COPRA2_REPRODUCTION_WITH_EXPLICIT_ERROR_SCENARIOS",
        "scientific_release_status": "BLOCKED",
        "input_files": {
            str(HORIZONS_PATH): sha256(ROOT / HORIZONS_PATH),
            str(PROXY_PATH): sha256(ROOT / PROXY_PATH),
            "data/external_sources/talisman2024/source_manifest.json": sha256(
                ROOT / "data/external_sources/talisman2024/source_manifest.json"
            ),
        },
        "counts": {
            "active_u_th_horizons": len(horizons),
            "all_raw_d18o_samples": len(proxy) + out_of_range,
            "in_range_d18o_samples": len(proxy),
            "out_of_range_d18o_samples_excluded_from_run": out_of_range,
            "exact_proxy_samples_at_u_th_horizons": len(horizons),
        },
        "scenarios": results,
        "interpretation_limits": [
            "This is a new COPRA2 reproduction, not the published COPRA posterior.",
            "The baseline assumes symmetric Gaussian errors when converting reported 2σ widths to 1σ, as required by COPRA2.",
            "The growth-variability run is a COPRA2 sensitivity at factor 1.0; it is not automatically selected as the preferred model.",
            "The full-2σ-as-1σ run is a deliberately wider sensitivity and is not a calibrated probability distribution.",
            "No dating-depth error, proxy sample width, or per-sample proxy-value error was supplied; COPRA2 defaults are used and reported.",
            "NaN values in the proxy ensemble are retained as missing values and counted; no missing proxy values are imputed.",
            "No climate transfer function, temperature, precipitation, or drought reconstruction is produced.",
            "No scientifically validated climate model is accepted by this chronology experiment.",
        ],
    }
    report_path = output_dir / "talisman_f11_copra2_reproduction.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
