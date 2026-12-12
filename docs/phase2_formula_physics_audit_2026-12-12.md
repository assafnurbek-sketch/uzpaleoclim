# Phase 2 — Formula, dimensional and physical-method audit

**Audit date:** 2026-12-12  
**Repository:** `assafnurbek-sketch/uzpaleoclim`  
**Audited base:** `main` at `51dac4d87eb55a5063a7881504ced8da5e834c30` (post Phase-1 merge)  
**Audit branch:** `feature/phase2-formula-physics-audit-2026-12-12`  
**Machine-readable inventory:** `data/formula_registry.json` (36 registered formula/method groups)

## Executive result

The mathematical audit finds that several elementary calculations are algebraically correct (Haversine distance, in-range linear interpolation, normalized positive weights, MAE/RMSE/bias, and the logarithmic CO2 forcing approximation under its stated concentration assumptions). That does **not** validate the climate interpretation attached to them.

The highest-risk problems are:

1. **Unsupported isotope-to-climate transfer coefficients** are used as if they were °C/‰ or mm/year/‰ sensitivities without a documented archive/site/season calibration, residual model or independent verification.
2. **The artificial `lake_p` predictor is not a lake proxy.** It mixes Kesang and Tonnel'naya δ18O with Kesang δ13C and is then assigned to the Issyk-Kul weight.
3. **Tree-ring values are standardized over complete records without demonstrated detrending/crossdating controls**, and several engines use centered windows that include future years.
4. **Hydrology/crop-water expressions combine precipitation depth (mm) and discharge (m³/s)** or arbitrary irrigation scores. This is dimensionally invalid without catchment area, time integration and delivery assumptions.
5. **Seasonal equations use hand-set coefficients** without season-specific calibration; annual isotope anomalies do not independently determine seasonal extremes.
6. **Several calibration and ML evaluation paths leak held-out/future information** or use target windows misaligned with the prediction year.
7. **GHG scenario chains conflate emissions, concentration, forcing and temperature response** through uncalibrated fixed mappings.
8. **Some legacy forecast scripts create synthetic CO2 trajectories and scale proxy increments by arbitrary scenario ratios.** These are demonstrations, not climate forecasts.

No coefficient was replaced, no scientific formula was silently “corrected”, and no source measurements, proxy files, climate caches or result files were edited. The PR adds the formula registry, this audit report, a validator and regression tests only.

## 1. Scope and method

The current recursive repository tree contains 1,139 tracked files, including 136 Python files. Formula-bearing scientific paths were inspected across the core engines and utilities, including:

- `paleo_master_cli.py`, `multi_proxy_paleo_engine.py`, `seasonal_paleo.py`, `paleo_query.py`
- `reconstruct_historical_era.py`, `site_paleo_analyzer.py`, `paleo_feels_like_system.py`, `paleo_agro_system.py`
- `core_calibration_220.py`, `build_and_calibrate_220.py`, `calibrate_and_export.py`, `calibrate_uzb_meteo.py`
- `ml_paleo_ensemble.py`, `train_co2_ssp_model.py`, `build_dual_ssp_dashboard.py`, `ghg_multi_gas_model.py`, `ghg_primap_module.py`
- `integrate_all_external_sources.py`, `integrate_treerings.py`, `agro_ghg_220.py`, `soil_self_healing.py`
- shared science helpers, chronology builders, baseline metrics and synthetic/demo scripts.

The 36 registry records group repeated instances of the same equation across duplicate/legacy engines. The audit is static source inspection plus dimensional and methodological reasoning; it is **not** a fresh full end-to-end reconstruction run, a parameter calibration, or a peer-reviewed scientific certification. Non-scientific UI/layout arithmetic and every individual line in all 136 Python files are not treated as climate formulas. Any additional one-off calculation discovered later must be added to the registry before scientific use.

## 2. Formula-by-formula findings

### 2.1 Temperature and precipitation transfer

Observed code patterns include:

- `ΔT = Δδ18O × k_T`, with constants around 0.75–0.80 °C/‰ in several engines; other legacy utilities use 0.78 or 1.45.
- `ΔP = Δδ18O × k_P`, often `k_P = −32 × (P_baseline/594.1)` mm/year/‰, with site-specific alternatives such as −24 and −34.
- A 1950 or 1965 reference value is subtracted before applying the coefficient.

**Verdict: UNVERIFIED.** Dimensional form can be made consistent if the coefficient really is calibrated in °C/‰ or mm/year/‰, but the code does not establish that calibration. A speleothem δ18O value is not a universal thermometer or rain gauge. The signal can depend on precipitation δ18O, temperature, amount effect, moisture-source region, circulation, precipitation seasonality, recharge weighting, cave temperature, evaporation, karst mixing and kinetic fractionation. The sign and magnitude are region-, archive- and season-dependent.

A valid transfer function needs a matched modern overlap period, source-specific chronology, seasonal targets, uncertainty in both proxy and instrumental target, independent verification, and sensitivity/transfer tests. Until then, these constants are not physical constants and cannot support quantitative paleotemperature or paleoprecipitation claims.

### 2.2 Artificial `lake_p` and composite proxy weights

The current legacy composite constructs:

`lake_p = 0.6 × δ18O_Kesang + 0.4 × δ18O_Tonnel'naya − 0.15 × δ13C_Kesang`

It then adds `w_iss × lake_p` to the composite δ18O. The shared spatial helper calculates raw weights proportional to `1/distance^1.5`, applies an extra 0.65 factor to the lake term, and normalizes the weights.

**Verdict: INVALID PROXY CONSTRUCTION / UNVERIFIED WEIGHTS.**

- `lake_p` contains cave data, not a measured Issyk-Kul sediment/lake-water archive.
- δ18O and δ13C are both reported in per mil in many datasets, but identical notation does not make the isotope systems physically interchangeable.
- The coefficients 0.6, 0.4, 0.15 and 0.5 do not have a documented proxy-system model or calibration.
- Normalizing weights so that they sum to one is mathematically correct; it does not make the exponent 1.5 or the 0.65 multiplier scientifically valid.
- Distance alone is not proxy skill, chronology quality, common moisture source, elevation match, seasonality or hydrological connectivity.

**Required disposition:** do not call this an Issyk-Kul proxy and do not use it as independent evidence. A genuine lake record must be independently sourced, chronologically assessed and calibrated. Otherwise the lake contribution must be absent, not synthetically reconstructed from cave series.

### 2.3 δ13C

Current code uses δ13C composites and, in some places, converts δ13C into a vegetation or “biological” score using fixed multipliers (for example −12% per proxy unit or a fixed score term such as `12 − 6×δ13C`).

**Verdict: UNVERIFIED.** Speleothem δ13C can respond to C3/C4 vegetation, vegetation density/productivity, soil respiration and soil CO2, soil moisture, karst hydrology, water-rock interaction, prior calcite precipitation, degassing, cave ventilation and bedrock contribution. The direction is not uniquely attributable to vegetation or precipitation without additional evidence.

Do not label δ13C-derived scores as measured vegetation percentage, soil organic carbon, crop productivity or direct rainfall. Interpret the series as an archive-specific environmental signal until cave process information and independent calibration separate its drivers.

### 2.4 Tree rings

`integrate_treerings.py` computes a per-file mean and population standard deviation over the complete chronology, converts each observation to a z-score, then averages site z-scores by year. Other engines apply fixed coefficients such as `0.28 × tree_ring_z` °C and `22 × tree_ring_z × baseline_precip/594.1` mm/year. Several analysis functions calculate a centered window from `y−half` through `y+half`.

**Verdict: UNVERIFIED; centered windows are NONCAUSAL for forecasting.**

