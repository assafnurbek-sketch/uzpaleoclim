# UzPaC data-source and API remediation audit — 2026-12-12

## Scope

This audit covers the first five registered sites:

| Site | Coordinates |
|---|---:|
| Axsikent | 40.88, 71.45 |
| Qanqa | 40.87, 69.00 |
| Chilhujra | 39.75, 68.78 |
| Afrosiyob | 39.67, 66.99 |
| Poykent | 39.58, 64.01 |

No raw GloFAS or legacy annual climate cache was relabelled as verified.

## 1. GloFAS source trace

The repository contains daily-discharge-shaped JSON files for these sites, but the inspected files do not contain a source URL, product/version identifier, retrieval timestamp, or other source-level evidence. The repository had no corresponding `.provenance.json` sidecars in the audited external-source directory.

The loader in `integrate_all_external_sources.py` now requires a sidecar with an HTTPS source URL, GloFAS product, version, retrieval timestamp, coordinates, units, temporal coverage, and a matching SHA-256. It also checks the JSON payload's units, coordinates, date/discharge array lengths, and coverage. The five existing JSON files therefore remain unverified and are not accepted as GloFAS observations. Filename aliases (for example, site-name files instead of coordinate-named files) do not establish origin.

**Disposition:** retain the files unchanged; do not generate provenance sidecars from filenames or JSON shape. Obtain the original download URL/request, product and version, retrieval date, coordinates/grid-cell metadata, units, and licensing/source record before promoting any file to verified GloFAS input.

## 2. Annual climate cache and source correction

The five legacy `era5_master_*.csv` files have no master-cache provenance sidecars. Four contain annual rows, while Poykent's file contains only a header. Their values and 1950–2025-looking year span do not independently prove their upstream source.

The acquisition code uses the Open-Meteo Historical Weather API. Its prior request did not pin a reanalysis model, so a file named `era5_master` could not by itself establish that the values came from a specific ERA5 product. The required daily variables include mean apparent temperature and reference ET0; Open-Meteo documents these variables for ERA5-Seamless. The revised request pins `models=era5_seamless` and labels the source accurately as **Open-Meteo Archive API / ERA5-Seamless**, rather than implying a direct Copernicus download.

The revised cache writer records provider, model, exact request URL, coordinates, temporal coverage, aggregation method, retrieval timestamp, and SHA-256 hashes for both the daily JSON cache and annual CSV. The loaders accept a cache only when all identifying metadata match and the corresponding file hash verifies. Missing, stale, malformed, or hash-mismatched sidecars cause the old annual cache to be rebuilt from a validated daily response; an empty Poykent CSV is not accepted as data.

**Important distinction:** ERA5-Seamless is a documented combined product, not identical to the standalone ERA5 dataset. If the scientific design requires standalone ERA5 rather than ERA5-Seamless, the variable set and baseline definition must be redesigned before the data are used.

## 3. Backend API errors

`/api/run_all` and `/api/compare` now return structured JSON on both success and failure. Invalid year ranges return HTTP 400; unavailable verified scientific inputs return HTTP 503; unexpected analysis failures return HTTP 500 with a non-sensitive message and a server-log diagnostic. This prevents an unhandled Python exception from leaving the frontend with an empty response body.

## 4. Frontend response handling

The analysis and comparison actions now check the response content type, HTTP status, JSON validity, and structured API error payload before attempting to render results. A proxy-generated HTML/empty 502 response is surfaced as a readable HTTP/response error rather than an uncaught `Unexpected end of JSON input`.

## 5. Regression tests

Added `tests/test_scientific_data_cache_validation.py` covering:
- valid ERA5-Seamless cache metadata and SHA-256 verification;
- rejection of coordinate mismatch, hash mismatch, missing sidecar, and wrong model;
- rejection of GloFAS JSON without a provenance sidecar;
- JSON error response structure and HTTP 400/503 status mapping.

## Remaining scientific blockers

- The GloFAS source of the five existing site files remains unverified. The analysis pipeline should continue to stop until authentic source records and validated cache files are available.
- The legacy annual CSVs are not retroactively certified. They will only be replaced by newly fetched ERA5-Seamless data when the application successfully obtains a daily archive response and writes a matching cache sidecar.
- No live Render runtime traceback was available during this source-level remediation. The new JSON diagnostics should make future failures inspectable, but do not prove that the hosted deployment has picked up this branch.

## Release status

Changes are isolated on `fix/api-errors-era5-provenance-audit`. No merge to `main`, no production deployment, and no fabricated GloFAS provenance records were performed.
