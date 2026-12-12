# Formula and method validation audit — 2026-12-12

**Base snapshot:** `main` commit `6a9ba90fe4a4a83411f0766f01decec0cf2be34b`  
**Audit branch:** `integration/goal-driven-foundation-2026-12-12`  
**Scope:** static mathematical, dimensional, chronology and failure-mode review of the calculation paths listed in `goal_driven_algorithm_inventory_2026-12-12.md`. This is not a runtime test report; the repository was inspected through GitHub source snapshots and the CI workflow has not yet been run against this integration branch.

## 1. Checks that are mathematically sound within their stated assumptions

| Method | Finding | Constraint |
|---|---|---|
| Haversine distance in `uzpac/science/shared_proxy_methods.py` | Formula is the standard spherical great-circle distance; input coordinate bounds are checked | Fixed 6371 km sphere is an approximation; distance is not proxy representativeness |
| Piecewise linear interpolation in shared forcing helper | Fraction `(x-x1)/(x2-x1)` and linear blend are correct; strictly increasing years and range are checked | Only interpolation, not extrapolation; scientific validity depends on anchor provenance, gap size, variable continuity and uncertainty |
| Inverse-distance normalization | Dividing positive raw weights by their sum normalizes them (subject to rounding) | The distance exponent and Issyk-Kul factor are uncalibrated choices; normalized weights do not make them scientifically valid |
| MAE, RMSE and bias in `core_calibration_220.py` | Arithmetic definitions are implemented correctly for the supplied pairs | The pair construction and train/test separation are not valid for causal forecast verification as currently coded |
| Training-only standardization in `ml_paleo_ensemble.py` validation split | Means and standard deviations for the holdout evaluation are fitted on training rows only | Other fold types and all preprocessing inside future CV folds still need implementation |

## 2. Formula, unit and method defects

### P0 — must be blocked or redesigned before scientific use

1. **Uncalibrated isotope-to-climate transfer equations.** The engines multiply isotope anomalies by fixed values such as 0.75–0.78 °C per proxy unit and combine them with hard-coded forcing coefficients. No calibration fit, source-backed sensitivity, residual variance or independent validation is supplied in the inspected calculation path. These values are not accepted as physical constants.

2. **Artificial cross-proxy construction.** The variable named `lake_proxy` is calculated from Kesang and Tonnel'naya cave values and Kesang δ13C. It is not an independent lake archive. Mixing δ18O and δ13C in one predictor requires a defined physical/statistical model and standardized calibration; merely sharing per-mil notation does not make the isotope systems interchangeable.

3. **Crop-water dimensional mismatch.** `evaluate_crops()` adds precipitation in mm to a term derived from river discharge in m³/s (for heavy-water crops, `river_q * 1.4`). Discharge cannot be added to precipitation depth without catchment area and time integration. The non-heavy-water irrigation term is a heuristic score converted by another fixed multiplier, not a water balance. This score must not be described as physically unit-consistent water availability.

4. **Causal leakage in site calibration.** `core_calibration_220.py` compares a prediction nominally at year `y` with the mean of ERA values from `y` through `y+9`. That target is a forward decade, not a contemporaneous annual target. Also, if no training pairs through 1990 exist, the code estimates bias using all pairs, including the nominal evaluation period. This invalidates an independent holdout claim.

5. **Seasonal / retrospective centered tree-ring windows.** `paleo_master_cli.py`, `multi_proxy_paleo_engine.py` and `seasonal_paleo.py` use windows extending on both sides of target year `y`. This is future leakage for causal forecasting and chronological validation. The ML feature helper uses a trailing window and is covered by a dedicated regression test; that protection is not shared by every other engine.

6. **Neutral zero substitution in seasonal reconstruction.** `seasonal_paleo.py` uses zero when no tree-ring window or Guliya value is available, and uses the embedded forcing table when the solar series is absent. Zero is not a neutral substitute for a missing physical proxy. Missing required evidence must block the affected output or be handled by an explicitly validated missing-data model.

7. **SoilGrids provenance class inconsistency.** In `soil_self_healing.py`, the background refresh audit records a SoilGrids result as `OBSERVED` under a condition that only checks its source string and fallback flag. SoilGrids is a spatial prediction product; the evidence class should be `MODELLED` or `EXTERNAL_DATA` according to the registry vocabulary, not direct `OBSERVED`. This is a provenance-label defect even if the fetched numeric profile is valid.

### P1 — needs correction and validation before the relevant feature is enabled

8. **Age conversion and per-file centering.** The explicit `CE = 1950 - age_BP` and Kesang ka-to-year scale are arithmetically correct only if the source age is truly BP referenced to 1950 and the declared scale is ka. The code drops age uncertainty in the cleaned series. Per-file mean subtraction changes absolute levels and should not be used to compare separate records as if their levels were calibrated.

9. **Binning and empty inputs.** `load_cave_group()` rounds ages to the nearest requested bin and averages all assigned values. It has no explicit empty-source guard before dividing by `len(s_rows)`; a zero/invalid step can also fail. It does not account for sample count, age uncertainty or analytical uncertainty. Validate finite ages/values, positive bin width, empty groups and gap lengths.

