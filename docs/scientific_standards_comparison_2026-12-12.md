# Scientific standards comparison — UzPaC goal-driven audit

**Date:** 2026-12-12  
**Code baseline:** `main` at `6a9ba90fe4a4a83411f0766f01decec0cf2be34b`  
**Status:** literature comparison and design decisions; not a claim that the current models pass scientific validation.

## 1. Correct scientific framing

The repository's main scientific task is retrospective paleoclimate reconstruction from heterogeneous archives, with a modern instrumental/reanalysis overlap used for calibration and validation. It is not the same task as an operational seasonal forecast. Coupled atmosphere–ocean–land forecast systems such as NOAA CFSv2 are useful examples of why climate drivers and interactions matter, but their architecture is not a direct substitute for proxy-system reconstruction.

For UzPaC, the primary methodological sequence should be:

1. establish what each archive measures and how the climate signal is transformed into the measured proxy;
2. preserve its own chronology, units, uncertainty and temporal resolution;
3. calibrate archive-specific forward/observation models where modern overlap exists;
4. combine proxy evidence through a statistical model that retains archive-specific sensitivities and errors;
5. validate against withheld years, independent sites and independent proxy types;
6. propagate chronology, measurement, calibration and model uncertainty to the final reconstruction.

## 2. Literature comparison by project gap

### 2.1 Proxy interpretation and δ18O/δ13C

**Literature standard.** Evans et al. (2013) define a Proxy System Model (PSM) as the forward/mechanistic processes by which an environmental forcing is recorded by a sensor and then observed in an archive. PSMs support signal interpretation, hypothesis testing and data–model comparison, including uncertainty estimation. Lachniet (2009) reviews the many controls on speleothem δ18O across atmosphere, soil, epikarst and cave processes. Parker et al. (2021) show the value of a data–model approach to interpreting speleothem oxygen isotopes. Global drip-water evidence also demonstrates that seasonal recharge and temperature regime can alter how cave drip-water δ18O represents precipitation.

**Comparison with UzPaC.** The current code constructs a pseudo-lake value from Kesang and Tonnel'naya cave values and applies fixed isotope-to-temperature/precipitation coefficients. It does not contain a source-backed archive-specific PSM or independent calibration for those coefficients. δ18O can reflect precipitation source, transport, rainout, amount, temperature, recharge seasonality and cave processes; δ13C has its own environmental and cave controls. A single universal conversion is therefore not supported.

**Decision.** Preserve original δ18O and δ13C series separately. Do not use the pseudo-lake composite as independent Issyk-Kul evidence. Treat current climate transfer equations as exploratory/blocked until an archive-specific calibration or PSM is implemented and validated. Use modern precipitation isotope / cave monitoring data where available; do not assume a Central Asian cave's seasonal response from a global mean.

### 2.2 Multi-proxy integration and Bayesian inference

**Literature standard.** The Joint Proxy Inversion framework (Dee et al., 2020) couples proxy models with environmental time-series models in a Bayesian hierarchical model, then infers the climate history and model parameters jointly using MCMC. It is specifically designed for heterogeneous proxy systems and uncertainty-aware multi-proxy integration.

**Comparison with UzPaC.** The current code combines cave isotopes, tree rings, Guliya and forcing using fixed linear coefficients and geographic-distance weights. These weights do not represent archive sensitivity, measurement precision, chronology uncertainty or spatial correlation. A weighted arithmetic mean can hide disagreements between archives.

**Decision.** The target architecture should be a Bayesian hierarchical model with archive-specific observation equations, archive/site effects, chronology uncertainty and residual error. Begin with a transparent prototype and prior predictive checks. Do not force all archives into a single composite before their individual responses are understood. Where a Bayesian model is not yet feasible, publish separate proxy records and an explicitly exploratory composite rather than claiming a calibrated reconstruction.

### 2.3 Chronology and age uncertainty

**Literature standard.** Joint inferential work on palaeoclimate data and age models (2019, Proceedings of the Royal Society A) shows that a multi-stage workflow which first fixes age estimates and then calibrates/selects a climate model can give misleading conclusions. Sampling age-model posterior distributions and carrying them through the climate inference is preferable; in some settings joint inference is needed.

**Comparison with UzPaC.** Cleaned cave CSVs currently used by the legacy engines do not carry the full original age uncertainty. Binning and interpolation are then applied to point ages, so the resulting time axis appears more certain than the source chronology supports.

