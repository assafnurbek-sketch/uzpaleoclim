# KS08-6 — source and chronology audit (2026-12-14)

## Status

**PARTIALLY VERIFIED — source identity and published chronology method confirmed; dated-horizon values and full uncertainty reconstruction still require supplementary-table extraction.**

This is a read-only evidence audit. No source measurements, ages, cleaned series, formulas, or existing results were changed.

## 1. Identity: KS08-6 is not KS08-2

The repository contains two distinct Kesang stalagmite records that must not be conflated:

| Record | Source identity | Repository file | Observations | Published age range |
|---|---|---|---:|---|
| KS08-2 | KesangKS08-2-Hiso | `data/kesang2016ks08-2-hiso-noaa.txt` / `clean_ks08.csv` | 51 | about 8.429–15.009 cal ka BP in the cleaned series |
| KS08-6 | KesangKS08-6iso | `data/kesang2016ks08-6iso-noaa.txt` | 46 | 852–1318 cal yr BP |

The existing registry entry `UZPAC-KS08-D18O` points to `clean_ks08.csv`, sample `KesangKS08-2-Hiso`, and source file `data/kesang2016ks08-2-hiso-noaa.txt`. It therefore identifies KS08-2, not KS08-6.

The KS08-6 source file is currently included in aggregate speleothem paths and counts in the calibration registry, but it does not have a distinct dataset-registry record in the inspected `data/dataset_registry.json`. This is a dataset identity/provenance gap. It should be registered as a separate sample-level dataset, not appended to the KS08-2 identity.

## 2. Source facts directly recorded in the NOAA export

Repository source file: `data/kesang2016ks08-6iso-noaa.txt`.

- NOAA/WDS Paleoclimatology source URL: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/china/kesang2016ks08-6iso-noaa.txt
- Dataset DOI: https://doi.org/10.25921/73x9-kn53
- Parent publication: Cheng et al. (2016), *Scientific Reports* 6, 36975, https://doi.org/10.1038/srep36975
- Sample identifier: `KesangKS08-6iso`; stalagmite: KS08-6.
- Site: Kesang Cave, Xinjiang, China; 42.8667° N, 81.75° E; 2000 m.
- Collection year: 2008 (reported in the publication).
- Variables: `depth_mm`, `age_calBP`, `d18OcarbVPDB`, `d13CcarbVPDB`.
- Isotope unit: ‰ VPDB.
- Age unit: cal yr BP; present = 1950 CE.
- Rows: 46.
- Depth range: 0.08–8.92 mm.
- Reported age range: 852–1318 cal yr BP.
- The NOAA isotope table does not attach a per-observation age-uncertainty field.

Using the stated BP reference year only, the reported age endpoints correspond to approximately 1098 CE (852 cal yr BP) and 632 CE (1318 cal yr BP). This is a calendar-label conversion, not a new age model.

## 3. Published chronology method

Cheng et al. (2016) report four 230Th dates for KS08-6. The paper states that the dates are in stratigraphic order within dating uncertainties and that linear interpolation between 230Th dates was used to establish the chronology. It reports 46 δ18O and δ13C subsamples for KS08-6.

The paper's Methods section further states that:
- 230Th measurements were made at Xi'an Jiaotong University;
- a triple-spike isotope-dilution method was used;
- corrected 230Th analytical uncertainties were calculated at 2σ;
- corrected ages use an initial 230Th/232Th atomic ratio of 4.4 ± 2.2 × 10−6;
- stable isotope results are reported relative to VPDB;
- typical analytical precision is 1σ of 0.08‰ for δ18O and 0.06‰ for δ13C.

These are publication-level method statements. The four KS08-6 dated-horizon depths, central ages, individual 2σ widths, and the full Supplementary Table S3 rows have not yet been transcribed into the repository audit record. The NOAA isotope table itself is not a substitute for that table.

## 4. What is verified, and what is not

### Verified from the repository export and publication

1. KS08-6 is a separate stalagmite sample from KS08-2.
2. The KS08-6 NOAA export contains 46 paired δ18O/δ13C measurements.
3. Its reported ages span 852–1318 cal yr BP (BP = 1950).
4. The publication reports four 230Th dates and linear interpolation between dated horizons.
5. The isotope values are carbonate values reported in ‰ VPDB.
6. The published proxy interpretation is not a direct local thermometer or rainfall gauge. The paper interprets cave δ18O primarily as precipitation-water isotope / supra-regional circulation evidence, while δ13C and trace elements reflect local hydroecological processes.

### Not yet verified at sample-row level

1. Exact four 230Th tie-point depths and ages from Supplementary Table S3.
2. Exact reported 2σ uncertainty for each of the four dates.
3. Whether the NOAA `age_calBP` values reproduce the published interpolation at every isotope depth (this requires the tie-point table and a numerical reconstruction).
4. Whether the published uncertainty treatment includes only marginal date uncertainties or a full chronology posterior/covariance (the paper's reported linear interpolation statement alone does not establish a posterior).
5. Per-measurement isotope analytical uncertainty; the publication provides typical precision, not row-specific error in the NOAA file.

No per-row age uncertainty should be fabricated from the four-date count or by linearly interpolating the four marginal 2σ widths. A linear interpolation of central ages is the published chronology construction; a defensible uncertainty model requires the dated-horizon uncertainty information and an explicit model of how it propagates.

## 5. Required next actions

1. Retrieve the original Supplementary Tables S1–S3, especially the four KS08-6 230Th rows in Table S3, from the publisher's supplementary package.
2. Transcribe the four dated horizons with source row/page, depth coordinate, corrected age, 2σ uncertainty, detrital correction fields and units.
3. Independently reconstruct the published linear age-depth relation between adjacent tie points and compare predicted ages at all 46 NOAA sample depths against `age_calBP`.
4. Report residuals, rounding precision, monotonicity and any mismatch; do not silently overwrite NOAA ages.
5. If tie-point uncertainty is available but covariance/posterior is not, expose only source-reported marginal bounds at dated horizons and keep interpolated sample-level uncertainty unavailable.
6. Add a dedicated dataset registry entry for KS08-6, preserving its own sample ID, source file, DOI, age unit, BP epoch, site, variables and 46-row count.
7. Keep KS08-2 and KS08-6 as separate records in proxy comparisons; only compare them after aligning age conventions and stating chronology limitations.

## 6. Scientific-use decision

**Permitted:** use the 46 published KS08-6 paired isotope observations as proxy evidence with their original age axis, units, sample identity, source DOI and explicit chronology limitations.

**Not permitted yet:** claim a fully propagated per-observation age uncertainty; treat the sample as independently instrumental-calibrated; convert δ18O or δ13C directly to absolute temperature or precipitation; merge KS08-6 with KS08-2 under one core identity.

## Sources

- NOAA/WDS KS08-6 dataset, DOI 10.25921/73x9-kn53: https://doi.org/10.25921/73x9-kn53
- Cheng et al. (2016), *Climate variations of Central Asia on orbital to millennial timescales*, DOI 10.1038/srep36975: https://www.nature.com/articles/srep36975
- Article correction (2021), DOI 10.1038/s41598-021-92496-2: https://doi.org/10.1038/s41598-021-92496-2

