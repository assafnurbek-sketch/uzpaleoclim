# Stage III, work items 1–47: DEM acquisition and exploratory GIS engine

## Actual results (17 December 2026)

This branch is **staging only**. All canonical coordinates, archaeology passport
data, station selections, weather downloads, release gates, main and Render
remain untouched. PR #144 is not assumed merged.

Public Copernicus GLO-30 and GLO-90 AWS GeoTIFFs were actually retrieved and opened
with GDAL. Axsikent canonical point (40.88 N, 71.45 E) was sampled in one tile at
each resolution. Seven 90 m study-envelope sample tiles (one for each named
area) were retrieved. There are eight distinct verified original GeoTIFFs total.
No claim of complete country coverage.

| Metric at original point | 30 m | 90 m |
|---|---:|---:|
| Closest native pixel (m EGM2008) | 384.1996 | 382.5443 |
| Bilinear resampled UTM elevation (m EGM2008) | 383.8094 | 382.4944 |
| Local slope (degrees) | 4.5023 | 1.3925 |
| TPI, 300 m radius (m) | 1.5884 | 0.2394 |
| Riley TRI, 3×3 (m) | 6.8037 | 5.5920 |

Not independent validation: GLO-30 and GLO-90 share a source family; their
difference indicates scale/resampling sensitivity. Current DSM does not
represent past terrain or surveyed site elevation. Aspect is clockwise from
grid north; convergence is documented. Real rasters and SHA-256 metadata are
available through the workflow artifact when the run has succeeded; original
full rasters are not committed into Git. Pilot CSV/JSON and manifests are
committed as actual observed-source-derived results, not synthetic values.

## Coverage planning and storage

Regional plan 912 one-degree tiles (3 arcsecond latitude), 30 m plan 231 tiles
(1 arcsecond latitude). Regions are conservative rectangular **study
envelopes**, not country polygons. The 30 m envelope includes all 220 canonical
coordinates with a conservative 30 km rectangular margin. All overlaps are
deduplicated per product. Longitude spacing changes with latitude; nominal
30/90 m are not exact metric grids. Separate VRTs use a regular geographic
angular grid; no claim of native 30 m spacing everywhere. For metric analysis
a local UTM window is resampled at the specified nominal cell size.

The full regional/lower-resolution mosaic and full local mosaic are not
downloaded. Process bounded batches, retain original files plus JSON sidecars
in an external cache, then run mosaic mode. Missing tiles explicitly remain
missing. Partial VRTs are called available, not complete. A 12 GiB cache ceiling
is enforced and may require splitting the plan across storage volumes.
Do not place data archives in Git or Render. The workflow retains artifacts
for 30 days: download them before expiry and combine cache directories by
verified tile ID. No persistent cross-run GitHub cache is promised. Manual
workflow_dispatch is available only after workflow is present on the default
branch; the PR pilot can run before merge.

## Reproduce

On Debian/Ubuntu, install curl, GDAL CLI, python3-gdal, python3-numpy,
python3-scipy. Use /usr/bin/python3 to match the system GDAL package.

```sh
/usr/bin/python3 scripts/dem_acquire.py --out dem-output --mode plan
/usr/bin/python3 scripts/dem_acquire.py --out dem-output --cache dem-cache --mode pilot
/usr/bin/python3 scripts/dem_acquire.py --out dem-regional --cache dem-cache --mode regional-pilot
/usr/bin/python3 scripts/dem_acquire.py --out dem-batch-0 --cache dem-cache --mode batch --resolution 90 --start 0 --limit 20
/usr/bin/python3 scripts/dem_acquire.py --out dem-mosaic --cache dem-cache --mode mosaic --resolution 90 --budget-seconds 14400
/usr/bin/python3 scripts/dem_features.py --raster dem-cache/Copernicus_DSM_COG_10_N40_00_E071_00_DEM.tif --manifest dem-cache/Copernicus_DSM_COG_10_N40_00_E071_00_DEM.json --lat 40.88 --lon 71.45 --out dem-output/pilot-30
/usr/bin/python3 -m unittest discover -s tests -p test_dem_phase3.py -v
```