**Decision.** Reconnect age uncertainty to each proxy measurement using exact source identifiers/depths and explicit verification status. Implement Monte Carlo age-model realizations (or a joint age–climate model where data support it), rerun the reconstruction over each realization, and report age-induced uncertainty separately. Never manufacture uncertainty for unmatched rows.

### 2.4 Interpolation, gaps and causal validation

**Literature standard.** Linear interpolation is a numerical method, not evidence that the underlying climate/proxy process was linear over every gap. A defensible reconstruction must account for sampling resolution, age uncertainty and gap size. Retrospective reconstruction may use observations on both sides of a target date if the scientific question allows it; a causal forecast/backtest may only use information available at the forecast origin.

**Comparison with UzPaC.** Some current paths now reject out-of-range extrapolation, but other paths have edge clamping, arbitrary interpolation across long intervals, or centered tree-ring windows that include future observations. A single interpolation policy is not sufficient for both retrospective and causal modes.

**Decision.** Provide two explicit modes: `retrospective_reconstruction` (bracketing observations permitted subject to chronology/gap policy) and `causal_forecast_validation` (no future endpoint, centered window or future-derived preprocessing). Set source-specific maximum gaps only after resolution and chronology review; report the endpoints and method for every interpolated value. Prefer a state-space/GP approach only when assumptions and uncertainty are testable.

### 2.5 Forecast verification and baseline skill

**Literature standard.** WMO verification guidance requires comparison against climatology-based reference forecasts; the forecast and reference must be verified against the same analysis. WMO hydrological verification guidance discusses climatology and persistence benchmarks and probabilistic scores such as Brier Score and CRPS. GloFAS verification uses discharge observations and modified Kling–Gupta efficiency, with correlation, bias ratio and variability ratio components.

**Comparison with UzPaC.** The main ML path reports one chronological 80/20 holdout with MAE/RMSE, but does not yet compare it with climatology and persistence on exactly the same holdout. There is no complete blocked temporal, leave-one-site-out, leave-one-proxy-out or pseudoproxy validation programme.

**Decision.** Add zero-dependency climatology and rolling one-step persistence baselines using the exact same years, target, units and missingness as the ML holdout. Add blocked temporal CV, leave-one-site-out and leave-one-proxy-out tests. For probabilistic outputs, evaluate interval coverage and proper scores such as CRPS where distributions are available. Do not claim skill because a model has low in-sample error or because it beats no baseline.

### 2.6 Hydrology and spatial matching

**Literature/operational standard.** ECMWF/CEMS notes that GloFAS discharge is represented in model grid boxes, not every grid box corresponds to a real river segment, and users must inspect the upstream area of the selected grid cell. GloFAS verification compares simulations with river-discharge observations and reports KGE′ components.

**Comparison with UzPaC.** The current GloFAS cache validator checks important metadata and hashes, but coordinate proximity alone does not demonstrate that the cell represents the archaeological site's river. The master engine scales discharge by precipitation ratios and an isotope term rather than routing a catchment water balance.

**Decision.** Require river-network identity and upstream catchment matching, then compare modelled discharge with GRDC/national gauge observations where available. Keep discharge (m³/s), runoff depth (mm) and catchment area separate. Validate with KGE/KGE′, NSE where appropriate, bias, seasonal/low-flow diagnostics and missing-day coverage. Until then, block river-derived outputs rather than infer flow from rainfall alone.

### 2.7 Soil, ET0 and crop-water calculations

**Scientific standard.** FAO-56 recommends the Penman–Monteith reference evapotranspiration equation, which requires radiation, soil heat flux, temperature, wind and vapour-pressure terms (or documented approximations when some variables are unavailable). ET0 is a depth per time (e.g. mm/day); precipitation and ET0 must be aggregated to the same period before forming a ratio. River discharge in m³/s cannot be added to precipitation depth in mm without catchment area and time conversion.

**Comparison with UzPaC.** One current pathway adjusts baseline ET0 using a fixed temperature multiplier, and crop scoring adds discharge-derived terms directly to precipitation or score values. The code labels some soil scores as bonitet but does not show local profile calibration.

**Decision.** Use FAO-56 ET0 where required meteorological inputs exist; otherwise use a named, validated limited-data method and report its limitations. Convert discharge to catchment water depth only with an explicit area/time balance. Keep soil property predictions distinct from field measurements and calibrate any bonitet score against local soil profiles. Crop suitability must remain distinct from potential yield.

## 3. Prioritized algorithm roadmap

