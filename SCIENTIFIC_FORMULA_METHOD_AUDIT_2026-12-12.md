# UzPaC formula and algorithm audit — 2026-12-12

- Audited ref: `main` at `47e5abd56948cc9c65a6506f6532159627a4a094`
- Audit branch: `audit/formula-method-review-2026-12-12`
- Scope: source-level review of the principal climate/proxy/ML/hydrology/soil/agro/GHG paths and the dataset/evidence registries.
- Status: code review and literature comparison; **not** a completed numerical rerun, not a site-specific proxy calibration, and not scientific certification.
- Safety: no production formula or scientific dataset was changed in this audit commit. Unverified equations must be blocked or labelled experimental rather than replaced with invented coefficients.

## Executive finding

The repository has a useful evidence-governance specification, but the live `main` implementation still contains prototype transfer functions, hand-set weights, forcing coefficients and heuristic scores that are not supported by source-specific calibration and independent validation. Several fail-closed safeguards exist, but they are inconsistent across modules. The current outputs must not be presented as validated paleoclimate reconstructions or future climate forecasts.

## 1. Dataset and method inventory

| Dataset / stream | Main code path | Audit finding |
|---|---|---|
| Speleothem δ18O / δ13C | `clean_ks*`, `clean_ton*`; `load_cave_group` | Age scale factors and BP convention are hard-coded; source units, chronology and archive-specific climate sensitivity remain unverified. |
| Tree rings | `load_treerings`, `data/kyrg_treering_master.csv` | Detrending/standardization, species/site chronology, replication and source citation need verification before climate transfer. |
| Guliya ice-core δ18O | `load_guliya_ice` | Parser guesses age convention from numeric magnitude and subtracts a global mean; this is not source-specific chronology parsing or temperature calibration. |
| Solar TSI | `load_solar_tsi` | Named columns are used in one parser; exact anomaly reference, temporal support and unit interpretation still require validation. |
| Volcanic forcing | `LEGACY_FORCING_PROFILE` in `uzpac/science/shared_proxy_methods.py` | 21-point embedded table has no verified primary source, units, uncertainty or response calibration. |
| ERA5 / ERA5-Land | `paleo_master_cli.py`, `seasonal_paleo.py` | Modern reanalysis is used as calibration baseline; cache provenance safeguards exist but temporal completeness and station validation are incomplete. |
| GloFAS | `get_glofas_baseline` | Provenance/SHA checks are useful; nearest grid point is not enough without river-network and upstream-catchment matching. |
| SoilGrids | `get_soil_profile`, `soil_self_healing.py` | Modelled soil predictions are converted into heuristic bonitet scores; an older self-healing path still contains synthetic elevation/default fallbacks. |
| Agroclimate | `evaluate_crops`, `paleo_master_cli.py` | Crop suitability heuristic is labelled as yield-like output; no calibrated crop model, crop calendar, soil-water balance or observed yield validation. |
| GHG / SSP | `ghg_multi_gas_model.py`, `ghg_primap_module.py`, `build_dual_ssp_dashboard.py` | Some sourced-input gates exist, but legacy hard-coded anchors/scenarios and simplified forcing-response equations remain. |
| Multi-step forecast | `multi_step_forecast.py` | Template-driven toy extrapolation with arbitrary multipliers; not a physical climate forecast. |

## 2. Critical code-level findings

### M03–M04: proxy chronology and multi-proxy reconstruction
- `load_cave_group` multiplies ages by fixed per-file scales (e.g. 1000), applies `CE = 1950 - age_bp`, subtracts each record's own mean and averages values in rounded year bins. This is only defensible after source-specific age-unit, BP epoch, calendar/radiocarbon calibration, chronology uncertainty and proxy-unit checks.
- Empty input can reach a division by zero when computing a source mean.
- `interp_val` in legacy paths returns the first/last value outside coverage. This is edge-value extrapolation, contrary to the evidence registry's BLOCK policy. It must be replaced with a strict coverage error for scientific calculations.
- `compute_proxy_weights` uses inverse distance^1.5 (and a manually reduced lake factor). Distance is not proxy sensitivity; no covariance, archive physics, elevation, moisture trajectory or calibration uncertainty is represented.
- `site_paleo_analyzer.py` uses site-specific weights and fixed `k_temp` / `k_prec` values without a documented calibration sample or validation.
- `paleo_master_cli.py` and `seasonal_paleo.py` apply fixed coefficients to δ18O, tree-ring Z, solar and volcanic series. These are not source-calibrated transfer functions.
- Seasonal code substitutes `tr_z = 0.0` when tree-ring data are absent, which silently converts missing proxy evidence into a neutral value.

