#!/usr/bin/env python3
"""Calibrate PAGES2k v2.0.0 Kyrgyz tree-ring proxy indices against ERA5."""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

try:
    from .fetch_pages2k_reference_series import haversine_km
    from .run_phase3_tree_ring_calibration import (
        CALIBRATION_END,
        START_YEAR,
        VALIDATION_END,
        fetch_reanalysis,
        fit_and_validate,
        seasonal_targets,
        write_csv,
    )
except ImportError:  # Direct execution from the scripts/ directory.
    from fetch_pages2k_reference_series import haversine_km
    from run_phase3_tree_ring_calibration import (
        CALIBRATION_END,
        START_YEAR,
        VALIDATION_END,
        fetch_reanalysis,
        fit_and_validate,
        seasonal_targets,
        write_csv,
    )

PICEA_REUSE_IDS = {"KYRG012", "KYRG013", "KYRG014", "KYRG015"}
ANNUAL_TEMPERATURE_CANDIDATES = [
    "temperature_annual_mean_c",
    "temperature_jja_c",
    "temperature_may_sep_c",
]
SUMMER_TEMPERATURE_CANDIDATES = [
    "temperature_jja_c",
    "temperature_may_sep_c",
]
ANNUAL_PRECIPITATION_CANDIDATES = [
    "precipitation_annual_mm",
    "precipitation_prev_jul_current_jun_mm",
    "precipitation_may_sep_mm",
    "precipitation_jja_mm",
    "precipitation_apr_sep_mm",
]
SUMMER_PRECIPITATION_CANDIDATES = [
    "precipitation_jja_mm",
    "precipitation_may_sep_mm",
    "precipitation_prev_jul_current_jun_mm",
    "precipitation_apr_sep_mm",
]


