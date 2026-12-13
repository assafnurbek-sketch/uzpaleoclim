#!/usr/bin/env python3
"""Compute descriptive DEM metrics only for reviewed, period-specific oasis polygons.

Optional dependency: rasterio. Input polygon is GeoJSON in EPSG:4326 unless
--geometry-crs is supplied. The polygon metadata JSON must pass the registry's
review gate; this script never invents or accepts candidate boundaries.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_REVIEW_FIELDS = {
    "region_id", "geometry", "crs", "source_map_id", "source_reference",
    "map_scale", "georeferencing_control_points", "georeferencing_rmse",
    "digitisation_method", "digitised_by", "reviewer", "positional_uncertainty_m",
    "valid_period_start", "valid_period_end", "geometry_sha256", "licence",
    "review_status",
}


def load_geometry(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("type") == "Feature":
        feature = payload
    elif payload.get("type") == "FeatureCollection" and payload.get("features"):
        if len(payload["features"]) != 1:
            raise ValueError("Provide exactly one reviewed polygon feature per run.")
        feature = payload["features"][0]
    else:
        raise ValueError("Input must be a GeoJSON Feature or single-feature FeatureCollection.")
    if not feature.get("geometry") or feature["geometry"].get("type") not in {"Polygon", "MultiPolygon"}:
        raise ValueError("Reviewed feature must contain a Polygon or MultiPolygon geometry.")
    return feature


def validate_review(metadata: dict[str, Any], geometry: dict[str, Any]) -> None:
    missing = REQUIRED_REVIEW_FIELDS - set(metadata)
    if missing:
        raise ValueError("Geometry review metadata missing: " + ", ".join(sorted(missing)))
    if metadata.get("review_status") != "reviewed_period_specific":
        raise ValueError("DEM metrics blocked: geometry is not reviewed_period_specific.")
    if metadata["geometry"] != geometry:
        raise ValueError("Geometry in review metadata does not match the supplied GeoJSON feature.")
    if metadata["valid_period_start"] > metadata["valid_period_end"]:
        raise ValueError("Geometry validity period is reversed.")
    if metadata["geometry_sha256"] != hashlib.sha256(
        json.dumps(geometry, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest():
        raise ValueError("Geometry checksum does not match reviewed metadata.")


def compute_metrics(
    geometry: dict[str, Any], geometry_crs: str, dem_path: Path,
    metadata: dict[str, Any], output_path: Path,
) -> dict[str, Any]:
    try:
        import numpy as np
        import rasterio
        from rasterio.mask import mask
        from rasterio.warp import transform_geom
    except ImportError as exc:  # pragma: no cover - exercised without optional GIS extras
        raise RuntimeError(
            "DEM metrics require optional dependencies 'rasterio' and 'numpy'."
        ) from exc

    with rasterio.open(dem_path) as dataset:
        if dataset.crs is None or not dataset.crs.is_projected:
            raise ValueError("DEM must use a projected CRS with metre units.")
        if "met" not in str(dataset.crs.linear_units).lower():
            raise ValueError("DEM projected CRS units must be metres.")
        if abs(dataset.transform.b) > 1e-12 or abs(dataset.transform.d) > 1e-12:
            raise ValueError("Rotated/sheared DEM grids are not supported; warp to a north-up grid.")
        projected_geometry = transform_geom(
            geometry_crs, dataset.crs, geometry, precision=8
        )
        image, transform = mask(dataset, [projected_geometry], crop=True, filled=False)
        from rasterio.features import geometry_mask
        polygon_pixels = geometry_mask(
            [projected_geometry], out_shape=image.shape[-2:],
            transform=transform, invert=True, all_touched=False,
        )
        polygon_pixel_count = int(polygon_pixels.sum())
        values = np.ma.asarray(image[0], dtype="float64")
        valid = ~np.ma.getmaskarray(values)
        data = values.filled(np.nan)
        valid_count = int(valid.sum())
        if valid_count == 0:
            raise ValueError("Reviewed polygon contains no valid DEM pixels.")
        valid_values = data[valid]
        pixel_area = abs(transform.a * transform.e)
        coverage = valid_count * pixel_area
        # Nodata neighbours are excluded from slope summaries to avoid edge artefacts.
        filled = np.where(valid, data, float(np.median(valid_values)))
        dz_dy, dz_dx = np.gradient(filled, abs(transform.e), abs(transform.a))
        slope = np.degrees(np.arctan(np.hypot(dz_dx, dz_dy)))
        slope_valid = valid.copy()
        slope_valid[0, :] = False
        slope_valid[-1, :] = False
        slope_valid[:, 0] = False
        slope_valid[:, -1] = False
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            slope_valid &= np.roll(valid, (dy, dx), axis=(0, 1))
        slope_values = slope[slope_valid]
        metrics = {
            "valid_pixel_count": valid_count,
            "pixel_area_m2": pixel_area,
            "valid_pixel_area_km2": coverage / 1_000_000,
            "coverage_fraction": (
                valid_count / polygon_pixel_count if polygon_pixel_count else None
            ),
            "elevation_mean_m": float(np.mean(valid_values)),
            "elevation_median_m": float(np.median(valid_values)),
            "elevation_min_m": float(np.min(valid_values)),
            "elevation_max_m": float(np.max(valid_values)),
            "elevation_std_m": float(np.std(valid_values, ddof=0)),
            "slope_mean_deg": float(np.mean(slope_values)) if slope_values.size else None,
            "slope_median_deg": float(np.median(slope_values)) if slope_values.size else None,
            "slope_valid_pixel_count": int(slope_values.size),
        }
        result = {
            "schema_version": "1.0.0",
            "region_id": metadata["region_id"],
            "period": {
                "start": metadata["valid_period_start"],
                "end": metadata["valid_period_end"],
            },
            "geometry_source_id": metadata["source_map_id"],
            "geometry_crs_at_review": metadata["crs"],
            "geometry_map_scale": metadata["map_scale"],
            "geometry_licence": metadata["licence"],
            "geometry_source_reference": metadata["source_reference"],
            "geometry_review_status": metadata["review_status"],
            "geometry_georeferencing_rmse": metadata["georeferencing_rmse"],
            "geometry_positional_uncertainty_m": metadata["positional_uncertainty_m"],
            "dem_source": str(dem_path),
            "dem_crs": dataset.crs.to_string(),
            "pixel_size_m": [abs(transform.a), abs(transform.e)],
            "metrics": metrics,
            "uncertainty": {
                "status": "not_quantified_by_this_script",
                "required_components": [
                    "DEM_vertical_accuracy", "boundary_positional_uncertainty",
                    "map_scale_and_georeferencing_error", "pixel_resolution",
                ],
            },
            "processing": {
                "method": "rasterio_mask_numpy_zonal_statistics_and_dem_gradient_slope",
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "software": f"rasterio {rasterio.__version__}; numpy {np.__version__}",
            },
            "scientific_status": "descriptive_modern_dem_baseline_not_ancient_climate_or_palaeorelief",
            "limitations": [
                "Area is valid DEM pixel area, not exact vector polygon area.",
                "Slope is a local DEM-gradient estimate and is sensitive to DEM resolution and nodata edges.",
                "No palaeogeomorphic reconstruction or ancient climate inference is performed.",
                "Boundary uncertainty is reported but not propagated into the metrics.",
            ],
        }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", type=Path, required=True, help="Reviewed GeoJSON Feature")
    parser.add_argument("--geometry-crs", default="EPSG:4326")
    parser.add_argument("--metadata", type=Path, required=True, help="Reviewed geometry metadata JSON")
    parser.add_argument("--dem", type=Path, required=True, help="Documented projected DEM GeoTIFF")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    feature = load_geometry(args.geometry)
    metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
    validate_review(metadata, feature["geometry"])
    result = compute_metrics(feature["geometry"], args.geometry_crs, args.dem, metadata, args.output)
    print(
        f"{result['region_id']}: {result['metrics']['valid_pixel_count']} valid DEM pixels; "
        "descriptive modern-terrain metrics only."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
