# NOAA δ18O source-ingestion audit — 2026-12-12

**Execution:** GitHub Actions `scientific-validation`, PR #20, Python 3.11.18  
**Source DOI:** 10.25921/73x9-kn53  
**Overall audit status:** **NOT VERIFIED** (not FAIL)

The audit is read-only. It compared each cleaned CSV's `age_bp,proxy_val` values against its original NOAA text export, checked the age variable/unit metadata, and linked chronology uncertainty only where a unique exact depth match was available. It did not modify any NOAA or cleaned source file.

## Results

| Dataset | Clean rows | Exact source value matches | Age unit | Uncertainty linked | Other unresolved flags |
|---|---:|---:|---|---:|---|
| Kesang KS06A δ18O | 134 | 134/134 | PASS — ka BP | 7/134 | Remaining age uncertainty links NOT VERIFIED |
| Kesang KS08 δ18O | 51 | 51/51 | PASS — ka BP | 5/51 | Remaining age uncertainty links NOT VERIFIED |
| Tonnel'naya TON1 δ18O | 3,791 | 3,791/3,791 | PASS — yr BP | 27/3,791 | 2 ambiguous duplicate NOAA age/value matches; 29 NOAA rows with invalid age/isotope; 22 repeated clean ages |
| Tonnel'naya TON2 δ18O | 2,467 | 2,467/2,467 | PASS — yr BP | 46/2,467 | 22 NOAA rows with invalid age/isotope; 9 repeated clean ages |

**Combined clean-series matching:** 6,443 / 6,443 values matched exactly (100%) across the four δ18O clean CSVs.

## Interpretation

- Exact value matching confirms that the values in the four cleaned δ18O files correspond to the named isotope values in the original NOAA source exports. It does not validate the climate interpretation, proxy weights or downstream temperature/precipitation equations.
- Kesang chronology ages are declared in calendar kiloyears BP and are converted explicitly by ×1,000. Tonnel'naya chronology ages are declared in calendar years BP and use ×1.
- The NOAA age-uncertainty columns exist, but only 85 of 6,443 cleaned observations were linked to a unique chronology depth in this audit. The rest remain **NOT VERIFIED**; no uncertainty was imputed.
- TON1 contains two exact age/value matches with duplicate NOAA source rows, so a unique source row/depth cannot be assigned for those observations. The separate ambiguity flag remains visible even though the isotope values match.
- Non-finite NOAA rows and repeated clean ages are flagged; they are not silently converted to zero or treated as unique chronology matches.
- All ingested isotope values retain their original values. This audit does not center, normalize, interpolate or rewrite them.

## Scientific-use restriction

This audit establishes source correspondence, not chronology completeness or proxy calibration. Until the unmatched age uncertainties and duplicate/invalid-row cases are resolved against the primary source's chronology table, the δ18O records may be used only with those limitations explicitly represented. No age uncertainty should be invented for unlinked rows.

## Reproducibility

Run from the repository root:

```bash
python scripts/audit_d18o_sources.py
```

The same command is part of the PR #20 GitHub Actions scientific-validation workflow.
