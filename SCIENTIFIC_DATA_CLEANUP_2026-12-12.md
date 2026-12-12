# Confirmed synthetic site-data cleanup — 2026-12-12

## Scope and rule

This cleanup removes repository files that are demonstrably synthetic, mislabeled synthetic payloads, or empty coordinate-specific placeholders. A missing provenance sidecar alone is **not** treated as proof that a data file is synthetic. Files with uncertain origin are retained but must not be used as verified evidence until their source and checksum are documented.

## Removed files

| Class | Count | Evidence |
|---|---:|---|
| `.cache_era5/*.json` | 2 | Explicit `source: fallback_cache_429`; four seasonal constants and default river discharge |
| `data/era5_safe_daily_*.json` | 215 | 912 monthly mid-month records (not daily observations), with only four recurring seasonal values per variable |
| `data/era5_local_seasonal_*.json` | 12 | Repeated seasonal templates, not a daily archive; no valid cache provenance |
| `data/era5_local_master_*.json` | 3 | 912 monthly timestamps and four recurring values across 1950–2025 |
| `data/era5_master_*.csv` | 219 | 38-byte header-only files with no measurements |
| `data/external_sources/glofas_*.json` | 209 | Files contained climate variables and repeated seasonal values, not river-discharge variables; these were mislabeled as GloFAS |
| Legacy SoilGrids files | 3 | Two coordinate files shared one hard-coded regional serozem profile; `soil_cache.json` contained 17 `AutoFallback_GeoModel` records marked as fallbacks |
| **Total** | **663** | |

## Code changes

The synthetic offline HTTP response generators were removed from:

- `multi_proxy_paleo_engine.py`
- `paleo_feels_like_system.py`
- `site_paleo_analyzer.py`
- `soil_self_healing.py`

The unused elevation-to-soil fallback and the `UZPALEO_ENABLE_SYNTHETIC_OFFLINE` synthetic-response mode were also removed. These helpers now forward requests to `urllib.request.urlopen`; caller-supplied unverified TLS contexts are discarded so Python's default certificate verification remains active.

The real archive-fetch routines remain in place. Deleted ERA5 caches must be re-fetched from the provider and re-created with provenance metadata before being accepted.

## Retained, but not verified

- 16 GloFAS-shaped files remain. Each has 14,976 daily discharge entries for 1984-01-01 through 2024-12-31 and matching units, but none has a provenance sidecar. They are **not verified** and the current GloFAS loader must continue to reject them until a real source URL, product/version, retrieval time, coordinates, coverage, and SHA-256 are recorded.
- The 17 `data/era5_seasonal_*.json` summary files and six non-empty `data/era5_master_*.csv` files remain. Their source metadata is incomplete and their synthetic origin was not established by this audit.
- Variable annual `era5_feels_*.csv` and `era5_agro_*.csv` files remain because their values vary year by year; their provenance is still incomplete.
- Archaeological site registries, raw proxy datasets, and site-coordinate files were not deleted.
- Existing files under `results/` remain as legacy derived outputs. Their exact input lineage cannot be reconstructed from the repository alone, so they are not certified scientific results and should be regenerated after verified source datasets are restored.

## Scientific-use restriction

No ancient-period climate or hydrological claim should be based on the deleted templates or on the retained, unverified caches/reports. Modern ERA5/GloFAS coverage is not direct evidence for antiquity; any reconstruction requires a documented proxy calibration, chronology, and uncertainty model.
