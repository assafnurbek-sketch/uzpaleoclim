# UzPaC — chronology evidence resolution (2026-12-13)

## Scope
This increment addresses a gap in the Phase 1/6 and Case 12–13 audits: a cleaned proxy sample may lie between dated U-Th horizons without sharing an exact depth.

## Source structure
The NOAA exports for Kesang and Tonnel'naya contain separate isotope sample-depth series and U-Th chronology tables. The chronology table records dated-horizon depths; it is not a row-by-row uncertainty table. The exports also contain hiatus entries. The inspected Age_Model_Method field is blank.

## Implemented classification
- Unique exact sample-depth match to a dated horizon.
- Bracketed between adjacent dated horizons, without interpolating age or uncertainty.
- Outside the dated-horizon range.
- Duplicate/ambiguous horizon.
- At or across a hiatus boundary.

The report retains both bracketing horizons, their reported ages and marginal 2σ widths, and the depth gap. Kesang ka and 2σ ka are converted to years using the declared units.

## Why this does not complete age-depth uncertainty propagation
Marginal U-Th date uncertainties are not an age-depth posterior. The inspected exports do not document the age-model method or cross-depth covariance. Linear interpolation of marginal 2σ widths would not produce a defensible posterior and would ignore hiatuses and growth-rate structure.

## Next evidence required
1. Original age-model outputs or supplementary tables for each stalagmite, including model specification and dated-horizon posterior draws/covariance.
2. Confirmation of final corrected-age columns and sample-depth coordinate convention for each core.
3. Independent review of SISAL-derived chronology additions for TON1/TON2 against the original publication/database record.

## Status
EVIDENCE_CLASSIFIED_NOT_IMPUTED. This is a reproducible evidence-classification improvement, not a validated climate reconstruction or a claim that all chronology uncertainty has been resolved.
