# UzPaC — Integrated physics/mathematics remediation

**Date:** 2026-12-12  
**Base branch:** main  
**Base commit:** 234179a5de340323de2306d806f2af47b493cc68  
**Working branch:** remediation/scientific-formula-runtime-gates-2026-12-12  
**Scope:** combine the formula audit and the first safe remediation pass in one branch. This report is an engineering/scientific status record, not a validation certificate.

## 1. Executive result

The Phase-2 audit registered 36 formula/method families. This integrated pass adds 8 Phase-3/Phase-4 method records (calibration-only tree-ring detrending, EPS chronology, OLS calibration, blocked validation, Ebisuzaki/BH significance, RE/CE, CRPS and PAGES2k-to-grid mapping), bringing the registry to 44. The registry does not contain a formula with status SCIENTIFICALLY_VERIFIED. The key deficiencies are not algebra mistakes that can be repaired by substituting constants: they are missing proxy-specific calibration, incompatible proxy construction, chronology uncertainty, dimensional mismatches, unverified forcing provenance, and non-independent evaluation.

This remediation therefore does two things:

1. Adds a central runtime policy that blocks registered formulas from scientific reconstruction unless their status is explicitly SCIENTIFICALLY_VERIFIED.
2. Wires that policy into the known legacy reconstruction, calibration, hydrology/agro, GHG/scenario and composite output entrypoints, while removing one import-time data-write side effect.

No scientific coefficient was replaced. No source measurements, proxy files, caches, or result datasets were edited or deleted. This avoids inventing substitute parameters or silently changing the scientific meaning of existing results.

## 2. Implemented changes

### 2.1 Central formula policy

New module: uzpac/science/formula_policy.py.

- Reads data/formula_registry.json as the source of truth.
- Allows scientific reconstruction only when every requested formula has status SCIENTIFICALLY_VERIFIED.
- Blocks unregistered formula IDs, malformed/missing registry files, unverified, restricted, exploratory, validation-only, baseline-only and synthetic formula classes.
- Fails closed: registry failure cannot silently allow a reconstruction.

### 2.2 Runtime-gated calculation paths

The gate was added to these output paths:

- ML/master/multi-proxy/seasonal reconstructions.
- Legacy paleo query, feels-like and agro-paleo calculations.
- Site paleo analyzer and historical-era reconstruction script.
- Crop suitability and crop-water evaluation.
- 220-site calibration, full 220-site calibration and the leakage-prone calibration/export utility.
- Meteorological proxy calibration and full-record tree-ring integration.
- Multi-gas forcing, PRIMAP forcing/scenario and emissions-to-climate calculations.
- CO2-scaled proxy forecast scripts, Holocene composite, dual-SSP dashboard and GDD/PET agroclimate heuristic.

The exact guarded entrypoints are recorded in data/formula_registry.json. The policy does not claim that every possible external caller or unreviewed one-off script is guarded; any newly discovered output path must be added to the registry and regression suite.

### 2.3 Import-time side effect removed

In integrate_all_external_sources.py, importing the module previously loaded external proxy files and wrote data/integrated_external_proxies.json. This write is now under the explicit CLI entry point. Importing the module is read-only.

### 2.4 API behavior and syntax corrections

- ScientificFormulaBlocked is mapped to the stable API error scientific_input_unavailable (HTTP 422), rather than being reported as an unexpected server failure.
- Expanding the CI compile scope exposed pre-existing Python 3.11 f-string syntax errors in paleo_query.py, paleo_feels_like_system.py, reconstruct_historical_era.py, calibrate_uzb_meteo.py, integrate_treerings.py and multi_proxy_paleo_engine.py. Their output-header formatting was changed to str.format; no scientific calculation was changed by these syntax fixes.

### 2.5 Regression tests

New tests cover:
- blocking unverified isotope-to-temperature transfer;
- blocking exploratory and validation-only formulas as reconstruction equations;
- fail-closed behavior for unknown formula IDs and missing registries;
- public legacy entrypoints rejecting unsupported scientific calculations;
- no cache creation when importing integrate_all_external_sources.

## 3. Scientific decisions retained from the audit

