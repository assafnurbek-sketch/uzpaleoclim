# Talisman F11 COPRA2 chronology reproduction

## Purpose

This workflow creates a reproducible, exploratory COPRA2 age-depth ensemble for the Talisman Cave F11 speleothem. The source publication reports COPRA age modelling with 5,000 Monte Carlo simulations. The publication's original posterior ensemble and cross-depth covariance are not currently available in the repository; this workflow therefore creates a new reproduction and does **not** claim to import or reproduce the published posterior bit-for-bit.

## Inputs

- The 33 active F11 U-Th horizons in data/external_sources/talisman2024/talisman_f11_u_th_horizons.csv.
- The original NOAA F11 isotope file in data/external_sources/talisman2024/tan2024-f11_iso.txt.gz.
- Only δ18O proxy samples whose depths fall within the dated-horizon depth range are used. The current source contains 1,926 in-range samples; 75 out-of-range samples are excluded rather than extrapolated.
- Every one of the 33 U-Th horizon depths must have exactly one matching in-range δ18O sample depth. The run stops if that condition is not met.

## COPRA2 settings

- Pinned package: copra2==2.0.0rc11 (Python 3.12; GPL-3.0; pre-release). The package is installed as an external CLI dependency; no COPRA2 source code is vendored.
- Monte Carlo realizations: 5,000, matching the count reported by the publication.
- Interpolation: PCHIP.
- Proxy-ensemble age grid: 4 years.
- Random seed: 20261215.
- Between-dating growth-rate variability: off.
- No source measurements or chronology records are changed.

COPRA2 requires 1σ dating errors, while the archived F11 table reports marginal 2σ widths. The workflow runs a leave-one-out COPRA2 dating-uncertainty check and three explicitly labelled model scenarios:

1. gaussian_2sigma_to_1sigma_baseline: divides the reported 2σ width by two and leaves between-dating growth variability off. This assumes symmetric Gaussian errors and is the conventional 1σ conversion; it is an explicit modelling assumption, not a source-provided posterior.
2. gaussian_2sigma_to_1sigma_growth_variability: uses the same 1σ conversion and enables COPRA2 between-dating growth variability at factor 1.0 as a sensitivity. The leave-one-out check output is retained; the sensitivity is not automatically selected as the preferred model.
3. reported_2sigma_as_1sigma_sensitivity: passes the reported 2σ width unchanged as a deliberately wider sensitivity scenario. It is not treated as a calibrated probability distribution.

No dating-depth error, per-sample proxy-value error, or proxy sample width is supplied because these measurements are not present in the archived source table. COPRA2's fixed-depth, point-sample and no-proxy-error defaults are used and explicitly recorded.

The original Phase-6 audit continues to preserve the reported 2σ widths without assuming a Gaussian distribution. The COPRA2 scenarios do not replace that audit.

## Outputs

Each scenario produces:

- The full age-model ensemble at all in-range proxy depths, stored as a compressed NPZ file.
- The full proxy ensemble on a four-year age grid, stored as a compressed NPZ file. COPRA2 NaN values are preserved as missing values and counted; they are never filled or interpolated by this workflow.
- The 33 × 33 sample covariance matrix across ages at the U-Th horizon depths.
- The leave-one-out dating-uncertainty check output for each scenario.
- The full ensemble at the 33 U-Th horizon depths.
- Median age and 95% interval summaries at every in-range proxy depth.
- COPRA2 reversal/hiatus check and leave-one-out uncertainty-check logs, run logs, and a JSON manifest with input SHA-256 hashes and model settings.

## Interpretation

All outputs are labelled EXPLORATORY_REPRODUCTION_NOT_PUBLISHED_POSTERIOR. They provide a reproducible age-depth ensemble and cross-depth covariance under stated assumptions. They do not establish a validated climate transfer function, do not produce temperature or precipitation reconstructions, and do not change the UzPaC scientific release gate. The published posterior remains NOT_IMPORTED until the original ensemble or a verified publication-equivalent reconstruction is available.

## References

- Tan et al. (2024), PNAS, DOI: 10.1073/pnas.2321645121.
- COPRA original method, Climate of the Past, DOI: 10.5194/cp-8-1765-2012.
- COPRA2 documentation: https://copra2.readthedocs.io/
