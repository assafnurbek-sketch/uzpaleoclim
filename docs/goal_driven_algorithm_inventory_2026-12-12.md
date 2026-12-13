# Goal-driven algorithm inventory — 2026-12-12

**Repository snapshot:** `main` at `6a9ba90fe4a4a83411f0766f01decec0cf2be34b`  
**Audit branch:** `integration/goal-driven-foundation-2026-12-12`  
**Purpose:** inventory the algorithms that are actually present in the repository and separate implemented code from scientifically unvalidated heuristics and future proposals.

This is a code inventory, not a validation certificate. A function existing or passing a software test does not establish that its output is a valid climate reconstruction.

## 1. Inventory scope and evidence

The inspected repository tree contains 1,123 tracked files: 126 Python, 361 CSV, 497 JSON, 83 HTML, 30 TXT, one YAML, one TOML, four GeoJSON, one XLSX, two JS, two PYC, two DS_Store, one shell script, one gitignore and ten Markdown files. The recursive Git tree was complete (not truncated).

Primary calculation paths inspected:

- `paleo_master_cli.py`, `multi_proxy_paleo_engine.py`, `seasonal_paleo.py`
- `ml_paleo_ensemble.py`, `predict_baseline.py`, `core_calibration_220.py`
- `build_holocene_composite.py`, `holocene_bins.py`
- `integrate_all_external_sources.py`
- `uzpac/science/shared_proxy_methods.py`, `uzpac/science/tree_ring_features.py`
- `provenance_runtime.py`
- Relevant tests under `tests/`

Legacy one-off scripts and every data file have not yet been mathematically audited line by line. Their presence is recorded by the repository inventory; the formula review below focuses on active/central analysis paths and named utilities. Any claim beyond those inspected paths remains pending.

## 2. Implemented calculations and algorithms

### 2.1 Chronology, binning and proxy normalization

| Code path | Implemented operation | Formula / behavior | Scientific status |
|---|---|---|---|
| `paleo_master_cli.py::load_cave_group`, `multi_proxy_paleo_engine.py::load_cave_group` | Convert chronology and bin | Kesang `age_bp * 1000`; Tonnel'naya `age_bp * 1`; `CE = 1950 - age_BP`; round to requested time step | Conversion is explicit in code, but each source's original age convention and uncertainty still need source-by-source verification |
| Same | Per-file centering | `x' = x - mean(x_file)` | Removes each file's absolute mean; can erase between-record level differences and does not by itself calibrate a proxy |
| Same | Bin aggregation | Arithmetic mean of all values assigned to a bin | Does not weight by analytical error, chronology probability, sampling density or within-bin age uncertainty |
| `build_holocene_composite.py` | Holocene composite | Per-source mean-centering, 100-year rounding, arithmetic mean across available values | Exploratory composite; no chronology uncertainty or proxy-specific sensitivity model |

### 2.2 Shared spatial weights and interpolation

In `uzpac/science/shared_proxy_methods.py`:

- `haversine_km` computes great-circle distance using the Haversine formula and a fixed Earth radius.
- `interpolate_forcing` performs piecewise linear interpolation between adjacent anchors and rejects out-of-coverage requests.
- `compute_proxy_weights` calculates inverse-distance weights proportional to `1 / distance^1.5`; the Issyk-Kul term also receives a hard-coded multiplier of `0.65`, then weights are normalized to sum to one.

**Audit finding:** Haversine distance is mathematically appropriate for geographic distance, but distance-only weights are not a proxy calibration model. The `1.5` exponent and `0.65` multiplier require independent justification and sensitivity analysis. Geographic proximity does not establish common climate sensitivity, seasonality, chronology quality or hydrological connection.

The strict interpolation helper is preferable to edge clamping. Linear interpolation is only defensible across gaps where the archive's sampling resolution and process justify it; a global maximum-gap rule and uncertainty propagation are not yet established in the inspected helper.

### 2.3 Cave isotope composite and climate transforms

In `paleo_master_cli.py`, `multi_proxy_paleo_engine.py` and the ML feature builder:

```python
lake_proxy = 0.6 * d18O_Kesang + 0.4 * d18O_Tonnel_naya - 0.15 * d13C_Kesang
composite_d18O = w_KS * d18O_KS + w_TON * d18O_TON + w_ISS * lake_proxy
composite_d13C = (w_KS + 0.5*w_ISS) * d13C_KS + (w_TON + 0.5*w_ISS) * d13C_TON
```

The variable called `lake_proxy` is constructed from the two cave records and Kesang carbon isotope; it is not an independent Issyk-Kul lake measurement. The constants 0.6, 0.4, 0.15 and 0.5 are not demonstrated as calibrated proxy-system coefficients in the inspected code.

The master engine uses a 1950 CE reference for its oxygen-isotope anomaly. The Tonnel'naya and Kesang records do not all necessarily cover 1950; strict interpolation correctly blocks unsupported reference years rather than clamping. A supported reference interval or a calibrated model is required before this transform can run.