def _number(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def candidate_labels_for_seasonality(seasonality: str, climate_variable: str) -> list[str]:
    normalized = (seasonality or "").strip().lower()
    annual = "annual" in normalized
    if climate_variable == "temperature":
        return (
            ANNUAL_TEMPERATURE_CANDIDATES.copy()
            if annual else SUMMER_TEMPERATURE_CANDIDATES.copy()
        )
    if climate_variable == "precipitation":
        return (
            ANNUAL_PRECIPITATION_CANDIDATES.copy()
            if annual else SUMMER_PRECIPITATION_CANDIDATES.copy()
        )
    raise ValueError(f"Unknown climate variable: {climate_variable}")


def load_pages2k_chronologies(path: Path) -> dict[str, dict[int, float]]:
    series: dict[str, dict[int, float]] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            site_id = row["proxy_id"]
            year = int(row["year_ce"])
            value = _number(row["proxy_value"])
            if value is None:
                continue
            if year in series.setdefault(site_id, {}):
                raise ValueError(f"Duplicate PAGES2k year {year} for {site_id}")
            series[site_id][year] = value
    if not series:
        raise ValueError("PAGES2k chronology CSV contains no usable series")
    return series


def load_main_era5_targets(path: Path) -> dict[str, dict[int, dict[str, float | None]]]:
    target_columns = {
        "temperature_jja_c": "era5_temperature_jja_c",
        "temperature_may_sep_c": "era5_temperature_may_sep_c",
        "precipitation_jja_mm": "era5_precipitation_jja_mm",
        "precipitation_may_sep_mm": "era5_precipitation_may_sep_mm",
        "precipitation_prev_jul_current_jun_mm": "era5_precipitation_prev_jul_current_jun_mm",
        "precipitation_apr_sep_mm": "era5_precipitation_apr_sep_mm",
        "temperature_annual_mean_c": "era5_temperature_annual_mean_c",
        "precipitation_annual_mm": "era5_precipitation_annual_mm",
    }
    result: dict[str, dict[int, dict[str, float | None]]] = {}
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            site_id = row["site_id"]
            year = int(row["year_CE"])
            result.setdefault(site_id, {})[year] = {
                target: _number(row.get(column))
                for target, column in target_columns.items()
            }
    return result


def map_pages2k_climate_locations(
    manifest: dict[str, Any],
    main_manifest: dict[str, Any],
) -> tuple[dict[str, str], list[dict[str, Any]], dict[str, Any]]:
    site_to_location: dict[str, str] = {}
    new_locations: dict[str, dict[str, Any]] = {}
    mapping_audit: dict[str, Any] = {}
    main_locations = main_manifest.get("locations", {})

    for site_id, record in manifest["records"].items():
        metadata = record["metadata"]
        latitude = _number(metadata.get("Northernmost_Latitude"))
        longitude = _number(metadata.get("Easternmost_Longitude"))
        if latitude is None or longitude is None:
            raise ValueError(f"PAGES2k site {site_id} has no usable coordinates")

        raw_comparison = record.get("raw_rwl_comparison", {})
        raw_metadata = raw_comparison.get("metadata", {})
        pages_elevation = _number(metadata.get("Elevation"))
        raw_elevation = _number(raw_metadata.get("elevation_m"))
        elevation_difference = (
            pages_elevation - raw_elevation
            if pages_elevation is not None and raw_elevation is not None else None
        )
        elevation_match = (
            elevation_difference is not None and abs(elevation_difference) <= 300
        )

        if site_id in PICEA_REUSE_IDS and site_id in main_locations and elevation_match:
            main_location = main_locations[site_id]
            grid_lat = _number(main_location.get("grid_latitude"))
            grid_lon = _number(main_location.get("grid_longitude"))
            distance = (
                haversine_km(latitude, longitude, grid_lat, grid_lon)
                if grid_lat is not None and grid_lon is not None else None
            )
            if distance is not None and distance <= 20:
                site_to_location[site_id] = site_id
                mapping_audit[site_id] = {
                    "climate_location_id": site_id,
                    "mapping": "reused raw-RWL experiment ERA5 grid target",
                    "distance_proxy_coordinate_to_grid_km": distance,
                    "elevation_difference_pages2k_minus_raw_m": elevation_difference,
                    "elevation_downscaling": "reused only because source elevations agree within 300 m",
                }
                continue

        location_id = f"PAGES2K_{latitude:.2f}_{longitude:.2f}"
        site_to_location[site_id] = location_id
        new_locations[location_id] = {
            "id": location_id,
            "lat": latitude,
            "lon": longitude,
            "elevation_m": None,
        }
        mapping_audit[site_id] = {
            "climate_location_id": location_id,
            "mapping": "new ERA5 native-grid query; no elevation downscaling",
            "elevation_difference_pages2k_minus_raw_m": elevation_difference,
            "elevation_metadata_match": elevation_match,
            "raw_rwl_metadata_conflicts": raw_comparison.get("conflicts", []),
            "elevation_downscaling": "disabled; source elevations missing or conflict",
        }

    return site_to_location, list(new_locations.values()), mapping_audit


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output_dir = Path(args.output_dir).resolve()
    reference_dir = output_dir / "pages2k_reference"

    pages2k_manifest_path = reference_dir / "pages2k_manifest.json"
    chronology_path = reference_dir / "pages2k_chronologies.csv"
    main_results_path = output_dir / "calibration_results.json"
    main_targets_path = output_dir / "seasonal_climate_targets.csv"
    for path in (pages2k_manifest_path, chronology_path, main_results_path, main_targets_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required Phase-3 input is missing: {path}")

    pages2k_manifest = json.loads(pages2k_manifest_path.read_text(encoding="utf-8"))
    main_results = json.loads(main_results_path.read_text(encoding="utf-8"))
    series = load_pages2k_chronologies(chronology_path)
    main_targets = load_main_era5_targets(main_targets_path)
    site_to_location, new_locations, mapping_audit = map_pages2k_climate_locations(
        pages2k_manifest, main_results["source_manifest"]
    )

    new_climate_manifest: dict[str, Any] = {
        "models": {},
        "locations": {},
        "note": "New PAGES2k sites queried using ERA5 only; no proxy elevation correction.",
    }
    new_seasonal: dict[str, dict[int, dict[str, float | None]]] = {}
    if new_locations:
        climate, new_climate_manifest = fetch_reanalysis(
            new_locations,
            output_dir / "raw" / "pages2k_era5",
            models_to_fetch={"era5": "temperature_2m_mean,precipitation_sum"},
        )
        for location in new_locations:
            new_seasonal[location["id"]] = seasonal_targets(
                climate["era5"][location["id"]], START_YEAR, VALIDATION_END
            )

    combined_targets = dict(main_targets)
    combined_targets.update(new_seasonal)

    models: list[dict[str, Any]] = []
    chronology_rows: list[dict[str, Any]] = []
    for site_id, proxy in sorted(series.items()):
        record = pages2k_manifest["records"][site_id]
        metadata = record["metadata"]
        variable_meta = record["variable_metadata"]
        seasonality = variable_meta.get("seasonality") or "unknown"
        location_id = site_to_location[site_id]
        targets = combined_targets.get(location_id, {})
        for year, value in sorted(proxy.items()):
            chronology_rows.append({
                "proxy_id": site_id,
                "year_CE": year,
                "proxy_value": value,
                "seasonality": seasonality,
                "climate_location_id": location_id,
            })

        for climate_variable in ("temperature", "precipitation"):
            candidates = candidate_labels_for_seasonality(seasonality, climate_variable)
            model = fit_and_validate(
                site_id,
                proxy,
                targets,
                candidates,
                "PAGES2k v2.0.0 standardized tree-ring growth index / ERA5",
                VALIDATION_END,
            )
            model.update({
                "proxy_source": "PAGES2k temperature database v2.0.0",
                "proxy_variable": metadata.get("proxy_variable"),
                "proxy_seasonality": seasonality,
                "proxy_interp_direction": (
                    record.get("lipd_metadata", {}).get("climate_interpretation", {}).get("interpDirection")
                ),
                "proxy_preprocessing_status": (
                    "Published standardized trsgi series; LiPD metadata does not expose a reproducible "
                    "full-record detrending/standardization recipe. Holdout is independent for ERA5 "
                    "target fitting/selection, but not a strict blind reconstruction of proxy preprocessing."
                ),
                "source_doi": metadata.get("DOI"),
                "source_investigators": metadata.get("Investigators"),
                "source_publication_title": metadata.get("Published_Title"),
                "pages2k_elevation_m_unverified": _number(metadata.get("Elevation")),
                "raw_rwl_metadata_comparison": record.get("raw_rwl_comparison"),
                "climate_location_id": location_id,
                "climate_variable": climate_variable,
                "climate_source": "ERA5 0.25-degree native grid; proxy elevation downscaling disabled",
                "candidate_targets": candidates,
            })
            models.append(model)

    summary_rows = []
    for model in models:
        coefficients = model.get("coefficients") or {}
        metrics = model.get("validation_metrics") or {}
        blocked_cv = model.get("blocked_cv") or {}
        summary_rows.append({
            "site_id": model["site_id"],
            "proxy_source": model.get("proxy_source"),
            "proxy_seasonality": model.get("proxy_seasonality"),
            "climate_variable": model.get("climate_variable"),
            "selected_target": model.get("selected_target"),
            "status": model["status"],
            "n_train": model.get("n_train"),
            "n_validation": model.get("n_validation"),
            "slope": coefficients.get("slope"),
            "slope_ci95_low": coefficients.get("slope_ci95_low"),
            "slope_ci95_high": coefficients.get("slope_ci95_high"),
            "r": metrics.get("correlation_r"),
            "rmse": metrics.get("rmse"),
            "mae": metrics.get("mae"),
            "bias": metrics.get("bias_prediction_minus_observed"),
            "ce": metrics.get("ce"),
            "re": metrics.get("re"),
            "skill_vs_climatology": metrics.get("skill_vs_climatology"),
            "blocked_cv_skill": blocked_cv.get("skill_vs_climatology"),
        })

    output = {
        "schema_version": "1.0.0",
        "experiment": "phase3_pages2k_kyrgyz_proxy_instrumental_calibration",
        "calibration_period": [START_YEAR, CALIBRATION_END],
        "primary_validation_period": [CALIBRATION_END + 1, VALIDATION_END],
        "proxy_record_count": len(series),
        "model_count": len(models),
        "provisional_holdout_skill_models": [
            model for model in models if model["status"] == "PROVISIONAL_HOLDOUT_SKILL"
        ],
        "scientifically_validated_models": [],
        "scientifically_validated_model_count": 0,
        "weak_non_robust_models": [
            model for model in models if model["status"] == "WEAK_HOLDOUT_SIGNAL_NOT_ROBUST"
        ],
        "source_manifest": {
            "pages2k": pages2k_manifest,
            "raw_rwl_experiment_source_manifest": main_results["source_manifest"],
            "new_era5_download": new_climate_manifest,
            "climate_location_mapping": mapping_audit,
        },
        "station_reanalysis_check": main_results.get("station_reanalysis_check", {}),
        "method": {
            "proxy": "Published PAGES2k v2.0.0 standardized tree-ring growth index (trsgi), cross-checked against the LiPD CSV.",
            "proxy_preprocessing": "LiPD metadata records proxy interpretation and QC notes but does not expose a reproducible full-record detrending/standardization recipe; PAGES2k fits are a secondary published-index benchmark, not a strict blind proxy-preprocessing test.",
            "proxy_sources_are_kept_separate": "PAGES2k series are not merged with same-code raw NOAA RWL files.",
            "seasonality": "Candidate climate windows are constrained by PAGES2k annual/summer seasonality metadata.",
            "climate": "ERA5 daily temperature and precipitation; annual and seasonal aggregates.",
            "proxy_elevation": "No PAGES2k elevation downscaling because several metadata values conflict with raw-RWL metadata.",
            "calibration": "OLS fit only on 1959-1980; target-window selection uses blocked CV within calibration period.",
            "validation": "1981-2005 chronological holdout; series ending 1995 contribute 15 validation years.",
            "acceptance": {
                "blocked_cv_skill_vs_climatology_min": 0.05,
                "holdout_skill_vs_climatology_min": 0.05,
                "ce_must_be_positive": True,
                "re_must_be_positive": True,
                "slope_95_percent_ci_must_exclude_zero": True,
                "minimum_validation_years": 15,
            },
            "limitations": [
                "ERA5 grid anomalies are regional climate targets, not site-local station observations.",
                "PAGES2k and raw-RWL elevation conflicts remain unresolved and are not silently reconciled.",
                "A provisional holdout result is not a validated millennial transfer function.",
                "δ18O/δ13C speleothem proxies are outside this tree-ring experiment because no modern cave monitoring overlap is registered.",
            ],
        },
    }
    (output_dir / "pages2k_calibration_results.json").write_text(
        json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    write_csv(output_dir / "pages2k_calibration_summary.csv", summary_rows)
    write_csv(output_dir / "pages2k_chronology_used.csv", chronology_rows)

    # Export annual paired proxy/target inputs for independent Phase-4 back-tests.
    backtest_rows = []
    main_locations = main_results["source_manifest"].get("locations", {})
    new_locations_manifest = new_climate_manifest.get("locations", {})
    for site_id, proxy in sorted(series.items()):
        location_id = site_to_location[site_id]
        location = new_locations_manifest.get(location_id) or main_locations.get(location_id) or {}
        for year, value in sorted(proxy.items()):
            target_row = combined_targets.get(location_id, {}).get(year, {})
            backtest_rows.append({
                "proxy_id": site_id,
                "year_CE": year,
                "proxy_value": value,
                "climate_location_id": location_id,
                "climate_grid_latitude": location.get("grid_latitude"),
                "climate_grid_longitude": location.get("grid_longitude"),
                **{f"era5_{key}": target_value for key, target_value in target_row.items()},
            })
    write_csv(output_dir / "pages2k_backtest_inputs.csv", backtest_rows)
    print(
        f"PAGES2k calibration complete: {len(series)} proxy records, {len(models)} models, "
        f"{len(output['provisional_holdout_skill_models'])} provisional models, "
        f"{len(output['weak_non_robust_models'])} weak non-robust models.",
        flush=True,
    )
    for row in summary_rows:
        print(
            "PAGES2K_MODEL "
            f"{row['site_id']} {row['climate_variable']} "
            f"status={row['status']} target={row['selected_target']} "
            f"n={row['n_validation']} CE={row['ce']} "
            f"CVskill={row['blocked_cv_skill']}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
