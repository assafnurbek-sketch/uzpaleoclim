# Historical map review and geographic metric workflow

## Evidence now located

The curated lead register in `data/oasis_historical_map_catalog.json` records discovery leads from the Central Asian Water Information portal, East View Geospatial, the Museum of Atlases, the University of Texas map collection and the Central Asian Archaeological Landscapes database. It includes:
- 1851 Aral Sea/Khiva map; 1873 Khiva Khanate map; 1878 Amu-Darya upper-reaches map;
- 1914 Turkestan provinces map;
- 1925 Golodnaya Steppe map;
- 1928 Fergana irrigation map;
- Soviet topographic series (1:1,000,000 to 1:50,000, 1956–1994);
- Uzbek SSR Atlas (1982–1985) and Uzbekistan National Atlas (2020);
- CAAL archaeological landscape and archival metadata viewer.

These are catalogue-level leads, not verified map assets. In particular, a political map is not an irrigated-oasis boundary; a twentieth-century irrigation map is not a medieval irrigation network; and the 1878 Amu-Darya upper-reaches title must be checked for coverage of the lower delta. The record's scan, plate/sheet number, scale, legend, coordinate graticule, datum, licence and actual spatial extent must be inspected before georeferencing.

## Georeferencing protocol

1. Preserve the original scan, record its SHA-256 checksum, catalogue URL, holding institution, call number/sheet/plate, publication date, map date, scale, legend, projection/datum and licence.
2. Identify stable control points distributed across the map, avoiding points likely to have moved (river bends, shorelines, canal junctions, settlement edges). Prefer graticule intersections and stable surveyed monuments where present.
3. Record each control point's source pixel coordinate and target coordinate, reference source, and uncertainty. Use an appropriate projected CRS for the mapped region and period.
4. Compare first-order affine, projective and higher-order transformations only where justified by the map's construction and scan distortion. Do not select a high-order transform solely to minimise residuals.
5. Report control-point count and spatial distribution, independent check points, residuals/RMSE, transformation, resampling, pixel size and estimated positional uncertainty. Retain the unwarped original and transformation parameters.
6. Digitise only features whose semantics are explicit in the map legend. Store political limits, cultivated land, canal networks, river courses, floodplains and archaeological distributions as different feature classes.
7. Give every geometry a validity interval and evidence class. A map's publication date is not automatically the date of every feature it depicts.
8. Require an independent reviewer before a geometry becomes `reviewed_period_specific`.

## Reproducible map georeferencing

`scripts/georeference_historical_map.py` runs an affine first-order georeferencing workflow with GDAL. Supply a preserved source scan and a metadata JSON containing map identity/date/scale/sheet, target projected CRS, licence, at least three non-collinear GCPs and at least two independent check points. The metadata must declare `target_crs_units: "metre"` (or an equivalent metre spelling), because RMSE is reported in metres. Each point has `pixel`, `line`, `x` and `y` coordinates. The script calculates GCP fit RMSE and independent check-point RMSE, writes a georeferenced GeoTIFF and a provenance report, and always leaves `review_status=source_derived_under_review`.

Example:

```bash
python scripts/georeference_historical_map.py \
  --source-scan sources/maps/1914_turkestan_sheet.tif \
  --metadata sources/maps/1914_turkestan_sheet.gcp.json \
  --output working/georeferenced/1914_turkestan_sheet.tif \
  --report working/reports/1914_turkestan_sheet.georef.json \
  --work-dir working/gdal
```

This requires GDAL command-line tools (`gdal_translate`, `gdalwarp`, `gdalinfo`) and NumPy. The script intentionally does not choose an acceptable RMSE threshold or approve the output. Inspect residual spatial patterns, control/check point distribution, transformation suitability, scan distortion, map semantics and uncertainty before review. It uses a first-order affine transform; maps with substantial paper/scan distortion may require a separately justified transformation and independent review.

## Geographic measurements

`data/oasis_geographic_metrics_spec.json` defines the metric contract. `scripts/metrics_oasis_dem.py` computes descriptive elevation and slope statistics from a projected, metre-based DEM, but only after the input polygon passes the period-specific review gate and geometry checksum check.

Example (requires rasterio and a reviewed GeoJSON + metadata sidecar):

```bash
python scripts/metrics_oasis_dem.py \
  --geometry reviewed/fergana_valley.geojson \
  --metadata reviewed/fergana_valley.metadata.json \
  --geometry-crs EPSG:4326 \
  --dem data/dem/fergana_dem_projected.tif \
  --output results/geography/fergana_dem_metrics.json
```

The current script reports valid-pixel area, elevation mean/median/min/max/standard deviation and slope mean/median. It does not claim uncertainty propagation, palaeorelief reconstruction, ancient climate, hydrology metrics or soil metrics. Those require separate, dated and documented source layers. The valid-pixel area is not an exact vector area.

## Next data acquisition sequence

- Acquire and inspect historical map scans from the lead register; prioritise maps with graticules, scale bars, explicit canal/irrigated-area legends and clear temporal semantics.
- Retrieve CAAL site records and source metadata with location confidence and chronology.
- Obtain modern DEM and hydrology layers as baseline covariates, keeping them distinct from historical/palaeochannel evidence.
- Build separate dated hydrography, soil, climate and palaeobotanical layers with source IDs and uncertainty.
- Calculate region-specific statistics only for reviewed geometry and explicit periods; never use administrative boundaries as oasis polygons by default.