The current empirical transforms include:

- `k_prec = -32 * (baseline_precip / 594.1)`
- `dt_volc = -1.65 * (volcanic_AOD - 0.02)`
- `dt_solar = 0.45 * (solar_TSI - 0.20)` in the multi-proxy path (different coefficient/offsets occur in other engines)
- `tree_temperature_adjustment = 0.28 * tree_ring_z`
- `tree_precip_adjustment = 22 * tree_ring_z * (baseline_precip / 594.1)`
- Temperature and apparent-temperature transforms use engine-specific multipliers on the composite isotope anomaly and forcing terms.
- Precipitation is bounded below by an engine-specific constant (for example 20 mm).

These are implemented heuristic transfer equations, not validated Proxy System Models. Coefficients differ between engines; no source-backed calibration, residual model, parameter uncertainty or independent transfer validation was found in the inspected calculations. Do not interpret outputs as measured local temperature or precipitation.

### 2.4 Hydrology, soil and crop scores

In `integrate_all_external_sources.py`:

- GloFAS daily discharge is averaged arithmetically after checking source URL, product, version, units, coordinates, temporal coverage and SHA-256.
- Missing/unverified GloFAS cache blocks rather than using the former synthetic or fixed 45 m³/s default.
- River discharge in the master workflow is scaled from baseline discharge by precipitation ratio and an additional Guliya term, then floored at a positive minimum. This is an empirical proxy, not a catchment water-balance or routed hydrological model.
- Soil bonitet combines capped SOC, clay-optimum and pH-optimum scores with fixed weights. It is an empirical heuristic; the scoring function has no local measured-soil calibration in the inspected path.
- Crop suitability combines a triangular-like temperature fit and capped effective-water fit, with fixed crop temperature and precipitation requirements. The result is a 0–100 suitability score, not yield in mass/area units.

Keep soil/crop/hydrology outputs labelled MODELLED or heuristic. A crop suitability score must not be presented as crop yield or proof of historical cultivation.

### 2.5 Seasonal reconstruction

In `seasonal_paleo.py` the code calculates a cave-isotope composite and applies four different hand-coded seasonal sensitivity equations for winter, spring, summer and autumn. It then applies fixed multipliers to seasonal mean, minimum, maximum and extreme values.

The code's comments describe these coefficients as seasonal physical sensitivities, but the inspected implementation does not supply independent seasonal calibration evidence or source-specific Proxy System Models for those values. In addition, the inspected main-branch code uses a centered tree-ring window and neutral zero values when tree-ring or Guliya data are missing; it falls back to the embedded solar/forcing table when the solar series is absent. Those paths must be corrected or blocked before scientific use. Annual proxy information alone cannot establish seasonal extrema.

### 2.6 ML ensemble

In `ml_paleo_ensemble.py`:

- Custom pure-Python decision-stump trees feed a Random Forest (45 trees), Gradient Boosting (40 estimators, learning rate 0.08) and Gaussian Process (RBF kernel, length scale 2.2, noise 0.25).
- Features: composite cave d18O, composite cave d13C, tree-ring value, Guliya isotope anomaly, volcanic AOD and solar TSI.
- Standardization is fitted on training data for the validation split; the final deployment models are refitted on the complete calibration interval.
- The validation is a single chronological 80/20 holdout over the available 1950–2006 calibration years; reported metrics include MAE and RMSE for temperature and precipitation.
- The three model predictions are combined with equal one-third weights.

The code requires cave proxies, tree rings, Guliya and solar data rather than silently making missing ML features zero. The tree-ring feature uses a trailing window in the current shared feature path, and tests assert invariance to later tree-ring observations.

**Limitations:** a single chronological holdout is not blocked cross-validation, spatial validation, leave-one-proxy-out validation or independent verification. Equal model weights are not skill-calibrated. The custom GP's returned spread is model-specific and is not total reconstruction uncertainty. The ensemble inherits the questionable cave-composite and forcing coefficients above. Do not claim predictive skill until it beats climatology and persistence on the same held-out years and passes independent validation.

### 2.7 Site calibration utility

In `core_calibration_220.py`:

- Selects the nearest available ERA5 cache by squared latitude/longitude differences, or uses a global average when coordinates/series are unavailable.
- Compares model estimates with a forward 10-year average of ERA5 values.
- Calculates bias, MAE, RMSE and percentages within 0.5°C / 1.0°C.
- Estimates a bias correction using years through 1990 when available.

**Audit finding:** the forward 10-year verification window uses years after the prediction's nominal year, so it is not suitable as a causal one-year forecast validation without redefining the target. If no pre-1990 training pairs exist, the code estimates bias from all available pairs, contaminating evaluation. Nearest-cell matching ignores longitude scaling, CRS, elevation and spatial representativeness; global fallback must not be described as site calibration. This utility requires redesign before its scores are used as evidence of skill.

### 2.8 Simple CO2 scenario utility and synthetic demo