### M05: ML reconstruction
- The so-called Random Forest is a bootstrap ensemble of trees using all features at every split; it is closer to bagged trees than a conventional Random Forest with feature subsampling.
- The ensemble averages RF, gradient boosting and GPR equally without out-of-sample model weights or a justified combination rule.
- GPR uses fixed length scale/noise and multiplies posterior standard deviation by 0.45 after imposing a variance floor. This is an arbitrary uncertainty adjustment, not calibrated predictive uncertainty.
- The 1950–2006 chronological holdout is a useful first safeguard, but a single split is not enough. Required additions: rolling-origin tests, leave-one-site-out, leave-one-proxy-out, pseudoproxy experiments, baseline comparison, and interval-coverage checks.
- Proxy interpolation/chronology uncertainty is not propagated into the reported GPR uncertainty.

### M06: seasonal reconstruction
- Four seasonal temperature equations use hand-set proxy/forcing coefficients. They are not estimated from seasonally resolved instrumental overlap and lack uncertainty.
- A 1951–1980 baseline with at least 25 available years is not sufficient unless per-year seasonal day coverage and missing-day rules are also checked.
- The average of the five hottest/coldest daily values is a custom statistic, not a standard climate-extreme index. Name and document it accordingly or use an established index with its own data requirements.

### M07: forcing
- The embedded volcanic/solar forcing table is explicitly marked UNKNOWN in provenance, but still contributes numerically to outputs. Scientific output should be blocked when an unverified forcing is required, or the result must clearly exclude it.
- Linear interpolation may be acceptable as a documented numerical operation inside measured coverage; it does not validate the forcing series or its physical climate response.

### M08: hydrology
- GloFAS discharge is a modelled river-network output. A coordinate match within 0.05 degrees does not prove that the cell is on the correct river or has a matching upstream catchment.
- `river_q = base_q * precip/base_p * ...` is a heuristic scaling, not a hydrological routing/runoff model. Do not label it simulated river discharge.
- Require river-network match, upstream area, temporal alignment and local gauge validation. Report flow bias/RMSE and flow-regime diagnostics; KGE/NSE may be supplementary within-site skill measures, not sole cross-site accuracy rankings.

### M09–M10: soil and agroecology
- Bonitet equations based on SOC/clay/pH are hand-weighted scoring formulas, not a locally calibrated Uzbek soil productivity model. Keep as an explicitly named experimental index until compared with local measured profiles and crop response.
- `evaluate_crops` uses fixed optimum temperatures, annual precipitation requirements and a river-flow bonus. It omits phenology, growing-degree days, crop coefficients, effective rainfall, soil available-water capacity, irrigation efficiency, salinity and crop calendar.
- The result is a heuristic suitability score, not yield. Separate `CropSuitabilityIndex` from yield (e.g. kg/ha); yield requires a validated crop model and observed calibration data.

### M11: GHG / SSP
- `ghg_multi_gas_model.py` includes hard-coded historical GHG anchors and SSP values, endpoint clamping, and simplified additive CH4/N2O forcing terms. These require sourced versioned concentration paths, overlap corrections and uncertainty; hard-coded anchors are not a substitute for a documented data series.
- `CO2e` derived by converting total radiative forcing to a CO2-equivalent concentration should be labelled forcing-equivalent CO2 concentration, not emissions-based CO2e.
- `build_dual_ssp_dashboard.py` has cited input checks and a chronological test split, but the autoregressive proxy regression and 0.25 relaxation step are not a validated climate response model. Its outputs are conditional proxy-response experiments, not local temperature forecasts.
- SSPs are conditional scenarios, not probabilistic predictions.

### M02: instrumental baseline
- Annual temperature means and precipitation sums are aggregated from daily records. The `count > 300` gate does not explicitly report missing days or ensure precipitation completeness. Require expected-day coverage and document leap-year/time-zone handling.
- ERA5/ERA5-Land reanalysis is a modern modelled baseline, not direct ancient climate evidence; station comparisons are required where possible.

## 3. Literature comparison and required method upgrades