- A z-score is dimensionless, but it does not identify which climate variable caused growth.
- Full-record centering/standardization uses information from later years and can distort validation.
- No complete evidence was found for crossdating, species/site replication, sample-depth thresholds, age/size detrending choice, chronology signal strength or uncertainty propagation in the integration utility.
- Tree growth may be limited by temperature, moisture, snow, competition, disturbance, age and species-specific effects.
- A centered window includes future rings relative to target year and is only suitable for a clearly labelled retrospective smoother, not causal forecast verification.

Tree-ring calibration must be species/site/season-specific and evaluated against instrumental temperature and precipitation separately. Use chronology methods that document detrending and retained low-frequency variability.

### 2.5 Seasonal reconstruction

`seasonal_paleo.py` uses separate hand-coded winter, spring, summer and autumn equations, with fixed δ18O, Guliya, tree-ring, volcanic AOD and solar TSI coefficients. It further scales seasonal means, minima, maxima and extremes with fixed multipliers.

**Verdict: UNVERIFIED.** These constants have no supplied seasonal calibration or uncertainty. The labels “physical sensitivity” in comments are not evidence of physical derivation. A single annual or low-resolution isotope value cannot determine four seasonal temperature means and extreme minima/maxima without seasonally resolved predictors and a calibrated process/statistical model.

Seasonal outputs must remain blocked or explicitly exploratory until each season has independent instrumental overlap calibration, validated predictor sensitivity, chronology and coverage checks, and held-out verification.

### 2.6 Interpolation, age conversion and binning

The shared helper's linear interpolation equation is correct for strictly increasing anchors and in-range requests. The shared implementation rejects extrapolation. However, several legacy functions clamp to edge values or return zero when no interpolation interval is found.

Age conversion `CE = 1950 − age_BP` is correct only when age is in calendar years BP referenced to 1950. Multiplication by 1,000 is correct only for input in ka BP. Per-file mean subtraction, nearest-bin rounding and arithmetic bin means are implemented, but discard absolute level, age uncertainty, sample-count and analytical-error information.

**Verdict: MIXED.**

- Shared in-range interpolation: mathematically valid, but no universal maximum-gap rule or interpolation uncertainty is applied.
- Legacy endpoint clamp/zero fallback: invalid missingness handling; it silently substitutes values outside coverage.
- Chronology conversion: conditional on source-specific BP convention and units.
- Binning: mathematically simple, but not a chronology model; it does not propagate age-model uncertainty.

### 2.7 Hydrology, precipitation and crop water

The master/legacy workflows scale discharge from baseline flow using precipitation ratios and a Guliya anomaly term, and may impose a positive minimum flow. Crop evaluation includes expressions that add precipitation in mm to river discharge in m³/s (for example `precip_mm + river_q × 1.4`) or add a heuristic irrigation score.

**Verdict: INVALID DIMENSIONAL COMBINATION / UNVERIFIED HYDROLOGY.**

A discharge (volume/time) cannot be added to a precipitation depth (length) without a defined catchment area, time interval, runoff conversion, routing and irrigation delivery model. Multiplying discharge by a fixed scalar does not provide those missing dimensions. The flow-scaling formula omits basin area, snowmelt, storage, abstractions, routing and local gauge calibration; a positive floor forces flow rather than inferring it.

GloFAS is a modelled hydrological product and a grid cell does not automatically represent the archaeological site's river or upstream catchment. Keep discharge and precipitation separate. A defensible water balance must use consistent time intervals and explicit catchment geometry.

### 2.8 ET0, aridity and agroecology

The code uses `ET0_est = ET0_baseline × (1 + 0.035 × ΔT)`, aridity `AI = P/ET0`, fixed SOC/clay/sand/pH bonitet scores, and 0–100 crop scores. `agro_ghg_220.py` also builds a synthetic seasonal daily temperature curve from annual temperature and latitude, sums `max(T_day−10,0)` as GDD10, and applies a latitude-based PET equation with a fixed exponential temperature coefficient.

**Verdict: PARTLY MATHEMATICALLY COHERENT, SCIENTIFICALLY UNVERIFIED.**

