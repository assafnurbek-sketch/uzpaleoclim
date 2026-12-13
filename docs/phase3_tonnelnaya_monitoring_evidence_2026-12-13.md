# UzPaC — Phase 3 evidence closure: Tonnelnaya cave-water sampling

**Audit date:** 2026-12-13  
**Base:** `main` at `9d7e197fc36f56b286ea3012c7ad6b893ec67c82`  
**Branch:** `feature/phase3-tonnelnaya-spot-water-evidence-2026-12-13`  
**Scope:** External evidence check for modern cave-water isotope observations potentially relevant to the TON1/TON2 speleothem records.  
**Scientific result:** Published δ18O/δ13C proxy use is enabled for paleo interpretation; target-site instrumental transfer calibration remains pending.  
**Scientific model count:** 0.

## 1. Why this increment was needed

The existing Phase-3 calibration audit correctly recorded that the repository had no matched modern cave-water / precipitation-isotope / modern-carbonate time series for Kesang KS06A/KS08 or Tonnel'naya TON1/TON2. It also identified SISAL_monv1 and GFZ Focus Site Central Asia as leads to investigate.

This increment checks those leads against the published SISAL_monv1 v8.2 source snapshot and adds a separately documented Tonnelnaya water-sampling campaign found in the 2013 International Congress of Speleology proceedings.

## 2. SISAL_monv1 cross-match