1. **Speleothem δ18O / δ13C:** Lachniet (2009), Quaternary Science Reviews, DOI 10.1016/j.quascirev.2008.10.021; Parker et al. (2021), Climate of the Past, DOI 10.5194/cp-17-1119-2021; and the 2024 Nature Communications study DOI 10.1038/s41467-024-53422-y show the influence of moisture source, rainout, recharge seasonality, karst/epikarst mixing, cave temperature and kinetic fractionation. Required: archive-specific Proxy System Model (PSM), cave monitoring where available, and site-specific calibration. No universal δ18O-to-temperature coefficient.
2. **Tree-ring reconstruction:** standard dendrochronological standardization/detrending and independent calibration-verification are required. Use correlation, RE, CE, sign tests and residual/autocorrelation diagnostics; consider changing replication and non-stationarity. Reference: Climate of the Past (2021), “Climate indices in historical climate reconstructions”, https://doi.org/10.5194/cp-17-1273-2021.
3. **Proxy-system modelling:** Evans et al. (2013), Quaternary Science Reviews 76, 16–28, DOI 10.1016/j.quascirev.2013.05.019. Model the forward archive/sensor process and total uncertainty before inverse climate reconstruction.
4. **Drought:** SPI must use a fitted precipitation probability distribution and normal-score transform at a declared accumulation period; SPEI uses accumulated climatic water balance (D=P-ET_0) and a fitted distribution (commonly three-parameter log-logistic). Neither index is present in the audited production code. SPEI reference: Vicente-Serrano et al. (2010), DOI 10.1175/2009JCLI2909.1; UCAR Climate Data Guide: https://climatedataguide.ucar.edu/climate-data/standardized-precipitation-evapotranspiration-index-spei.
5. **Reference evapotranspiration / crop water:** use FAO-56 Penman–Monteith ET0 where required meteorological variables exist; do not infer ET0 from temperature-only scaling. FAO-56 equation and data requirements: https://www.fao.org/4/X0490E/x0490e06.htm.
6. **Hydrology:** ECMWF/CEMS notes that GloFAS grid cells do not all represent river segments and that river network and upstream area must be checked; GloFAS is primarily designed for larger catchments. https://confluence.ecmwf.int/spaces/CEMS/pages/242067364/Model+Output. Evaluate with observed gauges where available and report complementary error/flow-regime metrics.
7. **GHG forcing and scenarios:** ΔF_CO2 ≈ 5.35 ln(C/C0) is a useful simplified CO2 forcing approximation, not a complete multi-gas climate response model. IPCC AR6 states scenarios are “what-if” pathways, not predictions: https://www.ipcc.ch/report/ar6/wg1/chapter/chapter-1/. Use versioned SSP concentration/emissions inputs and a documented climate emulator or climate-model ensemble for temperature projections.

## 4. Priority correction plan

### P0 — block misleading outputs (before adding new science)
- Disable legacy edge-clamping interpolation for all scientific paths.
- Remove missing-proxy zero substitutions and make required missingness fail closed.
- Mark outputs using UNKNOWN forcing, uncalibrated coefficients, or synthetic/legacy caches as EXPERIMENTAL / NOT SCIENTIFICALLY VALIDATED.
- Rename crop “yield” outputs to suitability scores unless a validated yield model is implemented.
- Prevent heuristic river-flow scaling from being labelled GloFAS/model discharge.

### P1 — build auditable calibration and uncertainty
- Add source-specific chronology parser contracts and unit/age-convention metadata for each proxy.
- Add archive-specific PSM/transfer functions; fit only on verified instrumental overlap and retain coefficients, residuals and uncertainty.
- Add dendrochronology standardization/replication checks and RE/CE verification.
- Add bootstrap or Bayesian propagation of proxy, age-model and calibration uncertainty.
- Add strict independent validation: rolling-origin, leave-one-site/proxy-out and pseudoproxy experiments.

### P2 — implement domain indices and physical models
- Add SPI and SPEI with declared accumulation windows, distribution-fit diagnostics and valid reference periods.
- Add FAO-56 Penman–Monteith ET0 and a unit-consistent crop water balance where full inputs exist.
- Add catchment-aware GloFAS extraction and gauge comparison; do not synthesize discharge from precipitation ratios.
- Replace legacy forcing profile with versioned NOAA/NASA/WDCC source files and explicit unit/calendar transformations.
- Keep SSP scenario analysis separate from forecast skill.

### P3 — release gates
- Run deterministic tests on known published fixtures and test edge coverage/missingness.
- Verify reproducibility from dataset checksums, code commit, parameters and run manifest.
- Publish per-module status: implemented, tested, independently validated, or blocked.
- Do not merge to main or deploy until scientific and software release gates pass.

## 5. Changes made in this audit
- Created branch `audit/formula-method-review-2026-12-12` from main.
- Added this read-only audit report.
- No production equations, source data, outputs or main branch files were changed.
- No merge or deployment performed.

## 6. Main references
- Lachniet, M.S. (2009). https://doi.org/10.1016/j.quascirev.2008.10.021
- Parker, S.E. et al. (2021). https://doi.org/10.5194/cp-17-1119-2021
- Evans, M.N. et al. (2013). https://doi.org/10.1016/j.quascirev.2013.05.019
- Vicente-Serrano, S.M. et al. (2010). https://doi.org/10.1175/2009JCLI2909.1
- FAO-56, Chapter 2: https://www.fao.org/4/X0490E/x0490e06.htm
- IPCC AR6 WGI Chapter 1: https://www.ipcc.ch/report/ar6/wg1/chapter/chapter-1/
- ECMWF/CEMS GloFAS model output guidance: https://confluence.ecmwf.int/spaces/CEMS/pages/242067364/Model+Output