- `P/ET0` is dimensionless only when precipitation and ET0 use the same depth and aggregation period.
- A temperature-only multiplier is not the FAO-56 Penman–Monteith equation. FAO-56 requires net radiation, soil heat flux, temperature, wind speed and vapour-pressure terms.
- GDD10 summation is dimensionally meaningful if daily temperatures are valid; the synthetic daily seasonal cycle and latitude-only PET baseline are not locally validated.
- Soil bonitet and crop suitability are heuristic scores, not calibrated soil-quality or yield models. A 0–100 suitability score is not yield in mass per area.
- Modern SoilGrids estimates are model predictions and do not directly represent ancient soil conditions.

### 2.9 Calibration and validation metrics

MAE, RMSE, bias and R² are implemented with standard arithmetic definitions in the inspected metric functions. These metrics require predictions and observations in identical units, matched timestamps and an independent validation interval.

**Critical defects:**

- `core_calibration_220.py` compares a nominal year `y` to an ERA mean over `y…y+9`, a forward decade rather than a contemporaneous annual target.
- If the intended training period has no pairs, a fallback estimates bias from all pairs, including evaluation years.
- Nearest ERA cache selection uses unscaled squared latitude/longitude differences and may use a global mean fallback; this is not site calibration.
- `calibrate_and_export.py` and some CO2/proxy ridge utilities fit on all rows before reporting test/in-sample statistics, allowing test information into coefficients.
- A single chronological 80/20 split is not a substitute for rolling-origin, leave-one-site-out, leave-one-proxy-out or pseudoproxy experiments.

### 2.10 ML ensemble

The custom ML ensemble uses decision-stump tree learners, Random Forest, Gradient Boosting and a Gaussian Process with an RBF kernel. The RBF expression is a valid kernel form. The inspected code uses fixed hyperparameters (including length scale 2.2 and noise 0.25), equal one-third model weights and a model-specific uncertainty floor/spread.

**Verdict: SOFTWARE IMPLEMENTATION EXISTS; SCIENTIFIC PERFORMANCE AND TOTAL UNCERTAINTY UNVERIFIED.**

The training-only scaling in the inspected holdout path is correct. But the model inherits questionable proxy features and transfer coefficients; equal weights are not validation-derived; one holdout does not prove generalization; and GP spread does not include proxy measurement, chronology, calibration, spatial-transfer or structural uncertainty. Required tests: blocked rolling-origin, leave-one-site-out, leave-one-proxy-out, pseudoproxy experiments, baseline comparison on identical dates, and interval coverage.

### 2.11 GHG, forcing and future scenarios

`ghg_multi_gas_model.py` uses simplified logarithmic CO2 forcing and square-root CH4/N2O expressions, then maps total forcing back to a CO2-only logarithmic equivalent. The CO2 logarithmic form `ΔF = 5.35 ln(C/C0)` is a recognized approximation when C and C0 are concentrations in the same units. Multi-gas forcing requires a consistent parameterization and overlap treatment; the code's simplified gas terms should not be mixed with a newer IPCC formulation without updating all terms consistently.

`ghg_primap_module.py` maps an emissions ratio to an equivalent concentration using a fixed affine formula, applies regional `lambda_eff` constants and an additional temperature multiplier, and defines future forcing slopes and uncertainty growth by hand.

**Verdict: GHG scenario chain is not a physically complete emissions-to-temperature model.** Emissions (mass/time), atmospheric concentration (ppm/ppb), radiative forcing (W/m²) and temperature response (°C) are distinct quantities. A carbon-cycle model is required to translate emissions to concentration; a climate-response model is required to translate forcing to temperature. Fixed regional multipliers and scenario slopes are not calibrated response parameters.

Legacy scripts `uz_paleo_forecast.py`, `multi_step_forecast.py`, `predict_baseline.py`, `scenario_hist_forecast.py` and `scenarios_baseline.py` use generated CO2 paths or fixed scenario ratios to scale historical proxy increments. These are synthetic heuristics, not physical climate forecasts. Keep them out of scientific forecast claims.

## 3. Mathematical checks that passed conditionally

