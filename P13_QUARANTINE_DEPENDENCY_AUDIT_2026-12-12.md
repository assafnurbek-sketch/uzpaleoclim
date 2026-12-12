# PR #13 Cache Preservation and Deactivation — Dependency Audit

Date: 2026-12-12  
Repository: `assafnurbek-sketch/uzpaleoclim`  
Audit branch: `feature/p13-preserve-and-disable-caches-2026-12-12`  
Baseline: `main` at `47e5abd56948cc9c65a6506f6532159627a4a094`

## Scope

This is the next bounded task after creating the preservation branch: map the 663 PR #13 deletion candidates to the repository's active readers and define a reversible quarantine strategy. This commit is documentation only. No data files or runtime code are moved, renamed, disabled, or deleted.

The PR #13 deletion inventory is:
- 2 `.cache_era5/*.json`
- 215 `data/era5_safe_daily_*.json`
- 12 `data/era5_local_seasonal_*.json`
- 3 `data/era5_local_master_*.json`
- 219 `data/era5_master_*.csv`
- 209 `data/external_sources/glofas_*.json`
- 3 SoilGrids legacy files (`soil_cache.json` plus two coordinate-specific JSON files)

Total: 663 files.

## Dependency findings from inspected main-branch code

### ERA5 daily cache — 215 files

- Reader/writer: `paleo_master_cli.py::_pm_safe_era5_daily`.
- Expected path: `data/era5_safe_daily_{lat}_{lon}.json`.
- Acceptance requires a matching `.provenance.json` sidecar, Open-Meteo Archive API source, ERA5-Seamless model, exact request URL and coordinates, retrieval timestamp, variables, matching SHA-256, consistent daily arrays, and matching coverage.
- If the cache is absent, stale, malformed, or unverified, the function requests a fresh archive response. It does not accept an unverified cache as data.
- Quarantine implication: retain the legacy JSON bytes, but do not place them at the active cache path where a future implementation might accidentally weaken validation. Preserve sidecars too, if any exist.

### ERA5 annual master — 219 files

- Reader/writer: `paleo_master_cli.py::get_era5_full`.
- Expected path: `data/era5_master_{lat}_{lon}.csv`.
- Acceptance requires a matching provenance sidecar with provider/model/URL/coordinates/time coverage/aggregation description and a matching CSV SHA-256.
- Invalid or header-only files are not accepted as verified; the loader requests fresh daily data and rebuilds the annual cache.
- Quarantine implication: preserve the old CSVs and any sidecars as an audit snapshot, separate from the active cache namespace.

### ERA5 local seasonal — 12 files

- The inspected provenance/source register in `app_web.py` names `data/era5_local_seasonal_*.json` and explicitly warns that a synthetic monthly fallback must not be described as ERA5 observations.
- No active reader for this exact filename pattern was found in the inspected runtime modules during this bounded search. This is not a proof that no dynamic or uninspected reader exists.
- Quarantine implication: do not rename or relocate until a repository-wide reference scan (including scripts, frontend strings, and dynamically assembled paths) confirms there are no consumers. Keep disabled from scientific claims in the meantime.

### ERA5 local master — 3 files

- No active reader for `data/era5_local_master_*.json` was found in the inspected runtime modules during this bounded search.
- Quarantine implication: same as seasonal files — preserve and mark unverified; complete a repository-wide path/reference scan before moving.

### GloFAS-named cache — 209 files

- Reader: `integrate_all_external_sources.py::get_glofas_baseline`.
- Expected path: `data/external_sources/glofas_{lat}_{lon}.json`.
- Acceptance requires a sidecar with source URL, product, version, retrieval timestamp, coordinates, units, coverage and file SHA-256, plus JSON discharge units, coordinates, date/value alignment and valid non-negative discharge values.
- Missing sidecar or incomplete metadata causes an explicit error. The inspected reader does not silently use the cache as discharge.
- Quarantine implication: preserve the files outside the active GloFAS cache path; do not generate provenance metadata for them. A sidecar must never be fabricated after the fact.

### SoilGrids legacy files — 3 files

- `soil_self_healing.py` reads `data/soil_cache.json`, but `get_soilgrids_profile` accepts a cached record only when it explicitly identifies `ISRIC_SoilGrids_v2`, is not a fallback, has a numeric timestamp within the freshness window, and has a numeric score. Legacy fallback records are not returned.
- `paleo_master_cli.py::get_soil_profile` reads coordinate-specific `data/soilgrids_{lat}_{lon}.json` files, but rejects them unless they carry `provenance_class=MODELLED` and a source URL.
- Quarantine implication: retain the legacy files as evidence, but separate them from active cache paths after verifying all call sites. Do not treat the heuristic bonitet score as a validated soil-quality measurement.

## Additional important distinction

The inspected modules also use `data/era5_feels_{lat}_{lon}.csv` and site-specific meteo files. These are not part of the 663-file deletion inventory and must not be swept into quarantine by a broad filename glob.

## Proposed reversible quarantine layout

Proposal only; not implemented in this commit:

```text
data/
  _quarantine/
    pr13_2026-12-12/
      .cache_era5/
      era5_safe_daily/
      era5_local_seasonal/
      era5_local_master/
      era5_master/
      glofas/
      soilgrids/
      MANIFEST.json
```

The manifest should list each original path, preserved path, SHA-256, byte size, category, audit reason, and whether a provenance sidecar existed. Moving files should be done with Git renames in small category-specific commits, never by deleting the only copy.

## Next safe implementation order

1. Complete a repository-wide search for every exact filename prefix and dynamically assembled path.
2. Add a manifest generator/test that proves the source bytes and hashes are preserved.
3. Quarantine one category only, starting with the 219 header-only `era5_master` CSV placeholders, after checking sidecar and reader behavior.
4. Add regression tests proving quarantined files are not read by scientific loaders and verified fresh data remains loadable.
5. Review the diff before proceeding to another category.

## Evidence boundary

This audit inspected the PR #13 changed-path inventory and the following main-branch code paths: `paleo_master_cli.py`, `integrate_all_external_sources.py`, `soil_self_healing.py`, `multi_proxy_paleo_engine.py`, `paleo_feels_like_system.py`, `site_paleo_analyzer.py`, relevant cache/provenance tests, and the data-source register in `app_web.py`.

This is a dependency audit of the inspected paths, not a claim that every reference in the repository has been exhaustively searched. No source lineage, checksum, or scientific validity is inferred where it is absent.
