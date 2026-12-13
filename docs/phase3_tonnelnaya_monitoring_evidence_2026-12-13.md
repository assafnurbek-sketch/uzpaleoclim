# UzPaC — Phase 3 evidence closure: Tonnelnaya cave-water sampling

**Audit date:** 2026-12-13  
**Base:** `main` at `9d7e197fc36f56b286ea3012c7ad6b893ec67c82`  
**Branch:** `feature/phase3-tonnelnaya-spot-water-evidence-2026-12-13`  
**Scope:** External evidence check for modern cave-water isotope observations potentially relevant to the TON1/TON2 speleothem records.  
**Scientific result:** New process-context evidence found; no proxy calibration unlocked.  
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
