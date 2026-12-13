#!/usr/bin/env python3
"""Georeference a historical map scan from reviewed GCPs using GDAL.

The script computes affine-fit and independent check-point residuals, then
creates a warped GeoTIFF. It always marks the result as under review; it never
promotes a map or digitised oasis boundary to scientifically accepted status.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any


def load_points(payload: dict[str, Any], key: str, minimum: int) -> list[dict[str, float]]:
    points = payload.get(key, [])
    if len(points) < minimum:
        raise ValueError(f"{key} must contain at least {minimum} points.")
    required = {"pixel", "line", "x", "y"}
    for index, point in enumerate(points):
        if not required.issubset(point):
            raise ValueError(f"{key}[{index}] must contain pixel, line, x and y.")
        if not all(
            isinstance(point[field], (int, float)) and math.isfinite(point[field])
            for field in required
        ):
            raise ValueError(f"{key}[{index}] coordinates must be finite numeric values.")
    return points


def validate_control_points(payload: dict[str, Any]) -> tuple[list[dict[str, float]], list[dict[str, float]]]:
    required = (
        "source_map_id", "map_date", "map_scale", "target_crs",
        "target_crs_units", "licence", "map_sheet_or_plate",
    )
    missing = [field for field in required if not payload.get(field)]
    if missing:
        raise ValueError("Map metadata missing: " + ", ".join(missing))
    if payload.get("target_crs_units") not in {"metre", "meter", "metres", "meters"}:
        raise ValueError("target_crs_units must identify projected metre units for RMSE reporting.")
    gcps = load_points(payload, "gcps", 3)
    checks = load_points(payload, "check_points", 2)
    pixel_locations = {(point["pixel"], point["line"]) for point in gcps}
    if len(pixel_locations) != len(gcps):
        raise ValueError("GCP pixel/line locations must be unique.")
    if any((point["pixel"], point["line"]) in pixel_locations for point in checks):
        raise ValueError("Independent check points must not be reused as GCPs.")
    return gcps, checks


def fit_affine(gcps: list[dict[str, float]], checks: list[dict[str, float]]) -> dict[str, Any]:
    try:
        import numpy as np
    except ImportError as exc:  # pragma: no cover - GIS environment only
        raise RuntimeError("Affine fitting requires optional dependency 'numpy'.") from exc
    design = np.array([[1.0, p["pixel"], p["line"]] for p in gcps], dtype=float)
    if np.linalg.matrix_rank(design) < 3:
        raise ValueError("GCPs are collinear or otherwise insufficient for an affine transform.")
    target_x = np.array([p["x"] for p in gcps], dtype=float)
    target_y = np.array([p["y"] for p in gcps], dtype=float)
    coeff_x, _, _, _ = np.linalg.lstsq(design, target_x, rcond=None)
    coeff_y, _, _, _ = np.linalg.lstsq(design, target_y, rcond=None)

    def residuals(points: list[dict[str, float]]) -> list[float]:
        rows = np.array([[1.0, p["pixel"], p["line"]] for p in points], dtype=float)
        predicted_x = rows @ coeff_x
        predicted_y = rows @ coeff_y
        return [
            math.hypot(float(p["x"] - x), float(p["y"] - y))
            for p, x, y in zip(points, predicted_x, predicted_y, strict=True)
        ]

    gcp_residuals = residuals(gcps)
    check_residuals = residuals(checks)
    return {
        "transform": {
            "x_coefficients": [float(value) for value in coeff_x],
            "y_coefficients": [float(value) for value in coeff_y],
            "model": "first_order_affine",
        },
        "gcp_residuals_m": gcp_residuals,
        "gcp_rmse_m": math.sqrt(sum(value * value for value in gcp_residuals) / len(gcp_residuals)),
        "check_point_residuals_m": check_residuals,
        "independent_check_rmse_m": math.sqrt(
            sum(value * value for value in check_residuals) / len(check_residuals)
        ),
    }


def run_gdal(
    source: Path, output: Path, metadata: dict[str, Any],
    gcps: list[dict[str, float]], work_dir: Path,
) -> dict[str, str]:
    for command in ("gdal_translate", "gdalwarp", "gdalinfo"):
        if shutil.which(command) is None:
            raise RuntimeError(f"Required GDAL executable not found: {command}")
    work_dir.mkdir(parents=True, exist_ok=True)
    vrt = work_dir / f"{source.stem}_gcps.vrt"
    translate = ["gdal_translate", "-of", "VRT", "-a_srs", metadata["target_crs"]]
    for point in gcps:
        translate.extend([
            "-gcp", str(point["pixel"]), str(point["line"]),
            str(point["x"]), str(point["y"]), "0",
        ])
    translate.extend([str(source), str(vrt)])
    warp = [
        "gdalwarp", "-order", "1", "-t_srs", metadata["target_crs"],
        "-r", "cubic", "-dstalpha", "-co", "COMPRESS=LZW",
        str(vrt), str(output),
    ]
    version = subprocess.run(
        ["gdalinfo", "--version"], check=True, capture_output=True, text=True
    ).stdout.strip()
    subprocess.run(translate, check=True, capture_output=True, text=True)
    subprocess.run(warp, check=True, capture_output=True, text=True)
    return {"gdal_version": version, "translate_command": " ".join(translate), "warp_command": " ".join(warp)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-scan", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    args = parser.parse_args()
    metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
    gcps, checks = validate_control_points(metadata)
    fit = fit_affine(gcps, checks)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    gdal = run_gdal(args.source_scan, args.output, metadata, gcps, args.work_dir)
    report = {
        "source_map_id": metadata["source_map_id"],
        "source_scan": str(args.source_scan),
        "source_scan_sha256": hashlib.sha256(args.source_scan.read_bytes()).hexdigest(),
        "map_date": metadata["map_date"],
        "map_scale": metadata["map_scale"],
        "map_sheet_or_plate": metadata["map_sheet_or_plate"],
        "target_crs": metadata["target_crs"],
        "licence": metadata["licence"],
        "gcp_count": len(gcps),
        "independent_check_point_count": len(checks),
        **fit,
        "gdal": gdal,
        "output_geotiff": str(args.output),
        "review_status": "source_derived_under_review",
        "promotion_blocked": True,
        "limitations": [
            "First-order affine transformation only; inspect residual spatial distribution.",
            "Independent check points must be genuinely independent and spatially distributed.",
            "The output raster is not an oasis boundary; digitised feature semantics require separate review.",
            "The report does not automatically determine an acceptable RMSE threshold.",
            "Map date, publication date and date of depicted features may differ.",
        ],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"{metadata['source_map_id']}: GCP RMSE={fit['gcp_rmse_m']:.3f} m; "
        f"independent check RMSE={fit['independent_check_rmse_m']:.3f} m; "
        "review status remains under review."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