| Formula | Mathematical finding | Conditions |
|---|---|---|
| Haversine great-circle distance | Correct spherical formula | Fixed 6371 km Earth radius is an approximation; distance is not proxy skill |
| Linear interpolation | Correct fraction and linear blend | Strictly ordered anchors; in-range only; gap and uncertainty policy still required |
| Weight normalization | Positive raw weights divided by their sum do sum to one | Does not validate the raw weighting model |
| MAE/RMSE/bias | Standard definitions | Same target, units and dates; independent validation |
| R² | Standard residual/total sum-of-squares definition | Defined target variance and independent validation |
| CO2 logarithmic forcing | Recognized approximation | Concentrations, not emissions; same concentration units and reference baseline |
| GDD sum | Dimensionally meaningful | Valid daily temperature input and explicit base temperature |

## 4. Priority register

### P0 — block from scientific reconstruction/forecast claims

- All fixed δ18O-to-temperature and δ18O-to-precipitation coefficients without source-specific calibration.
- Artificial `lake_p` and composite Issyk-Kul weighting.
- Fixed seasonal proxy/forcing coefficients.
- δ13C-to-vegetation percentage/biological score interpretations without calibration.
- Crop-water calculations mixing mm and m³/s.
- Uncalibrated river-discharge scaling and forced minimum flow.
- Calibration metrics with future target window or all-data bias fallback.
- Full-record tree-ring standardization and centered future-containing windows when used in causal validation.
- Legacy generated-CO2 proxy forecast heuristics.
- Emissions-to-concentration and regional GHG-to-temperature mappings without carbon-cycle/climate-response models.

### P1 — restricted / exploratory until validation

- Soil bonitet and crop suitability heuristics.
- Temperature-only ET0 multiplier and latitude-based PET.
- Interpolation across unconstrained large gaps.
- Age conversion, centering and binning until source conventions and age uncertainty are verified.
- Custom ML model selection, equal-weight ensemble and predictive uncertainty.
- Simplified multi-gas forcing until overlap treatment and chosen IPCC parameterization are explicit.
- Site spatial transfer based on nearest cache.

The complete 36-record machine-readable list, with file paths, expressions, dimensions, statuses and execution policies, is in `data/formula_registry.json`.

## 5. Literature and physical standards used

1. Partin et al. (2008), *Climatic and environmental controls on speleothem oxygen-isotope values*, Quaternary Science Reviews. https://doi.org/10.1016/j.quascirev.2008.02.020
2. Comas-Bru et al. (2021), *A data–model approach to interpreting speleothem oxygen isotope records from monsoon regions*, Climate of the Past. https://cp.copernicus.org/articles/17/1119/2021/
3. Comas-Bru et al. (2019), *Global analysis reveals climatic controls on the oxygen isotope composition of cave drip water*, Nature Communications. https://doi.org/10.1038/s41467-019-11027-w
4. Zhou et al. (2018), *Speleothem Stable Carbon Isotope and its Application for Paleoclimatic and Paleoenvironmental Reconstructions: A Review*. https://doi.org/10.6054/j.jscnun.2018102
5. UCAR Climate Data Guide, *Tree-ring width chronologies: An overview of their use as climate proxies and of available databases*. https://climatedataguide.ucar.edu/climate-data/tree-ring-width-overview-as-climate-proxies-and-open-databases
6. FAO Irrigation and Drainage Paper 56, *Crop Evapotranspiration — Guidelines for Computing Crop Water Requirements*, Penman–Monteith equation. https://www.fao.org/4/X0490E/x0490e06.htm
7. Etminan, Myhre, Highwood & Shine (2016), *Radiative forcing of carbon dioxide, methane, and nitrous oxide: A significant revision of the methane radiative forcing*, Geophysical Research Letters. https://doi.org/10.1002/2016GL071930
8. IPCC AR6 WGI, Chapter 7, radiative forcing and effective radiative forcing. https://www.ipcc.ch/report/ar6/wg1/chapter/chapter-7/
9. Neukom et al. / paleoclimate reconstruction review, *The Historical Development of Large-Scale Paleoclimate Field Reconstructions Over the Common Era*. https://doi.org/10.1029/2022RG000782
10. Cook et al. (2005), *Testing the Fidelity of Methods Used in Proxy-Based Reconstructions of Past Climate*. https://doi.org/10.1175/JCLI3564.1

