# UzPaC Phase 7.2 — Central Asia proxy-to-climate-field compatibility

**Branch:** `feature/phase7-pseudoproxy-experiments`  
**Scope:** identify which published iCESM climate fields can legitimately drive the proxy types already represented in UzPaC's Kyrgyz reference network.  
**Status:** field-compatibility specification; no model fields or pseudoproxy observations ingested, no model run, no production calibration approved.

## 1. Evidence base and limits

Zhu et al. (2023), *Scientific Data* 10, 624, DOI [10.1038/s41597-023-02489-1](https://doi.org/10.1038/s41597-023-02489-1), describe pseudoPAGES2k as a hierarchy of proxy-system-model (PSM) emulations driven by the isotope-enabled iCESM last-millennium plus historical simulation. The article lists these environmental inputs: near-surface air temperature, precipitation rate, sea-level pressure, precipitation `δ18O`, seawater `δ18O`, and sea-surface temperature (SST). Proxy metadata supplies location, time axis, archive, sensor, species and seasonality.

The article's PAGES2k Phase 2 network contains 692 records at 648 sites globally. The UzPaC Phase 7.1 audit identified 13 exact Kyrgyz site-code matches among 14 local NOAA raw-RWL files. The repository's fixed PAGES2k v2.0.0 inventory contains 13 standardized tree-growth (`trsgi`) series. These are not raw ring-width measurements and are not instrumental temperature observations.

The pseudoPAGES2k v1.4 archive remains blocked for ingestion: the Zenodo record does not expose a dataset reuse licence; its published MD5 has not been independently checked against a downloaded archive; and the GitHub mirror has repeated Git blob SHAs across multiple non-infinite-SNR `ppwn` variants. This specification therefore defines compatibility from the peer-reviewed method and repository metadata only. It does not claim that v1.4 NetCDF fields have been inspected.

## 2. Current Kyrgyz network: eligible proxy family

| Repository evidence | Finding | Consequence |
|---|---|---|
| Local NOAA raw-RWL inventory | 14 site files | Preserve as a distinct source family |
| PAGES2k v2.0.0 reference inventory | 13 matched records: KYRG002–KYRG005 and KYRG007–KYRG015 | Eligible as a separate standardized proxy family |
| PAGES2k variable | `trsgi`, unit `NA` | Treat as standardized, dimensionless tree-growth index |
| KYRG001 | Local raw-RWL file exists; no matching PAGES2k record in the audited inventory | Do not fabricate a PAGES2k counterpart |
| Metadata reconciliation | Several elevation and chronology-end differences | Do not merge records or use disputed elevations for downscaling |

The 13 PAGES2k records and the 14 raw-RWL files must remain separately identified in every experiment manifest. A shared site code is a cross-reference, not proof that the two series have identical measurements, standardization, chronology, or publication provenance.

## 3. Climate-field compatibility matrix

| Published iCESM field | Proxy/model pathway | Relevance to current Kyrgyz TRW network | Phase 7 treatment |
|---|---|---|---|
| Monthly near-surface air temperature | VS-Lite tree-growth temperature response; seasonal temperature summaries | Direct model input candidate | **Required**, subject to verified NetCDF variable, units, grid and calendar |
| Monthly precipitation rate | VS-Lite soil-moisture / moisture-limitation response | Direct model input candidate | **Required**, with conversion to physically consistent monthly precipitation amount only after units and time bounds are verified |
| Sea-level pressure | Large-scale circulation diagnostic; not a direct VS-Lite input in the cited pseudoPAGES TRW formulation | Contextual only | Optional diagnostic; do not silently add as a predictor |
| Precipitation `δ18O` | Precipitation-isotope / ice-core sensor pathways | Not a direct input to the cited Kyrgyz TRW model | Exclude from the TRW forward model; retain as a possible separate future isotope-proxy pathway |
| Seawater `δ18O` | Coral/sclerosponge `δ18O` PSM | Ocean-only pathway | Not applicable to the inland Kyrgyz tree-ring network |
| SST | Coral/sclerosponge `δ18O` and Sr/Ca PSMs | Ocean-only pathway | Not applicable to the inland Kyrgyz tree-ring network |

**Selection rule:** for the current Kyrgyz tree-ring PPE, use the tree-growth PSM pathway with monthly temperature and precipitation as the required climate drivers. Do not select climate fields merely because they are present in the global iCESM archive.

## 4. Published TRW forward-model structure

Zhu et al. use VS-Lite for pseudo-TRW. The article describes monthly temperature and precipitation inputs, threshold response functions for temperature and soil moisture, an insolation response depending on latitude, and annual integration:

- (g_T) and (g_M) are piecewise-linear threshold response functions with lower and upper thresholds.
- Monthly growth is (g = g_E \times \min(g_T, g_M)), where (g_E) is the insolation-based response.
- Annual TRW is the standardized integral of monthly growth plus a pink-noise error term.
- The reported integration window for Northern Hemisphere sites begins in September of the preceding year and ends in December of the current year (the paper expresses this as (t_s=-4) to (t_e=12)).
- The paper's pseudo-TRW implementation uses pink noise with spectral slope parameter (β=2) and SNR=1.
- The four temperature/moisture thresholds are calibrated against CRU TS 4.05 monthly observations using Bayesian inference in the published workflow.

This is a description of the published method, not a claim that UzPaC has implemented or independently validated VS-Lite. The CRU-derived threshold posterior cannot be assumed to be calibrated for the Kyrgyz sites, the UzPaC ERA5 target series, or a different model grid without a separate, documented transferability analysis. Any local parameter fitting must use training data only and preserve the already-established independent validation periods.

## 5. Site and grid handling requirements

1. Read site coordinates and chronology metadata from the versioned source manifest; do not infer coordinates from a site name.
2. Select the nearest iCESM grid cell using its actual coordinate arrays and a documented geodesic distance calculation. Record both site and selected grid-cell coordinates.
3. Do not apply elevation correction in this phase. The Phase 7.1 audit found large PAGES2k-versus-raw-RWL elevation discrepancies for several sites; a grid-cell elevation adjustment would amplify an unresolved metadata conflict.
4. Preserve monthly time bounds, calendar, missing-value masks, native units and coordinate conventions. Do not infer the NetCDF schema from filenames or article prose.
5. Derive monthly precipitation amount from precipitation rate only after verifying the rate units and interval duration. Do not treat a rate as a monthly total.
6. Retain the source series' own seasonality metadata. Do not impose one generic growing season on all 13 sites.
7. Keep PAGES2k standardized `trsgi`, raw NOAA RWL, iCESM climate fields, generated pseudoproxies and reconstructed climate fields in separate provenance classes.

## 6. Other published PSMs: explicitly out of current scope

The paper also describes MXD, coral/sclerosponge `δ18O`, coral/sclerosponge Sr/Ca, lake-varve thickness and ice-core `δ18O` emulations. Their published input requirements differ:

- MXD: growing-season temperature and a site-specific selected season.
- Coral/sclerosponge `δ18O`: annual SST and seawater `δ18O`.
- Coral/sclerosponge Sr/Ca: annual SST.
- Ice-core `δ18O`: precipitation-weighted precipitation `δ18O`, followed in the published model by an elevation correction and archive diffusion.
- Lake-varve thickness: seasonally averaged temperature, a right-skewed positive distribution and a memory component.

These pathways are not interchangeable with tree-ring width. They are excluded from the current Kyrgyz PPE because the current audited UzPaC reference network does not establish corresponding Kyrgyz coral, varve, or ice-core proxy series with the metadata and calibrated response functions required by those models. A future proxy family must have its own source audit and tests before inclusion.

## 7. Acceptance checks for Phase 7.2

This specification is accepted as a field-selection contract only when all of the following remain true:

- The current Kyrgyz TRW pathway requires monthly temperature and precipitation, not SST or seawater `δ18O`.
- PAGES2k `trsgi` and raw NOAA RWL remain separate.
- Site seasonality and chronology are source-derived.
- Elevation correction remains disabled until metadata conflicts are resolved.
- Exact NetCDF variable names, dimensions, units, calendar and fill values remain explicitly pending canonical-archive inspection.
- No pseudoproxy dataset is ingested or redistributed while the v1.4 licence and integrity gates remain unresolved.
- No model is marked scientifically validated by this specification.

## Sources

1. Zhu, F. et al. (2023). *A pseudoproxy emulation of the PAGES 2k database using a hierarchy of proxy system models*. Scientific Data 10, 624. [https://doi.org/10.1038/s41597-023-02489-1](https://doi.org/10.1038/s41597-023-02489-1).
2. Zhu, F. et al. (2023). *The pseudoPAGES2k Dataset v1.4*. Zenodo, DOI [10.5281/zenodo.8173256](https://doi.org/10.5281/zenodo.8173256).
3. UzPaC repository: `scripts/fetch_pages2k_reference_series.py` and `tests/test_pages2k_reference_inventory.py`.
4. UzPaC Phase 7.1 source audit: `docs/phase7_pseudopages2k_source_audit_2026-12-12.md`.
