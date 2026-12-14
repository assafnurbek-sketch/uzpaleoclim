# KS08-6 source and chronology reconciliation — 2026-12-14

## Scope

This change reconciles the KS08-6 stalagmite series across the source-preserving isotope ingestion audit, dataset registry, chronology-evidence resolution audit, and the existing speleothem evidence product. It does not change any original isotope value, age, calibration coefficient, or climate reconstruction formula.

## Source file and representation

- Repository source: `data/kesang2016ks08-6iso-noaa.txt`
- The repository file explicitly identifies itself as a **transcription** of the NOAA archive text file.
- Therefore its SHA-256 identifies the local transcription, not the byte-for-byte NOAA original.
- NOAA study: [NCEI Paleoclimatology study 21350](https://www.ncei.noaa.gov/access/paleo-search/study/21350)
- Dataset DOI: [10.25921/73x9-kn53](https://doi.org/10.25921/73x9-kn53)
- Publication: Cheng et al. (2016), [10.1038/srep36975](https://doi.org/10.1038/srep36975)
- Author correction: [10.1038/s41598-021-92496-2](https://doi.org/10.1038/s41598-021-92496-2)

## Observation inventory

The local transcription contains 46 paired observations:

- 46 `d18OcarbVPDB` measurements.
- 46 `d13CcarbVPDB` measurements.
- Depth range: 0.08–8.92 mm.
- Published central-age range in the file: 852–1318 cal yr BP.
- BP reference year: 1950 CE.
- Corresponding calendar-year envelope: approximately 1098–632 CE (632–1098 CE when stated in ascending order).

The two clean CSVs are derived from this local transcription. Their exact row/value matches establish internal consistency with the repository copy; they do **not** establish an independent byte-level or row-by-row comparison with the original NOAA download.

## Chronology interpretation

Cheng et al. (2016) report four U-Th dated horizons and linear interpolation for KS08-6. However, the current repository transcription contains no dated-horizon table and no per-observation 2σ uncertainty column.

Consequently:

1. The published central ages are retained as supplied.
2. No 2σ age uncertainty is invented or interpolated.
3. No posterior age-depth covariance is inferred.
4. The chronology audit reports `NO_DATED_HORIZON_TABLE_AVAILABLE` when the inspected repository source contains no horizon table. This status means the table is unavailable in this repository copy; it does not mean the publication contains no U-Th dates.
5. The series remains usable as published proxy evidence for descriptive analysis, but not as a fully uncertainty-characterized chronology for Bayesian age-depth modelling.

## Audit reconciliation

Before this change, the proxy evidence manifest contained KS08-6, but the source-preserving ingestion and Phase-6 chronology audits covered only four cores per isotope. This created a 92-observation discrepancy: 46 δ18O plus 46 δ13C observations.

The updated ingestion registry includes KS08-6 separately for δ18O and δ13C. The Phase-6 audit should therefore report 10 core/isotope datasets and 12,978 total isotope observations, while retaining the existing 169 source-linked 2σ intervals. The resulting interval coverage is approximately 1.30%. These counts must be confirmed by the CI-generated audit artifacts before being treated as final.

## Scientific limits

- δ18O and δ13C are not direct temperature or precipitation measurements.
- No proxy-specific instrumental transfer function is added.
- No interpolation, extrapolation, or synthetic observations are created.
- No source file or previously generated result is overwritten.
- This change improves inventory and uncertainty accounting; it does not promote KS08-6 to a calibrated or scientifically validated climate reconstruction.