These references support process interpretation and methodological standards; they do not calibrate UzPaC's local coefficients. No coefficient has been imported from the literature as a substitute.

## 6. Next scientific requirements (not implemented in this audit)

1. Build archive-specific δ18O/δ13C forward models with cave monitoring, moisture-source and seasonality metadata.
2. Calibrate each proxy separately against matched instrumental records; estimate coefficient covariance and residual variance.
3. Preserve age distributions and propagate chronology uncertainty (for example, Monte Carlo age-model ensembles).
4. Rebuild tree-ring chronologies with documented crossdating, detrending, replication depth and season-specific climate-growth calibration.
5. Define gap-aware interpolation and uncertainty propagation; never edge-clamp or replace missing proxy values with zero.
6. Implement a catchment-aware water balance with basin area, runoff, snowmelt, storage, routing, abstractions and gauge verification.
7. Replace temperature-only ET0 with FAO-56 Penman–Monteith when all required meteorological inputs are available.
8. Keep crop suitability distinct from yield and ancient cultivation inference.
9. Use a documented carbon-cycle and climate-response emulator for emissions scenarios; do not map emissions directly to ppm.
10. Evaluate models against climatology and persistence on identical chronological holdouts; add rolling-origin, spatial/proxy holdouts, pseudoproxy experiments and calibrated uncertainty coverage.

## 7. Runtime enforcement boundary

The original Phase-2 audit and registry were static classifications; their execution_policy values did not themselves prevent execution. The remediation branch remediation/scientific-formula-runtime-gates-2026-12-12 adds a central fail-closed gate in uzpac/science/formula_policy.py.

The gate permits a formula in a scientific reconstruction only when its registry status is explicitly SCIENTIFICALLY_VERIFIED. Missing registry entries, malformed registries, UNVERIFIED, RESTRICTED, EXPLORATORY_ONLY, validation-only, baseline-only, synthetic, and blocked formula classes all fail closed.

The gate is wired into the principal legacy output paths, including:
- ML, master, multi-proxy and seasonal reconstruction;
- legacy query, agro-paleo and feels-like reconstruction;
- site and historical-era standalone scripts;
- crop suitability/water scoring;
- 220-site calibration and leakage-prone calibration/export paths;
- tree-ring full-record integration;
- multi-gas and PRIMAP emissions scenario calculations;
- synthetic CO2/proxy forecast and Holocene composite dashboards;
- GDD/PET agroclimate heuristic.

This is a runtime safety control, not a substitute for recalibration. It intentionally blocks outputs rather than changing unsupported coefficients. The registry records the exact guarded entrypoints. The audit does not claim that every external caller or every unreviewed one-off script is impossible to execute; any newly discovered output path must be added to the gate and its tests.

The remediation also moves the integrated_external_proxies.json write in integrate_all_external_sources.py behind its explicit CLI entry point. Importing the module is now read-only and cannot silently create or overwrite that cache.

## 8. Execution and change status

- Static formula/dimensional/physical-method audit: documented in this report and registry.
- Registry integrity validator and regression tests: added in this branch.
- Scientific coefficients changed: **none**.
- Source data / proxy measurements / caches / results changed: **none**.
- Formula replacements or re-calibration: **not performed**; no unsupported new values were invented.
- Independent scientific validation of UzPaC reconstructions: **not performed**.
- Render deployment: **not performed**.

**Acceptance statement:** Phase 2 audit deliverables are ready for review as a formula inventory and risk register. They do not certify the current reconstructions as scientifically valid. Any P0 formula must remain excluded from scientific claims until a separately reviewed, evidence-backed calibration or process model is implemented.