| Priority | Algorithm / work package | Required data | Acceptance test |
|---|---|---|---|
| P0 | Strict, gap-aware proxy interpolation and no-zero missingness | Proxy series with units, chronology and coverage | Empty/out-of-range/too-long gaps fail closed; interpolation bounds and provenance recorded |
| P0 | Archive-specific proxy observation models | Source-specific proxy metadata and modern overlap | Coefficients fitted and tested on withheld observations; residuals and uncertainty reported |
| P1 | Climatology + rolling persistence baselines | Same annual/seasonal target and years as ML holdout | ML skill reported relative to both baselines on identical holdout |
| P1 | Blocked temporal / leave-site-out / leave-proxy-out validation | Multiple years, sites and independent proxy records | No leakage; each fold preserves time/site/proxy separation |
| P1 | Monte Carlo chronology propagation | Source age uncertainty / age-depth ensembles | Reconstruction distribution changes across age realizations; interval coverage reported |
| P1 | Bayesian hierarchical multi-proxy reconstruction | Calibrated archive-specific observation models | Posterior predictive checks, convergence diagnostics, independent validation |
| P2 | GloFAS catchment-aware verification | River network, upstream area, gauges, units | KGE′ components, bias, seasonal and low-flow validation |
| P2 | FAO-56 ET0 / consistent crop water balance | Radiation, temperature, humidity, wind, elevation, crop coefficients, basin area | Unit tests plus independent station/agronomic validation |
| P2 | Archaeobotanical evidence graph | Context-level Axsikent/Qanqa sample and taxon records | Provenance, stratigraphic/date uncertainty and taxonomic confidence retained |

## 4. References

1. Evans, M. N., Tolwinski-Ward, S. E., Thompson, D. M. & Anchukaitis, K. J. (2013). “Applications of proxy system modeling in high resolution paleoclimatology.” *Quaternary Science Reviews* 76, 16–28. https://doi.org/10.1016/j.quascirev.2013.05.026
2. Lachniet, M. S. (2009). “Climatic and environmental controls on speleothem oxygen-isotope values.” *Quaternary Science Reviews* 28, 412–432. https://doi.org/10.1016/j.quascirev.2008.10.021
3. Parker, S. E. et al. (2021). “A data–model approach to interpreting speleothem oxygen isotope records from monsoon regions.” *Climate of the Past* 17, 1119–1138. https://doi.org/10.5194/cp-17-1119-2021
4. Dee, S. G. et al. (2020). “Joint inversion of proxy system models to reconstruct paleoenvironmental time series from heterogeneous data.” *Climate of the Past* 16, 65–78. https://doi.org/10.5194/cp-16-65-2020
5. “Quantifying age and model uncertainties in palaeoclimate data and dynamical climate models with a joint inferential analysis” (2019). *Proceedings of the Royal Society A*. https://doi.org/10.1098/rspa.2019.0129
6. McClelland, H. L. O. et al. (2021). “Statistical Uncertainty in Paleoclimate Proxy Reconstructions.” *Geophysical Research Letters* 48, e2021GL092773. https://doi.org/10.1029/2021GL092773
7. World Meteorological Organization (2025). *Guidelines on the Verification of Hydrological Forecasts*, WMO-No. 1364. https://library.wmo.int/
8. ECMWF/CEMS. “GloFAS hydrological performance verification methodology.” https://confluence.ecmwf.int/spaces/CEMS/pages/738057284/
9. ECMWF/CEMS. “Model Output — River discharge.” https://confluence.ecmwf.int/pages/viewpage.action?pageId=400501522
10. Allen, R. G., Pereira, L. S., Raes, D. & Smith, M. (1998). *Crop Evapotranspiration: Guidelines for Computing Crop Water Requirements*, FAO Irrigation and Drainage Paper 56. https://www.fao.org/4/x0490e/x0490e00.htm
11. NOAA/NCEP. “Climate Forecast System Version 2 (CFSv2) Operational Forecasts.” https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc:C00877

## 5. Final comparison conclusion

The repository already has useful engineering foundations: strict in-range interpolation in selected paths, source/hash validation, fail-closed cache checks, provenance events, ML train-only standardization and a trailing tree-ring feature for ML. The scientific method layer remains incomplete.

The next development should not add a generic “more powerful” ML algorithm. It should first make the existing evidence scientifically interpretable: preserve each proxy independently, reconnect chronology uncertainty, stop invalid unit combinations and missing-value defaults, and prove that any reconstruction beats simple baselines on independent data. Bayesian hierarchical integration becomes meaningful only after those source-specific observation models are defensible.
