# Case 22 — Talisman F11 chronology source-version reconciliation

## Purpose

Reconcile the dated-horizon chronology published in the NOAA 2021 F11 isotope file with the updated NOAA 2024 F11 isotope file before any age-depth model or proxy-sample age assignment is attempted.

This is a metadata/source reconciliation. It does not create an age-depth model, interpolate ages, assign dated-horizon uncertainty to every proxy observation, or convert proxies to climate variables.

## NOAA sources

| Version | NOAA study DOI | Collection | Declared range |
|---|---|---|---|
| 2021 | 10.25921/madb-xf09 | Talisman2021F11isotope | 7774–3003 cal yr BP |
| 2024 | 10.25921/wasd-k028 | F11_iso | 7774–656 calendar yr BP |

Sources:
- 2021 NOAA file: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/talisman2021f11iso-noaa.txt
- 2024 NOAA file: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/kyrgyzstan/tan2024/tan2024-f11_iso.txt
- 2021 publication: Tan et al. (2021), *Megadrought and cultural exchange along the proto-silk road*, Science Bulletin 66, 602–610, DOI 10.1016/j.scib.2020.10.011.
- 2024 publication: Tan et al. (2024), *Hydroclimatic changes on multiple timescales since 7800 y BP in the winter precipitation–dominated Central Asia*, PNAS 121, e2321645121, DOI 10.1073/pnas.2321645121.

## Comparison rules

The reconciliation compares the shared NOAA chronology fields by `samp_id`, including depth, U-Th measurements, corrected age and corrected 2σ uncertainty. Numeric text is compared using decimal arithmetic, so formatting differences such as `664` and `664.0` do not create false mismatches.

Version-specific columns are recorded but excluded from equality comparison:
- 2021 has `meas_yr`.
- 2024 has `date_used`.

The script requires exactly 33 dated horizons in both files and identical sample-ID sets. Missing or malformed tables stop the process. A mismatch in any shared field is reported; the tool does not silently choose one version over the other.

## Run

```bash
python scripts/reconcile_talisman_f11_chronology_versions.py
```

The script downloads both NOAA text sources and writes:
- `reports/case22/f11_chronology_version_reconciliation.json`
- `reports/case22/f11_chronology_version_mismatches.csv`

The mismatch CSV is a report artifact; it does not contain replacement chronology values.

## Scientific interpretation and limits

NOAA's 2024 table contains 33 dated horizons with `age_corr_BP1950`, `age_corr_2s_yr`, and `date_used`. The 2021 version contains the corresponding dated-horizon table, with a `meas_yr` field instead of `date_used`. The source tables therefore support a direct comparison of dated-horizon metadata.

Even if every shared field matches:
1. The table contains 33 dated horizons, not one age estimate for every isotope/trace observation.
2. Marginal 2σ values at dated horizons are not a full age-model posterior or cross-depth covariance.
3. No interpolation between dated horizons is performed by this reconciliation.
4. No proxy sample is assigned an age uncertainty by this step.
5. The 2021 and 2024 NOAA files have different declared time coverage; their observation series are not assumed to be identical.

The published 2021 study describes COPRA chronology construction using 5,000 Monte Carlo simulations and polynomial interpolation. The present code does not reproduce that model; a proper reproduction requires the complete published inputs/method and should be a separate, independently validated task.

## Test status

Tests use synthetic fixtures to verify parser and mismatch behavior. Synthetic fixtures are not paleoclimate observations and are not written as data.