Actual GRASS geomorphons adapter (optional, GRASS not installed in the local
environment, not executed or claimed as valid). It invokes the original
r.geomorphon module, not a TPI substitute:
```sh
/usr/bin/python3 scripts/dem_geomorphons.py --window dem-output/pilot-30/window.tif --out dem-output/pilot-30/geomorphons.tif
```

## Formula inventory and limitations

- Central differences on metric grid: slope = atan(hypot(gradient)); aspect is
  downslope azimuth grid north. Flat aspect missing. Laplacian curvature =
  second derivatives sum (m⁻¹), **not** profile/planform curvature.
- TPI = center minus disk-neighborhood mean (300 m, center excluded); relative
  relief = max–min in disk; roughness 3×3 range; Riley TRI = root sum of eight
  squared neighbor differences. Missing neighbors invalidate metrics.
  Hypsometry is window min/p10/median/p90/max, not hypsometric integral.
- Priority flood fills depressions locally but retains raw elevations; D8
  chooses descending receiver, flats routed via earlier priority-flood rank.
  D8 codes 0..7 = N, NE, E, SE, S, SW, W, NW; -1 outlet. Upstream area
  accumulates cell area; every downstream of edge-influenced cells is flagged.
  Boundary is open/truncated. Outlet ID is a raster index, **not** a HydroBASINS
  ID. No transfer from modern topography to historical river networks.
- TWI = ln((upstream area / grid width)/slope gradient), SPI = same specific
  area times gradient; zero slope -> missing (not fabricated epsilon).
  Channel threshold 100,000 m² is exploratory; channel distance is distance
  to modeled raster channel, not actual river distance. Raw HAND follows
  drainage receiver and retains negative values caused by conditioning, not
  clipped. Unknown drainage exits remain null. Net routed channel length per
  window area gives exploratory km/km². Floodplain indicators are HAND and
  slope only; no flood depth, probability or inundation model.
- Horizon rays: 24 sectors, 2.5 km, nearest grid cell, max elevation angle;
  approximate horizontal SVF = mean(cos²(max(0,horizon angle))). Limited radius
  and angular sampling underestimate distant obstruction. Direct solar energy
  is geometric extraterrestrial direct beam (constant 1361 W/m², no atmospheric
  attenuation or diffuse flux, representative winter/equinox/summer days,
  10-min bins), not actual surface radiation or historical climate. Sunshine
  duration is modeled geometric visibility; no cloud cover.
- Wind shelter/exposure: directional horizon angle and angular openness
  fraction; not wind speed. Cold-air screening: local negative TPI and filled
  depression depth; no actual temperature. Orographic screening: directional
  horizon profile; actual uplift/precipitation needs flow, humidity and weather.
  Terrain barrier: maximum horizon angle. These are exploratory descriptors,
  no production calibration or scientific promotion.
- Copernicus EGM2008 vs SRTM/AW3D30 EGM96: do not compare without transforming
  vertical datums with independently verified geoid grids. FABDEM is
  noncommercial share-alike; MERIT and HydroSHEDS have separate terms.
  Only Copernicus raw files actually acquired. Other source metadata reviewed,
  no automatic hidden fallback, no registration bypass.
- Geomorphons references: https://grass.osgeo.org/grass-stable/manuals/r.geomorphon.html
  and https://doi.org/10.1016/j.geomorph.2012.11.005.

## Remaining work

Full regional/local download and mosaics (tasks 16–17), actual geomorphons run
(task 26), river distance against official hydrography (task 35), independent
source/HAND/basin/solar comparisons and calibration, 220 sites and station
analysis in next work blocks. See task_status.csv for 47 explicit dispositions.
No values for unprocessed sites invented.

## Copernicus attribution

produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence
and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA;
all rights reserved.

produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence
and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA;
all rights reserved.