| Formula family | Decision |
|---|---|
| δ18O to temperature/precipitation | Block until archive/site/season-specific calibration and independent validation exist |
| Artificial lake_p / Issyk-Kul composite | Block; cave records are not a lake archive |
| δ13C biological/vegetation score | Block as quantitative vegetation or productivity estimate until a proxy-system calibration exists |
| Tree-ring fixed climate coefficients | Block until species/site/season calibration and chronology QC are available |
| Seasonal fixed coefficients | Block until seasonally resolved calibration exists |
| Distance-only proxy weights | Block as scientific proxy weighting; distance is not proxy skill |
| River discharge scaling | Block until catchment water balance and gauge validation exist |
| Crop-water mm + m3/s expressions | Block because the dimensions are incompatible without area/time conversion |
| ET0 temperature multiplier / fixed PET | Block as physical ET0/PET; FAO-56 requires the relevant meteorological variables |
| Soil bonitet / crop suitability scores | Exploratory only; not ancient measured soil or crop yield |
| GHG emissions-to-concentration chain | Block until a documented carbon-cycle and climate-response model is used |
| Synthetic CO2/proxy scenarios | Test/demo only; not a climate forecast |

## 4. Work that cannot be scientifically completed from the repository alone

The following cannot be responsibly solved by editing constants:

1. **Speleothem calibration:** matched cave dripwater, precipitation-isotope and carbonate monitoring; cave temperature/humidity; seasonal recharge; archive-specific response functions; analytical measurement error.
2. **Chronology:** original age-depth model method, posterior age-depth draws or cross-depth covariance, and explicit uncertainty interpretation for each archive.
3. **Tree rings:** the repository already has separate Phase-3 exploratory calibration pipelines for four raw-RWL Picea sites and 13 Kyrgyz PAGES2k v2.0.0 trsgi series, with 1959–1980 calibration and 1981–2005 holdout, plus Phase-4 blocked back-test protocols. These are reproducible experiments, not production-approved transfer functions. Remaining needs include source/site reconciliation, chronology statistics and archive-specific independent scientific review.
4. **Hydrology:** catchment boundary/area, runoff and routing parameters, snow/glacier melt, storage, abstractions and observed gauge series.
5. **Agroecology:** site/period soil profiles, crop-specific parameters, water-delivery assumptions and a validated distinction between suitability and yield.
6. **GHG scenarios:** versioned concentration and emissions data, carbon-cycle uptake/airborne fraction, and a documented climate-response model.
7. **Independent comparison:** regional reconstructions with matching variable, time interval, spatial domain and seasonal meaning.

Until these evidence requirements are met, the correct remediation is to block quantitative scientific claims rather than manufacture coefficients.

## 5. Validation status

- Static formula registry: 44 formula/method groups in this branch (36 Phase-2 families plus 8 Phase-3/Phase-4 extensions).
- Runtime gate: implemented on the entrypoints listed above.
- Import-time write: removed from module import path.
- Source data changes: none.
- Coefficient changes: none.
- Independent paleoclimate validation: not established. Existing Phase-3/4 tree-ring experiments are limited to their documented modern overlap and do not approve a millennial transfer function.
- Scientific reconstruction status: blocked where required formula families remain unverified.
- CI: pending for this remediation branch at the time this report was written.
- Merge to main / Render deployment: not performed.

## 6. Required acceptance checks before merge

1. Run the full GitHub Actions scientific-validation workflow on this branch.
2. Confirm all new runtime-policy tests and existing regression tests pass.
3. Check that the app reports blocked scientific calculations as a clear unavailable/unvalidated analysis, not as a server crash.
4. Confirm no import path writes caches or result files.
5. Review the exact branch diff for unintended source/data changes.
6. Merge only after CI and diff review; do not deploy automatically as a claim of scientific validation.

## 7. Final interpretation

This branch is a combined audit-and-remediation step: it converts the existing audit classifications into enforceable fail-closed behavior for known calculation entrypoints and fixes a module import side effect. It does not claim that the paleoclimate transfer functions have been calibrated or that UzPaC has passed independent scientific validation. That requires new primary evidence and independent data, not a code-only adjustment.