- `predict_baseline.py` takes the mean historical step change in an `avg` column and scales it by a future CO2 ratio relative to the last ratio. This is a linear proportional heuristic, not a radiative-forcing or climate-response model; no units or physical model link are established by this script.
- `holocene_bins.py` generates random Gaussian-noise values around a sine wave and bins them. This is a synthetic demonstration/test pattern, not a paleoclimate dataset or scientific reconstruction.

## 3. Existing validation and software controls

Present on `main`:

- Unit tests for shared forcing interpolation, distance symmetry, weight normalization and tree-ring future leakage.
- Fail-closed tests for missing/out-of-range proxies, forcing, GloFAS and unverified soil caches.
- Tests for synthetic fallback deactivation and source-file preservation.
- Provenance recorder with dataset/source events, SHA-256, missing-source, fallback and interpolation event types.
- Repository CI includes supported-runtime compilation, unit tests, JSON Schema checks and linting for the selected foundation modules.

These controls are valuable, but they do not prove scientific calibration or reconstruction accuracy.

## 4. Priority defects to resolve before scientific output

1. **P0 — unsupported empirical coefficients:** isolate the current composite and climate-transfer equations as legacy/unvalidated; do not silently replace them with new coefficients.
2. **P0 — incomplete missing-data behavior:** remove zero/neutral substitution and cross-source fallback from all production paths, including seasonal and legacy multi-proxy paths.
3. **P0 — chronology and interpolation:** preserve age uncertainty; reject unsupported reference years and excessive interpolation gaps; distinguish retrospective interpolation from causal forecast inputs.
4. **P1 — validation:** add climatology and rolling persistence on the exact same chronological holdout; add blocked temporal, leave-one-site-out and leave-one-proxy-out evaluation.
5. **P1 — proxy calibration:** calibrate each archive independently against overlapping instrumental/reanalysis data and its seasonal/physical response; never treat δ18O or δ13C as direct local temperature/rainfall.
6. **P1 — uncertainty:** propagate chronology and analytical uncertainty, calibration residuals and model uncertainty; validate interval coverage.
7. **P2 — spatial/hydrology:** replace degree-space nearest-neighbour shortcuts with CRS-aware spatial matching and catchment-aware river validation.
8. **P2 — archaeology integration:** connect archaeobotanical finds to context/sample/chronology records; do not use crop suitability as evidence of cultivation.

## 5. Goal-aligned algorithm proposals (not yet implemented here)

| Proposed algorithm | Problem it solves | Required preconditions / acceptance |
|---|---|---|
| Archive-specific Proxy System Models and Bayesian hierarchical multi-proxy reconstruction | Different archives have different sensitivity, noise, seasonality and site effects | Verified proxy metadata, overlapping calibration data, physically justified forward models, posterior predictive checks and independent proxy/site validation |
| Monte Carlo age-model / chronology propagation | Dating uncertainty shifts proxy observations in time | Source age uncertainties or age-depth ensembles; preserve each draw and report age-induced uncertainty separately |
| Gap-aware interpolation and state-space / Gaussian Process models | Linear interpolation across long gaps creates false precision | Declared maximum gap, process assumptions, held-out gap reconstruction tests, uncertainty calibration; no extrapolation by default |
| Climatology and rolling persistence benchmarks | Establish whether ML adds predictive value | Same target, exact holdout, units and period as candidate models |
| Blocked temporal CV, leave-one-site-out and leave-one-proxy-out | Detect temporal leakage and site/proxy dependence | Grouped folds respecting chronology and spatial dependence; preprocessing fit only within training folds |
| Skill-weighted or Bayesian model averaging | Avoid arbitrary equal weights and represent model spread | Independent out-of-sample skill and calibrated predictive distributions; otherwise retain separate model outputs |
| SPI/SPEI for modern hydroclimate only | Standardized drought diagnostics | Correct precipitation/PET inputs, reference period, distribution fit, missing-data policy and regional validation; not a direct paleoclimate proxy |
| Archaeobotanical evidence graph | Relate plant remains to site, context, sample, taxon, chronology and method | Actual excavation/sample records and source metadata; archaeological evidence remains separate from climate calibration unless justified |

## 6. Scientific decision rules

- Preserve raw files and their history. Never bulk-delete candidate caches or source records.
- Unknown or synthetic inputs cannot silently enter observed/proxy calibration.
- A passing software test is not a scientific validation result.
- Keep retrospective reconstruction and causal forecasting/backtesting as separate modes. Retrospective interpolation may use bracketing observations only when chronology and gap assumptions are defensible; causal validation may not use future observations.
- Do not use the legacy coefficients as calibrated truth. Until replaced or independently justified, affected outputs must be marked exploratory/blocked.
- No new model is added merely to increase the number of algorithms. Each addition must resolve a documented scientific gap and have tests plus independent validation.

## 7. Next audit stage

The next stage is mathematical and methodological validation of the formulas above, including unit/scale/chronology checks and failure modes. Then compare accepted methods with primary literature and standards. Implementation of new algorithms must remain separate from this inventory and must not overwrite raw evidence.