Source checked:
- Database: SISAL_monv1 v8.2 (4 November 2026), DOI [10.5158/ARP/29W5J3](https://doi.org/10.5158/ARP/29W5J3).
- Data paper: Treble et al. (2026), *Earth System Science Data* 18, 8667–8691, DOI [10.5194/essd-18-8667-2026](https://doi.org/10.5194/essd-18-8667-2026).
- Published code/data snapshot: [istvan60/SISAL_monv1, essd-2026](https://github.com/istvan60/SISAL_monv1/tree/essd-2026), commit `e344f0c4ed2beaadff442883bc8de414d0f40209`.
- Site inventory: `input/Monv1_sites.csv` (75 site rows).
- Cross-database linkage: `input/Records_sisalv3_and_monv1.csv`.
- SISALv3 metadata: `input/SISALv3_site.csv`.

Findings:
- Kesang Cave is present in SISALv3 metadata as site_id 2, but its monitoring flag is `no`.
- Tonnel'naya Cave is present as site_id 9, but its monitoring flag is `no`.
- Neither target cave appears in the 75-site SISAL_monv1 monitored-site inventory.
- Neither target cave has a SISALv3-to-Monv1 monitoring linkage.
- The nearest monitored site in the 75-site inventory is Dharamjali Cave, approximately 1,490 km from Kesang and 1,548 km from Tonnel'naya by great-circle distance. This is only a coverage diagnostic; a distant cave is not a valid substitute for either target cave.

**Conclusion:** SISAL_monv1 v8.2 does not provide matched modern monitoring series for the two target speleothem caves. This statement is limited to the inspected published v8.2 snapshot; it does not rule out unpublished or future site-specific datasets.

## 3. New evidence: one Tonnelnaya sampling campaign in August 2012

A proceedings poster by Breitenbach, Kwiecien, Sauro, Loginov, Lu, Tsurikhin and Votintseva is titled *Element and stable isotope aqueous geochemistry from Baysun Tau, Uzbekistan – tracing the source of the dripwater*. It appears in the *Proceedings of the 16th International Congress of Speleology*, Brno, 2013, Volume 2, pp. 485–487.

The poster reports:
- a water-sampling campaign in August 2012 in the Baysun Tau / Hodja Gur Gur Ata range;
- Tonnelnaya Cave samples collected on 10 August 2012;
- several slow drips, a medium-fast drip, a very-fast drip and cave-lake water;
- water δ18O and δD measurements in ‰ VSMOW;
- stable water isotopes measured using a Picarro L2120 at ETH Zurich;
- major dissolved elements analysed by ICP-OES at Eawag.

The authors describe these as the first set of samples and an initial baseline for future monitoring. They explicitly state that much more frequent sampling is needed to understand seasonal or long-term variability and characterize Baysun Tau hydrology. Their preliminary interpretation suggests an important snowmelt contribution to cave water and a possible bias of dripwater/speleothem signals toward the wet autumn-to-spring season.

The poster identifies Tonnelnaya Cave in the same Baysun Tau / Hodja Gur Gur Ata region as the repository's Tonnel'naya site. However, the inspected poster text does not provide an exact cave coordinate or a sample/entity crosswalk to the specific TON1 and TON2 stalagmites. Therefore the link is classified as **POTENTIAL SAME CAVE NAME/REGION; EXACT ENTITY LINK UNVERIFIED**.

The proceedings reserve copyright to individual authors. This repository increment stores bibliographic and audit metadata only; it does not copy or redistribute the poster's source tables.

## 4. Scientific interpretation and calibration status

The 2012 observations are useful as **cave-process context**, not as a calibration dataset.

They cannot:
- estimate a seasonal or interannual response function from a single campaign;
- establish a modern precipitation-isotope time series;
- be treated as measured speleothem calcite δ18O;
- be converted directly from water δ18O (VSMOW) to calcite δ18O (VPDB) without the relevant archive-specific fractionation, temperature and water/calcite linkage;
- calibrate TON1/TON2 until the exact cave entity and sample relationship is verified;
- calibrate speleothem δ13C, because the reported water δ18O/δD observations do not provide modern carbonate δ13C, soil CO2, vegetation, cave pCO2 or repeated hydrological monitoring.

Accordingly:
- `TONNELNAYA-2012-SPOT-WATER-ISOTOPES` is registered as `INVENTORY_ONLY` and `BLOCKED`.
- `SPELEOTHEM-DELTA18O` remains `NO_MODERN_OVERLAP_ESTABLISHED` and `BLOCKED`.
- `SPELEOTHEM-DELTA13C` remains `NO_MODERN_OVERLAP_ESTABLISHED` and `BLOCKED`.
- The scientifically calibrated model count remains **0**.

## 5. Changes in this branch

1. Added `data/external_sources/tonnelnaya_2012_water_sampling_evidence.json` with source citation, campaign metadata, site-crosswalk confidence, valid use, limitations and remaining evidence requirements.
2. Updated `data/calibration_registry.json` to distinguish a one-off 2012 water-sampling campaign from a repeated monitoring series and to record the SISAL_monv1 v8.2 cross-match.
3. Added this report.

No proxy source measurements, cleaned isotope series, chronology tables, legacy coefficients, climate caches or reconstruction outputs were changed. No synthetic observations were created.

## 6. Remaining evidence required

For Tonnel'naya:
1. Confirm exact cave coordinates and match the 2012 cave entity to the TON1/TON2 stalagmite site and specimen identifiers.
2. Obtain original sample metadata, analytical precision, standards and any supplementary raw data.
3. Obtain repeated precipitation and dripwater δ18O/δ2H observations across seasons and years.
4. Obtain drip-rate, cave temperature, relative humidity and pCO2 time series.
5. Obtain modern/farmed carbonate δ18O/δ13C and its explicit link to the relevant drip entity and speleothem.

For Kesang:
1. Search for cave-specific monitoring outside SISAL_monv1 and verify exact site identity.
2. Obtain repeated precipitation, dripwater and modern-carbonate isotope observations.
3. Confirm the monitoring entity to KS06A/KS08 specimen crosswalk.

For δ13C interpretation at both sites, additional soil/vegetation and cave-process observations are required; water δ18O/δD alone is not sufficient.

## 7. Reproducibility and acceptance

- SISAL_monv1 snapshot and file paths are recorded above.
- Source poster DOI/URL and pages are recorded in the machine-readable evidence record.
- Registry validator and calibration audit tests are run in CI for this branch.
- CI success verifies data-contract and software behavior, not the scientific validity of a transfer function.
- This branch must remain unmerged until the user reviews the changes and the CI result.


## 8. Follow-up against original-researcher publications: cave monitoring and modern carbonate

A second primary-source pass materially refines the earlier monitoring gap.

### Tonnel'naya / Ton cave: monitoring data did exist

Cheng et al. (2016), *Scientific Reports* 6, 36975, DOI [10.1038/srep36975](https://doi.org/10.1038/srep36975), reports that Ton cave relative humidity was approximately 100% and cave air temperature approximately 3.1 °C, both nearly constant (main text, Cave and Climate Settings; Supplementary Figure 2). The author-contribution statement explicitly says S.F.M. Breitenbach, Y.B. Lv, A. Votintseva and V. Loginov collected Tonnel'naya cave samples and obtained cave monitoring data.

This is positive evidence that original researchers collected cave microclimate monitoring observations. It corrects any broad interpretation that no Tonnel'naya cave monitoring had ever been conducted. However, the inspected public article gives only a summary and a supplementary figure; it does not expose a machine-readable dated logger series, sampling interval, deployment dates or calibration metadata. Nor does it establish a paired repeated precipitation/dripwater isotope series or modern/farmed carbonate series.

**Classification:** published evidence that microclimate monitoring existed; raw time series not retrieved. This is not sufficient for instrumental proxy calibration.

### Kesang: published environmental context, not a monitoring series

Cheng et al. (2012), *Geophysical Research Letters* 39, L01705, DOI [10.1029/2011GL050202](https://doi.org/10.1029/2011GL050202), reports mean cave temperature of approximately 4.2 °C and regional mean annual precipitation of approximately 500 mm, with approximately 400 mm falling from April to September. These are site/environmental summary values and regional climatology, not a dated cave logger or dripwater-isotope time series. The paper's measured carbonate subsamples are speleothem archive material, not modern/farmed calcite monitoring.

### 2012 water samples versus TON-1 / TON-2

The 2016 paper states that TON-1 and TON-2 were collected in 2011. The 2012 proceedings poster reports water sample IDs 2–5 from Tonnelnaya on 10 August 2012, described by drip type and cave lake. It does not provide exact cave coordinates, TON specimen IDs, named drip-site IDs or a sample-to-stalagmite chain of custody.

The 2016 paper's Ton cave coordinates (38°24′N, 67°14′E) are consistent with the rounded NOAA/SISAL site coordinates, supporting the site-level identity of the speleothem records. They do not retrospectively identify the individual 2012 water samples. Therefore no 2012 water sample is assigned to TON-1 or TON-2.

### Modern carbonate status

The approximately 6,280 TON-1/TON-2 δ18O and δ13C measurements reported in 2016 are micromilled subsamples along the stalagmite archive. They are not modern/farmed calcite observations. The 46 KS08-6 measurements are likewise archive subsamples. No target-site modern/farmed calcite δ18O/δ13C time series was identified in the inspected primary papers or SISAL_monv1 v8.2 inventory.

### Requests needed to close the remaining gap

1. Request the original Ton cave logger data and Supplementary Figure 2 source data from corresponding author Hai Cheng and the field/monitoring authors; obtain deployment dates, interval, sensor calibration and cave-chamber location.
2. Request the 2012 water sample field sheets, exact cave/drip coordinates, sample labels and any field photographs or chain-of-custody records. Do not assign IDs 2–5 to TON-1/TON-2 without this evidence.
3. Request any repeated precipitation/dripwater δ18O/δ2H observations, drip-rate records and modern/farmed calcite δ18O/δ13C datasets for both caves.
4. For δ13C, also require soil/vegetation and soil-CO2 context, cave-air pCO2 and hydrological state.

Machine-readable follow-up: `data/external_sources/cave_monitoring_followup_evidence.json`.

**Updated scientific decision:** Tonnel'naya microclimate monitoring is confirmed to have existed, but its raw series was not retrieved. Exact 2012 water-to-stalagmite specimen linkage remains unverified. Modern/farmed carbonate series remain unidentified. Both speleothem proxy families remain BLOCKED and the scientifically calibrated model count remains **0**.


### NOAA archive cross-check: published carbonate records are paleo-archive series

NOAA NCEI provides a combined Central Asia cave archive, DOI [10.25921/73x9-kn53](https://doi.org/10.25921/73x9-kn53), with separate files for TON-1 and TON-2 isotope/element records and Kesang KS08/KS06A records. Its metadata identifies the spatial coverage as Tonnel'naya and Kesang and the time coverage as 456,500 to -58 cal yr BP. This confirms public access routes for the archived carbonate records, but the data are measurements along speleothem paleo-archives, not modern/farmed calcite monitoring or paired modern dripwater observations.

A separate NOAA Kesang archive, DOI [10.25921/2z5t-4658](https://doi.org/10.25921/2z5t-4658), provides KS08/KS06A δ18O archive files. It is likewise paleospeleothem data, not modern monitoring.

The terminal-age convention reaching close to or beyond the present does not by itself convert an archive series into a modern calibration series. A modern/farmed carbonate dataset must have independently documented modern collection/growth dates, exact drip-site identity and paired water/cave-process observations. NOAA archive metadata and file names are recorded in `data/external_sources/cave_monitoring_followup_evidence.json`.


## 9. Important distinction: proxy evidence use versus modern instrumental calibration

The earlier `BLOCKED` label applied to **modern instrumental transfer-function calibration**. It must not be interpreted as a prohibition on using the published speleothem isotope records in paleo proxy interpretation.

Cheng et al. (2016), *Scientific Reports* 6, 36975, DOI [10.1038/srep36975](https://doi.org/10.1038/srep36975), presents precisely dated, high-resolution records from both caves. The paper reports approximately 6,280 TON-1/TON-2 δ18O and δ13C subsamples and 46 δ18O/δ13C measurements from Kesang KS08-6. It reports extensive Hendy and replication tests between contemporaneous TON-1 and TON-2 sections, suggesting minimal kinetic disequilibrium influence on the isotopic values. The authors interpret δ18O primarily in terms of precipitation-water isotopes, moisture source/trajectory and large-scale circulation; they interpret δ13C and trace elements as local hydroclimate signals influenced by soil/vegetation, effective infiltration, drip rate, CO2 degassing and prior calcite precipitation (PCP).

**Scientific decision now separated into two independent gates:**

- **Proxy-based paleo interpretation:** ALLOWED using published source-matched records, preserving each cave/core independently, published age scale, proxy-specific interpretation and chronology limits.
- **Absolute instrumental transfer calibration:** PENDING/BLOCKED until target-site modern precipitation/dripwater isotope and cave monitoring observations, modern/farmed carbonate and independent validation are available.

### KS08-6 paired isotope data added

The NOAA archive file `kesang2016ks08-6iso-noaa.txt` was not present in the repository snapshot inspected previously. It has now been added from the NOAA/WDS source (DOI 10.25921/73x9-kn53), with 46 paired δ18OcarbVPDB and δ13CcarbVPDB observations at 852–1318 cal yr BP. The 2016 paper reports four 230Th dates for KS08-6; the NOAA isotope table does not attach per-observation age uncertainty, so the new series is retained with that explicit chronology limitation.

### Additional Kesang Holocene archive discovered

NOAA also exposes the Cai et al. (2017) Kesang Holocene speleothem archive (data DOI [10.25921/kpgt-sb49](https://doi.org/10.25921/kpgt-sb49); publication DOI [10.1016/j.quascirev.2016.12.014](https://doi.org/10.1016/j.quascirev.2016.12.014)). It contains four CNKS-2/3/7/9 files with coverage from -66 to 10,220 cal yr BP and δ18O/trace-element metadata. These are additional paleo archive records, not modern monitoring. They are registered as a candidate for ingestion and crosswalk; they are not yet mixed into the current product.

## 10. New usable proxy-evidence pipeline

Added `scripts/build_speleothem_proxy_evidence.py` and regression tests in `tests/test_speleothem_proxy_evidence.py`. The pipeline reads NOAA source tables for TON-1, TON-2, KS06A-H, KS08-2-H and KS08-6. It normalizes the Kesang H-series age column from cal ka BP to cal yr BP using the source-declared unit, and retains the other series' cal yr BP ages. The five cores provide 6,489 measurements per isotope (12,978 isotope-observation rows total) and ten independent core/isotope series. It produces:

- `speleothem_proxy_evidence_indices.csv`: separate δ18O and δ13C rows for each core, original ‰ VPDB values, cal yr BP ages and within-core standardized values.
- `speleothem_proxy_evidence_manifest.json`: source series counts, coverage, interpretation contract and limitations.

The pipeline deliberately does **not**:
- convert δ18O or δ13C into °C or mm precipitation;
- infer a universal wet/dry sign from δ18O;
- treat δ13C as a unique vegetation or temperature measurement;
- average different caves or cores into one synthetic composite;
- interpolate missing observations or extrapolate beyond a record;
- invent per-row age uncertainties.

Each core and isotope remains an independent evidence stream. The within-core z-score is a relative standardized proxy value, not a physical climate variable and not an absolute cross-core comparison. No source age or isotope value is altered; only the declared age unit is normalized for a common output axis. The scientific-validation workflow now runs this product and uploads it as the `speleothem-proxy-evidence` artifact.

**Updated status:** δ18O and δ13C are eligible as published proxy evidence for paleo interpretation. Only the site-specific modern instrumental transfer-function calibration remains pending. The count of scientifically calibrated transfer-function models remains **0**.