10. **Interpolation gap assumptions.** Strict in-range interpolation is preferable to edge clamping, but the inspected helper allows a straight line between any adjacent observations regardless of the interval length. It does not report an uncertainty penalty or apply a source-specific maximum gap. Add an explicit gap policy and report interpolation bounds.

11. **GloFAS daily average completeness.** The loader validates date-array length, units, source metadata, coordinates and checksum, then averages non-null discharge values. It does not require complete expected daily coverage or quantify missing days; the resulting arithmetic mean can be biased if missingness is systematic. A grid-cell series also does not prove that the cell represents the site's river/catchment.

12. **Soil bonitet heuristic.** Fixed SOC/clay/sand/pH score functions are empirical and are not calibrated against local soil profiles in the inspected module. SoilGrids is a prediction, not a field observation. Keep the score exploratory until property-wise local validation and score calibration exist.

13. **Temperature-dependent ET0 adjustment.** `base_et0 * (1 + 0.035 * temperature_anomaly)` changes annual reference ET0 using a single fixed coefficient. FAO-56 Penman–Monteith requires radiation, humidity, wind and temperature inputs; a temperature-only multiplier is not a substitute for recalculating PET/ET0.

14. **River-discharge scaling.** Multiplying baseline discharge by precipitation ratio and a Guliya anomaly term does not conserve catchment water or represent routing, snowmelt, storage, abstractions or basin area. The positive floor also forces flow where the model might otherwise imply near-zero. Treat as unvalidated heuristic, not hydrological reconstruction.

15. **ML uncertainty and ensemble.** The three models are averaged with equal weights. The custom GP variance has a fixed floor and its reported SD does not include proxy measurement, chronology, calibration, spatial transfer or structural uncertainty. It requires calibration/coverage tests; no total uncertainty claim is justified.

16. **Spatial nearest-cache selection.** `core_calibration_220.py` selects a cache using squared latitude/longitude differences without geodesic distance, longitude scaling, elevation or spatial representativeness; it falls back to a global average when coordinates cannot be used. This is not site-specific calibration.

17. **Solar/Guliya parsing and fallback.** The solar loader requires named age/TSI columns, which is safer than numeric-column guessing, but exact header semantics, units and chronology must still be verified per source file. The Guliya loader in the inspected main snapshot includes numeric-magnitude age interpretation heuristics; do not treat all candidate files as one interchangeable chronology.

18. **Import-time data mutation.** `integrate_all_external_sources.py` loads external proxies and writes `data/integrated_external_proxies.json` at module import. Importing a helper should not silently perform network/data writes; move this to an explicit CLI or pipeline entry point with provenance.

## 3. Dimensional acceptance table

| Expression | Required dimensions | Current verdict |
|---|---|---|
| `CE = 1950 - age_BP_years` | calendar year minus years before 1950 | Valid only with explicit BP reference and year units |
| `(x-x1)/(x2-x1)` | same units in numerator and denominator | Dimensionless and valid for ordered anchors |
| `d18O * coefficient -> °C` | coefficient must be °C per δ18O unit, calibrated for archive/site/season | Not established; exploratory only |
| `precip_mm + river_q_m3s * constant` | both terms must be mm over same interval | Invalid as written without catchment/time conversion |
| `precip_mm / ET0_mm` | same time interval and depth units | Dimensionless; valid only if both are consistently aggregated |
| `MAE/RMSE` | prediction and observation same variable/unit | Formula valid; current calibration pairing leaks future information |
| `SOC/clay/pH weighted score` | explicit standardized scoring functions | Heuristic, not a physical equation; local calibration absent |

## 4. Regression tests required by this audit

- Empty cave files, non-finite rows, duplicate ages, invalid bin widths, and unsupported BP reference.
- Maximum interpolation gap and explicit returned interpolation bounds.
- No future tree-ring observations in any engine operating in causal mode; separate retrospective mode where bracketing data are allowed and labelled.
- Missing Guliya/solar/tree-ring inputs never become numeric zero or another forcing series.
- Crop-water calculations reject incompatible units until discharge is converted through a defined catchment water balance.
- GloFAS missing-day diagnostics and minimum coverage threshold.
- SoilGrids provenance class is never `OBSERVED`.
- Importing external-source modules creates no files and performs no network request.
- Core calibration uses a target aligned to the prediction horizon and never fits bias on evaluation years.
- Baselines are evaluated on the exact same chronological holdout as ML; later add blocked temporal and spatial folds.
- Uncertainty interval coverage is tested against withheld observations and chronology ensembles.

## 5. Execution status

- Static source review: completed for the listed paths.
- Formula dimensional review: completed; P0/P1 findings above remain unresolved in main.
- Runtime test execution on this audit branch: **not yet run**.
- Scientific validation against independent observations: **not yet performed**.
- No source data or result files were deleted or modified by this audit document.
- Do not interpret the report as permission to publish current legacy model outputs as validated reconstructions.

## 6. Gate to the next stage

The literature comparison must address the specific defects above: archive-specific Proxy System Models, age-uncertainty propagation, interpolation/gap assumptions, forecast verification against climatology/persistence, spatially blocked validation, catchment hydrology, FAO-56 ET0 and uncertainty calibration. Implementation must follow only after those method choices and their input requirements are explicit.
