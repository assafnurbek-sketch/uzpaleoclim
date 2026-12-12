# Phase 7.1 — pseudoPAGES2k v1.4 source audit

**Audit date:** 2026-12-12  
**Repository base:** `main` at `11f09372602b56e9289677cb12ed91917588aeb1`  
**Audit branch:** `feature/phase7-pseudoproxy-experiments`  
**Scope:** source identity, reuse rights, file inventory/integrity signals, documented variables and temporal design, and overlap with UzPaC Kyrgyz tree-ring references.  
**Changes to source data:** none. The dataset has not been copied into UzPaC.

## Executive decision

**Candidate for a controlled PPE benchmark, but not approved for ingestion or redistribution yet.**

The dataset is scientifically relevant: its published design uses the isotope-enabled iCESM last-millennium simulation and proxy-system models to emulate the PAGES 2k network. The PAGES2k reference inventory used by UzPaC contains 13 Kyrgyz tree-ring records that match 13 of the 14 raw Kyrgyz NOAA RWL files currently tracked in this repository.

Three blockers remain:

1. **Reuse licence is unresolved.** The Zenodo v1.4 record displays an empty Rights/License field, and the linked v1.4 GitHub tree contains no LICENSE file. Public download availability is not evidence of permission to redistribute the archive inside UzPaC.
2. **The downloaded archive checksum has not been verified locally.** Zenodo publishes an archive MD5, but this audit could not retrieve the 85.1 MB ZIP to independently calculate it.
3. **The GitHub v1.4 mirror contains a data-integrity warning.** For the five non-infinite-SNR `ppwn` files in each sampling mode, Git tree entries have the same Git blob SHA despite filenames claiming different SNR values. This needs comparison against the canonical Zenodo ZIP before any SNR experiment uses those variants.

Accordingly, do not ingest or redistribute the binary dataset at this stage. Continue only with source metadata review and a canonical-archive verification when it can be downloaded.

## 1. Source identity and citation

Canonical v1.4 Zenodo record:

- Title: *The pseudoPAGES2k Dataset v1.4*
- DOI: [10.5281/zenodo.8173256](https://doi.org/10.5281/zenodo.8173256)
- Record: https://zenodo.org/records/8173256
- Version date shown by Zenodo: 2023-07-21
- Authors: Feng Zhu, Julien Emile-Geay, Kevin J. Anchukaitis, Nicholas P. McKay, Samantha Stevenson, Zilu Meng
- Related code/data repository: https://github.com/fzhu2e/paper-pseudoPAGES2k/tree/v1.4
- Scientific description: Zhu et al. (2023), *Scientific Data* 10, 624, DOI [10.1038/s41597-023-02489-1](https://doi.org/10.1038/s41597-023-02489-1).

**DOI discrepancy recorded:** the v1.4 Zenodo page identifies DOI 10.5281/zenodo.8173256, while the v1.4 GitHub README badge/citation and parts of the paper point to 10.5281/zenodo.7652533. The v1.4 Zenodo record explicitly identifies itself as v1.4 and links to the v1.4 GitHub tree. Use 8173256 as the v1.4 record identifier, and retain the discrepancy in provenance notes rather than silently treating the two DOIs as interchangeable.

## 2. Licence and reuse rights

Observed evidence:

- Zenodo record page has a **Rights → License** heading but no licence value is displayed.
- The linked GitHub v1.4 tree contains no file named LICENSE, COPYING, or equivalent.
- The article is published as open access, but an article's publication licence must not automatically be assumed to license the separate data archive.

**Status: `LICENSE_UNSPECIFIED`.** Do not redistribute, mirror, package, or bundle the ZIP/NetCDF files in UzPaC until the dataset licence is confirmed from authoritative record metadata or directly with the authors. Keep the citation and source links in documentation.

## 3. Published scientific design and documented variables

The article describes the reference climate as the isotope-enabled Community Earth System Model last-millennium simulation (iCESM-LM), with historical extension. The documented climate input fields include:

- near-surface air temperature;
- precipitation rate;
- sea-level pressure;
- precipitation `δ18O`;
- seawater `δ18O`;
- sea-surface temperature (SST).

The proxy-system-model (PSM) emulations include:

- tree-ring width (TRW);
- maximum latewood density (MXD);
- coral/sclerosponge `δ18O`;
- coral/sclerosponge Sr/Ca;
- lake-varve thickness;
- ice-core `δ18O`.

The article describes two experiment designs:

- `ppwn`: proxy-system-model-generated pseudoproxies with added white noise;
- `tpwn`: nearest-grid-cell temperature plus white noise (a deliberately simpler benchmark).

The documented SNR choices are `∞, 10, 2, 1, 0.5, 0.25`, where SNR is defined using standard deviations. The temporal sampling designs are:

- `fta`: full annual sampling, 850–2005 CE;
- `rta`: realistic temporal availability of the PAGES 2k records.

The v1.4 GitHub tree contains **22 NetCDF files**: 12 `ppwn` files and 10 `tpwn` files. The actual file list has no `tpwn_SNRinf` variant. The total of the listed NetCDF file sizes is 159,381,598 bytes (151.998 MiB; sum of GitHub tree size fields, not a downloaded-archive measurement).

**Important methodological distinction:** `ppwn` is the PSM-based design; `tpwn` is not a full proxy-system model. They must be benchmarked and reported separately. The article also states that the iCESM climate model has biases and that the pseudoproxies inherit some low-order statistical biases; bias correction/variance matching is applied against real proxy records over their common interval. Therefore, a PPE result measures recovery of the specified simulated climate under the chosen pseudoproxy design. It does not by itself prove that iCESM is the true past climate or validate a real-world Kyrgyz reconstruction.

### NetCDF variable-level verification still pending

The article documents the scientific input and output categories above, but this audit did **not** inspect the internal variable names, dimensions, coordinate arrays, calendars, units attributes, missing-value encodings, or compression of the NetCDF payloads. Those must be read from the canonical archive before implementing a parser. Do not infer exact NetCDF schema from the article's prose or filenames.

## 4. File inventory and integrity checks

Zenodo reports one ZIP file:

- `fzhu2e/paper-pseudoPAGES2k-v1.4.zip`
- displayed size: 85.1 MB
- published MD5: `5b3d95a1b1e9d45f90c4852ce7a6af78`

The v1.4 GitHub tree lists 22 NetCDF files. A comparison of Git blob identifiers found:

- all five non-infinite-SNR `ppwn_*_fta.nc` entries (`SNR0.25`, `SNR0.5`, `SNR1`, `SNR2`, `SNR10`) share blob SHA `d1a2d1397c84b1e7b9cf79a9284f63232532fa73`;
- all five corresponding `ppwn_*_rta.nc` entries share blob SHA `e5977ccf8f669000be99eab6d8a6dc17a4ea57b2`.

This is a **warning, not proof that the canonical Zenodo ZIP is defective**. The GitHub mirror's files appear byte-identical at the Git object level despite distinct SNR labels. Because the article says different SNR levels are produced by adding white noise, this needs reconciliation before using the GitHub mirror's SNR variants. The canonical ZIP's published MD5 is recorded above but was not independently verified in this environment.

Required integrity procedure before ingestion:

1. Download the canonical ZIP from Zenodo record 8173256.
2. Verify its byte size and MD5 against the Zenodo record.
3. List archive members without modifying them.
4. Calculate SHA-256 for each extracted NetCDF file and preserve the original filenames.
5. Inspect NetCDF metadata with a NetCDF reader (dimensions, variables, attributes, coordinate ranges, time/calendar, units, fill values).
6. Compare the internal SNR variants statistically and bytewise. Do not assume the filenames alone prove the noise levels differ.
7. Record source URL, access date, archive checksum, per-file checksums, parser version, and licence in the data provenance registry.

## 5. Kyrgyzstan network compatibility

### Method

- UzPaC local raw tree-ring inventory was read from the 14 NOAA-format files `data/treerings/kyrg001-rwl-noaa.txt` through `kyrg015-rwl-noaa.txt` (excluding KYRG006, which is not present).
- PAGES2k metadata was read from the public `fzhu2e/cfr-data` file `pages2kv2.json`, using its `paleoData_pages2kID`, `dataSetName`, `geo_meanLat`, `geo_meanLon`, `geo_meanElev`, `year`, `paleoData_proxy`, `paleoData_variableName`, and `paleoData_units` fields.
- Geographic distances were calculated using the haversine great-circle formula with Earth radius 6,371.0088 km. Distances are only a coordinate-match diagnostic; the PAGES coordinates are rounded and are not more precise than their source metadata.

### Results

- Local raw NOAA RWL files: **14**.
- Exact site-code matches in PAGES2k: **13** (`KYRG002–KYRG005` and `KYRG007–KYRG015`).
- Missing from PAGES2k match: **KYRG001**.
- Match proportion: `13 / 14 × 100 = 92.857...%`, or **92.9%** of the local site-file inventory.
- PAGES2k v2 metadata records inside the geographic bounding box 39.17–43.27°N, 69.20–80.30°E: **16 of 692** records (**2.31%**). This box count includes 13 KYRG-named records and three regional composite records; it is not a count of 16 independent local sites.
- The 13 matched records are all classified as tree archive / TRW (`trsgi`) with unit `NA` (standardized, dimensionless index), not raw ring-width millimetres.
- Matched PAGES2k site coordinates differ from the corresponding local NOAA RWL coordinates by approximately **0.00–1.05 km**, consistent with rounding of the PAGES2k coordinates.

### Metadata discrepancies requiring resolution

1. **Elevation differences:** the PAGES2k metadata elevations do not agree with the corresponding local NOAA RWL metadata for several records. Examples: KYRG012 is 4,000 m in the PAGES2k metadata versus 2,827 m in the local NOAA file; KYRG013 is 320 m versus 2,950 m; KYRG014 is 69 m versus 3,010 m; KYRG015 is 2,200 m versus 3,050 m. These are large enough that elevation must not be used for lapse-rate correction, grid-cell adjustment, or site filtering until reconciled against the primary studies/NOAA source metadata.
2. **End-year differences:** local NOAA RWL files KYRG008–KYRG011 end in 1987, whereas the PAGES2k metadata series end in 1995 (an eight-year difference). The other matched records have matching end years except KYRG013, where PAGES2k ends in 2005 and the local NOAA file ends in 2006. This may reflect different data versions or processing, but must not be silently harmonized.
3. **KYRG001:** the local NOAA record exists (40.1667°N, 72.5833°E; 1839–1995 CE) but no corresponding KYRG001 record was found in the PAGES2k metadata inventory.
4. **Proxy interpretation:** the PAGES2k records are standardized tree-growth indices. Do not treat `trsgi` as measured temperature, and do not equate it with the local raw RWL series.

**Compatibility conclusion:** the PAGES2k network is geographically relevant for a Kyrgyzstan-focused PPE because 13 local site codes are represented, but it is not a one-to-one replacement for UzPaC's 14 raw NOAA RWL files. Site IDs, coordinates, elevations, chronology endpoints, standardization, and source versions must remain separately traceable.

## 6. Relevance to UzPaC and safe use decision

The repository already has a fixed PAGES2k v2.0.0 Kyrgyz reference inventory in `scripts/fetch_pages2k_reference_series.py` with 13 site IDs (`KYRG002–KYRG015`, excluding 006), plus tests in `tests/test_pages2k_reference_inventory.py`. The pseudoPAGES2k experiment therefore overlaps the same PAGES2k site network already represented in UzPaC; it is not an independent set of real proxy sites.

Recommended safe PPE design once the archive and licence blockers are resolved:

- use `ppwn` as the primary, PSM-based synthetic-proxy experiment;
- use `tpwn` as a deliberately simplified comparator, never combine its scores with `ppwn` scores;
- use `fta` for controlled full-coverage diagnostics and `rta` for realistic network-availability tests;
- report results separately by SNR and proxy type;
- compare reconstructed fields against the exact iCESM reference fields from the same model realization and period;
- keep all PPE inputs and outputs labelled `SYNTHETIC` / `MODELLED`, never `OBSERVED` or `PROXY`;
- keep the real NOAA RWL records and the PAGES2k source records separate from generated pseudoproxies;
- use spatial/temporal holdouts and prevent any leakage between calibration, reconstruction, and verification.

### Phase 7.1 status

| Check | Status |
|---|---|
| Source identity / version | `VERIFIED` |
| Published paper and scientific design | `VERIFIED` |
| Dataset reuse licence | `BLOCKED — unspecified` |
| Canonical ZIP checksum | `PENDING — archive not downloaded` |
| GitHub mirror SNR file integrity | `WARNING — repeated blob SHAs` |
| Published variable categories / time design | `VERIFIED` |
| Actual NetCDF variable names, units, dimensions | `PENDING` |
| Kyrgyz site-code overlap | `VERIFIED — 13/14` |
| Elevation / chronology metadata agreement | `WARNING — discrepancies` |
| Binary ingestion into UzPaC | `NOT AUTHORIZED / NOT DONE` |

## Sources

1. Zhu, F. et al. (2023). *A pseudoproxy emulation of the PAGES 2k database using a hierarchy of proxy system models*. Scientific Data 10, 624. https://doi.org/10.1038/s41597-023-02489-1
2. Zhu, F. et al. (2023). *The pseudoPAGES2k Dataset v1.4*. Zenodo. https://doi.org/10.5281/zenodo.8173256
3. v1.4 repository tree and README: https://github.com/fzhu2e/paper-pseudoPAGES2k/tree/v1.4
4. PAGES2k v2 reference metadata used for the site comparison: https://github.com/fzhu2e/cfr-data/blob/main/pages2kv2.json
5. NOAA/WDS-Paleo raw Kyrgyz tree-ring records already tracked by UzPaC under `data/treerings/`; each file includes its own NOAA landing-page URL, coordinates, elevation, species, and chronology metadata.

---
**No source data were edited, deleted, transformed, or copied into the UzPaC repository during this audit. No model was trained and no Render deployment was performed.**
