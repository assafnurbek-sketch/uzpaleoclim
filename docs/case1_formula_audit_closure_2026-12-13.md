# UzPaC — Case 1 yopilish hisoboti va Case 2 qabul mezonlari

**Sana:** 2026-12-13  
**Repository:** `assafnurbek-sketch/uzpaleoclim`  
**Audit branch:** `case1/formula-audit-closure-2026-12-13`  
**Audit snapshot:** `main@170d8b6869f6501c4e46a0c3da2a937550cf78fa`  
**Maqom:** formula inventarizatsiyasi va statik matematik/fizik/metodologik audit yopildi; ilmiy rekonstruksiya tasdiqlanmadi.

## 1. Yakuniy qaror

48 ta formula/metod yozuvi tekshiruv reyestrida jamlangan. Har bir yozuvga Case 2 da kerak bo‘ladigan ma’lumot, kalibrlash, validatsiya va qabul shartlari kiritildi.

**48 tadan ilmiy tasdiqlangan formula: 0.** Bu ataylab 0: koddagi algebra yoki testning o‘tishi paleoiqlim transfer funksiyasini ilmiy tasdiqlamaydi. Formulalarning statuslari dalilsiz ko‘tarilmadi; invalid dimensional/proxy konstruktsiyalar, leakage va sintetik demo yo‘nalishlari blokda qoladi.

## 2. Bajarilgan ishlar

1. **48 formula inventari:** registrydagi barcha 48 ID uchun yagona status, ifoda, birlik, kod yo‘li va ilmiy finding saqlangan.
2. **Matematik/fizik tasnif:** matematik jihatdan to‘g‘ri bo‘lishi mumkin bo‘lgan metodlar ham fizik transfer yoki kalibrlash dalili bo‘lmasa rekonstruksiya uchun tasdiqlanmagan.
3. **Case 2 ma’lumot talablari:** har bir formula uchun alohida `case2_requirements` yozildi; talablar registry bilan mashina o‘qiydigan shaklda bog‘landi.
4. **Statuslar:** mavjud statuslar o‘zgartirilmadi; hech biri `SCIENTIFICALLY_VERIFIED` qilinmadi. Har bir formula `PENDING_EVIDENCE_AND_INDEPENDENT_REVIEW` gate bilan belgilandi.
5. **Testlar:** registry validatori barcha 48 formulada Case 2 talablarining mavjudligini tekshiradigan qilinadi; CI natijasi alohida qayd etiladi.
6. **Yodgorlik/voha taqqoslash:** joriy live `compare_sites.run_multi_site_comparison` ML va seasonal reconstruction entrypointlarini chaqiradi. Ular formula policy tomonidan bloklanadi. Shu sabab eski CSV/HTML natijalarini qayta chiqarish yoki ilmiy natija deb ko‘rsatish xavfsiz emas. Taqqoslashni Case 2 kalibrlash va mustaqil validatsiyadan keyin ilmiy rejimda qayta ishga tushirish kerak. Hozirgi bloklash — xato emas, ilmiy xavfsizlik nazorati.

## 3. Ma’lumotlar va kalibrlash holati

Calibration registry holati: `13` dataset yozuvi; ilmiy tasdiqlangan kalibrlangan model soni `0`. Reanalysis fayllarini avtomatik ravishda stansiya kuzatuvi deb qabul qilish mumkin emas. Eski Axsikent/Qanqa ERA5 CSV fayllarida koordinata, CDS request, grid-cell, versiya, retrieval va checksum provenance yo‘q; ular yangi provenance bilan qayta olinmaguncha kalibrlash targeti emas.

Speleotema bo‘yicha NOAA qiymatlari mos tushishi kalibrlashni anglatmaydi: chronology-uncertainty bog‘lanishlari yetarli emas va aynan shu g‘or namunalari bilan mos monitoring qatori aniqlanmagan. Daraxt halqalari uchun mavjud fit/holdout tajribalari faqat zamonaviy qisqa overlapdagi eksperimental natija; ming yillik transfer funksiyasini tasdiqlamaydi.

## 4. Taqqoslash bo‘limlari bo‘yicha qaror

- **Yodgorliklar:** hozirgi hisoblash yo‘li ML + seasonal rekonstruksiyani talab qiladi. Formula gate ularni bloklaydi; mavjud eski taqqoslash fayllari yangi validatsiyalangan hisob emas.
- **Vohalar:** hududga biriktirish uchun canonical site registry, region catalog, classification source/citation va occupation chronology kerak. `candidate_region_ids` yoki `needs_review` holati tasdiqlangan voha tasnifi sifatida ishlatilmasligi kerak.
- **Case 2 chiqishi:** faqat umumiy vaqt oralig‘i, o‘zgaruvchi, mavsum, birlik va hudud mos kelganida; source/chronology provenance, mustaqil holdout, baseline va noaniqlik ko‘rsatilganida taqqoslash ilmiy natija sifatida chiqariladi. Aks holda faqat metadata/coverage hisoboti deb belgilanadi.

## 5. Case 2 ga kirish uchun majburiy qabul mezonlari

1. Har bir dataset uchun provider, source URL/DOI, versiya, retrieval date, license, SHA-256, variable, units, calendar, age convention, spatial/temporal coverage, CRS, resolution, quality flags va limitations.
2. Speleotema: archive-specific chronology draws, precipitation isotope/dripwater/calcite monitoring, cave process metadata va seasonality.
3. Daraxt halqalari: raw RWL yoki aniq nashr qilingan chronology, crossdating/QC, species/site, replication depth, EPS, detrending va season-specific target.
4. ERA5: yangi, koordinata/grid-cell va CDS request provenance bilan qayta ishlab chiqarilgan qator; ERA5 reanalysis va stansiya kuzatuvi alohida saqlanadi.
5. Kalibrlash: faqat mos overlap, training-only preprocessing, vaqt bo‘yicha ajratilgan holdout; noaniqlik koeffitsient va qoldiqlarga uzatiladi.
6. Mustaqil baholash: chronological blocked/rolling-origin, leave-one-site-out, leave-one-proxy-out; aynan bir xil sanalardagi climatology/persistence baseline.
7. Noaniqlik: age-model Monte Carlo/ensemble, proxy measurement/calibration uncertainty, predictive interval coverage va CRPS.
8. Tashqi taqqoslash: nashr qilingan regional rekonstruksiya bilan bir xil variable, season, interval va spatial meaning.
9. Arxeobotanika: Axsikent/Qanqa o‘simlik qoldiqlari bevosita harorat/yog‘in qiymatiga aylantirilmaydi; takson, kontekst, qatlam, dating va taphonomy alohida qayd qilinadi.
10. Faqat yuqoridagi talablar dalil bilan bajarilgandan keyin alohida formula yoki modelning statusi ko‘tarilishi mumkin.

## 6. 48 formula bo‘yicha Case 2 ish kartalari

### ISO-001 — δ18O-to-temperature transfer
- **Joriy maqom:** `UNVERIFIED` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** No site- and season-specific transfer calibration supports the listed coefficients. Cheng et al. (2016, Scientific Reports 6:36975, doi:10.1038/srep36975) interpret Ton and Kesang δ18O primarily as precipitation-isotope / supra-regional circulation signals; the caves have different dominant precipitation seasons (Ton winter, Kesang summer). It is not a direct local thermometer.
- **Case 2 uchun talablar:**
  - Original cave/sample metadata and age-model posterior draws for each KS06A/KS08/TON1/TON2 record
  - Matched cave precipitation δ18O, drip-water/calcite δ18O, cave temperature/humidity and seasonal recharge monitoring
  - Co-located instrumental seasonal temperature and precipitation-isotope targets; archive-specific calibration and independent chronological holdout

### ISO-002 — δ18O-to-precipitation transfer
- **Joriy maqom:** `UNVERIFIED` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** No archive-specific quantitative precipitation transfer function supports the listed coefficients. Cheng et al. (2016) find coherent supra-regional δ18O variability but distinguish it from local hydroclimatic behavior expressed by δ13C and trace elements; precipitation amount, source and seasonality cannot be collapsed into a universal mm/‰ coefficient.
- **Case 2 uchun talablar:**
  - Archive-specific precipitation amount, source and seasonality metadata
  - Matched precipitation amount/isotope and drip-water/calcite monitoring for the same cave systems
  - Independent holdout and uncertainty in slope, intercept, chronology and residuals

### ISO-003 — Artificial lake_p
- **Joriy maqom:** `INVALID_PROXY_CONSTRUCTION` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** Invalid proxy construction: the expression mixes Kesang δ18O, Ton δ18O and Kesang δ13C into a synthetic lake_p. These are cave archives, not a lake record. Published work finds the δ18O series broadly coherent at supra-regional scales while δ13C/trace-element records encode distinct local hydroclimatic behavior; the caves also represent different seasonal precipitation regimes (Cheng et al., 2016, doi:10.1038/srep36975).
- **Case 2 uchun talablar:**
  - Remove the artificial lake_p variable from scientific predictors
  - Only use a genuine, independently sourced lake archive with its own site, core, proxy measurements, chronology and uncertainty if lake evidence is intended
  - Archive-specific proxy-system model and leave-one-archive-out validation

### ISO-004 — Composite proxy weights
- **Joriy maqom:** `UNVERIFIED` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** Geographic distance alone is not a proxy-skill or physical transfer weight. It ignores the documented winter-precipitation regime at Ton versus spring/summer regime at Kesang, cave elevation, moisture source, circulation and local cave processes. The exponent 1.5 and 0.65 multiplier have no archive-specific validation.
- **Case 2 uchun talablar:**
  - Proxy metadata including archive type, coordinates, elevation, moisture source, seasonality and chronology quality
  - Proxy-specific calibration skill and uncertainty estimates; no distance-only coefficient
  - Blocked cross-validation and leave-one-proxy/site-out sensitivity

### ISO-005 — Proxy centering and binning
- **Joriy maqom:** `NEEDS_SOURCE_AND_CHRONOLOGY_VERIFICATION` / `RESTRICTED`
- **Audit xulosasi:** Arithmetic is correct only when age is truly years BP relative to 1950; ×1000 requires source age in ka. Per-file centering destroys absolute level comparability; age uncertainty is dropped; nearest-bin averaging ignores uncertainty and sample count.
- **Case 2 uchun talablar:**
  - Explicit age convention and BP reference year for every source; original age-depth model and uncertainty
  - Retain absolute proxy levels or document a justified centering strategy; uncertainty-aware binning with sample counts
  - Unit tests for ka/year conversion, BCE/CE boundaries, age uncertainty and bin-width sensitivity

### ISO-006 — Linear interpolation
- **Joriy maqom:** `MATHEMATICALLY_VALID_WITH_LIMITS` / `RESTRICTED`
- **Audit xulosasi:** Correct for strictly ordered anchors and in-range requests. No source-specific maximum-gap policy or propagated interpolation uncertainty; duplicated legacy interpolators may edge-clamp or return zero.
- **Case 2 uchun talablar:**
  - Strictly ordered dated observations with explicit units and source provenance
  - Source-specific maximum-gap threshold and interpolation error model
  - Tests for duplicate anchors, out-of-range values, long gaps and propagated uncertainty

### TR-001 — Tree-ring z-score
- **Joriy maqom:** `UNVERIFIED` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** No crossdating/measurement QC, detrending or chronology standardization is performed here. Whole-record standardization can use future data and erase low-frequency information; site replication/sample depth is not modelled.
- **Case 2 uchun talablar:**
  - Raw ITRDB RWL with core/site/species metadata, crossdating and measurement QC
  - Documented detrending/standardization method, replication depth and chronology statistics such as EPS
  - Calibration-only preprocessing, blocked chronology holdout and low-frequency sensitivity

### TR-002 — Tree-ring temperature/precipitation coefficients
- **Joriy maqom:** `UNVERIFIED_AND_NONCAUSAL` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** No site/species/season-specific climate-growth calibration. Centered windows include future rings for target year; tree-ring z does not automatically identify temperature or precipitation.
- **Case 2 uchun talablar:**
  - Verified site/species chronology and target season metadata
  - Matched instrumental/reanalysis climate-growth overlap; site/species-specific response coefficients with uncertainty
  - Causal trailing-window tests, chronological holdout and independent site validation

### TR-003 — Season-specific proxy coefficients
- **Joriy maqom:** `UNVERIFIED` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** No seasonally resolved calibration, dimensional scaling or independent validation supports the coefficient sets. Annual proxy information cannot determine seasonal extrema.
- **Case 2 uchun talablar:**
  - Seasonally resolved proxy chronology and seasonal target definitions
  - Season-specific calibration with uncertainty and physical interpretation for each proxy
  - Seasonal blocked holdout and comparison against seasonal climatology baseline

### FOR-001 — Volcanic and solar temperature adjustments
- **Joriy maqom:** `UNVERIFIED` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** Embedded legacy forcing series and response coefficients lack verified provenance, forcing units, calibration and response uncertainty. Forcing is not itself local temperature.
- **Case 2 uchun talablar:**
  - Versioned primary TSI and volcanic aerosol/forcing series with named variables, units, age convention and checksums
  - Documented forcing-to-temperature response model with spatial/temporal scope and uncertainty
  - Parser fixtures, chronology overlap, sensitivity analysis and independent model comparison

### HYD-001 — River discharge scaling
- **Joriy maqom:** `UNVERIFIED_PROCESS_MODEL` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** Not a catchment water balance or routing model; omits basin area, runoff, snowmelt, storage, abstractions, routing and calibrated response. Positive floor invents flow.
- **Case 2 uchun talablar:**
  - Catchment polygon/area, river network match, upstream area, snow/glacier melt, storage, runoff and abstraction data
  - Calibrated rainfall-runoff/routing model and matched gauge discharge observations
  - Water-balance closure and gauge-based temporal holdout metrics

### HYD-002 — Crop water combination
- **Joriy maqom:** `INVALID_DIMENSIONAL_COMBINATION` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** Discharge cannot be added to precipitation depth. No catchment area/time integration or irrigation delivery efficiency is specified.
- **Case 2 uchun talablar:**
  - Precipitation depth and discharge series with matching period, catchment area and time integration
  - Convert discharge volume to depth using basin area and documented irrigation delivery efficiency
  - Dimensional tests and independently checked catchment water balance

### SOIL-001 — Soil bonitet scores
- **Joriy maqom:** `UNVERIFIED_HEURISTIC` / `EXPLORATORY_ONLY`
- **Audit xulosasi:** Score is not a physical equation and has no local measured-profile calibration. SoilGrids is a spatial prediction, not a direct site observation or ancient soil.
- **Case 2 uchun talablar:**
  - Versioned SoilGrids product or local measured profile with depth, units, coordinates and prediction quantiles
  - Locally measured soil profiles and property-specific calibration; retain predicted versus observed distinction
  - Spatially independent bias/RMSE and prediction-interval coverage

### AGRO-001 — ET0 temperature multiplier and aridity index
- **Joriy maqom:** `PARTLY_VALID_INDEX_UNVERIFIED_ET0` / `EXPLORATORY_ONLY`
- **Audit xulosasi:** P/ET0 is dimensionless only for matching aggregation periods. Temperature-only multiplier is not FAO-56 Penman–Monteith; radiation, humidity, wind and temperature inputs are required.
- **Case 2 uchun talablar:**
  - Daily temperature, humidity, radiation, wind, pressure and precipitation with provenance
  - FAO-56 Penman–Monteith ET0; consistent precipitation and ET0 aggregation periods
  - Station/reanalysis comparison, unit checks and seasonal bias

### AGRO-002 — Agro-yield/suitability index
- **Joriy maqom:** `UNVERIFIED_HEURISTIC` / `EXPLORATORY_ONLY`
- **Audit xulosasi:** Not crop yield (mass/area), not validated crop model. δ13C is not a direct vegetation percentage or crop productivity scale without calibrated proxy model.
- **Case 2 uchun talablar:**
  - Crop-specific phenology, cultivar, soil, water management, sowing calendar and archaeobotanical context
  - Validated crop model or explicitly named suitability method; independent modern yield/suitability observations
  - Keep suitability distinct from yield; spatial/temporal holdout and sensitivity analysis

### CAL-001 — 220-site calibration target and bias correction
- **Joriy maqom:** `LEAKAGE_AND_TARGET_MISALIGNMENT` / `BLOCK_AS_VALIDATION_EVIDENCE`
- **Audit xulosasi:** Future decade used as target and fallback can fit evaluation years. Reported calibration metrics are not independent forecast verification.
- **Case 2 uchun talablar:**
  - Contemporaneous annual target aligned to prediction year; source-tracked observations
  - Fit bias correction only on training period; no future target window or evaluation-period fallback
  - Chronological blocked holdout and regression test proving evaluation years never enter fitting

### CAL-002 — Spatial cache selection
- **Joriy maqom:** `UNVERIFIED_SPATIAL_TRANSFER` / `BLOCK_AS_SITE_CALIBRATION`
- **Audit xulosasi:** Longitude scale varies with latitude; no elevation, CRS, terrain or representativeness; global mean is not site calibration.
- **Case 2 uchun talablar:**
  - Verified site coordinates, CRS, elevation, terrain and source grid metadata
  - Geodesic/grid-cell selection with representativeness criteria; no global-mean fallback as site calibration
  - Spatial holdout and nearest-grid sensitivity diagnostics

### CAL-003 — Holocene ridge regression and validation
- **Joriy maqom:** `LEAKAGE_AND_UNCALIBRATED_TRANSFER` / `BLOCK_AS_VALIDATION_EVIDENCE`
- **Audit xulosasi:** Fit uses full data before test split, so test rows leak into coefficients. Fixed isotope coefficients are also applied after fit.
- **Case 2 uchun talablar:**
  - Independent target series and explicit chronology/feature provenance
  - Fit all transforms and ridge coefficients inside each training fold only
  - Nested chronological validation and leakage regression tests

### CAL-004 — δ18O transfer coefficients from slope ratios
- **Joriy maqom:** `UNVERIFIED_CALIBRATION` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** No demonstrated matched proxy/instrumental overlap, uncertainty in denominator, chronology-aware regression or independent validation. The 0.15 floor is an arbitrary stabilizer.
- **Case 2 uchun talablar:**
  - Matched proxy and instrumental series with common site/season/time overlap
  - Uncertainty-aware proxy-to-climate regression; no arbitrary slope floor
  - Independent holdout and sensitivity to chronology/target uncertainty

### ML-001 — RF/GBR/GPR ensemble
- **Joriy maqom:** `EXPLORATORY_MODEL_UNVERIFIED_UNCERTAINTY` / `RESTRICTED`
- **Audit xulosasi:** Custom implementations and hyperparameters lack benchmark evidence. Equal weights not skill-calibrated. GP spread omits chronology, proxy, calibration, spatial and structural uncertainty; single holdout is insufficient.
- **Case 2 uchun talablar:**
  - Non-synthetic target and fixed feature schema with documented calibration overlap
  - Benchmark RF/GBR/GPR against regularized linear, climatology and persistence; calibrate ensemble weights and total uncertainty
  - Blocked temporal, leave-one-site-out, leave-one-proxy-out and interval-coverage tests

### ML-002 — Training and validation
- **Joriy maqom:** `PARTLY_VALIDATED_SOFTWARE_ONLY` / `RESTRICTED`
- **Audit xulosasi:** Training-only scaling is correct in the inspected holdout path, but no blocked rolling-origin, leave-one-site-out, leave-one-proxy-out or pseudoproxy suite; baseline comparison must use identical holdout.
- **Case 2 uchun talablar:**
  - Versioned training/holdout observations with no synthetic target leakage
  - All preprocessing and feature selection fitted within training folds
  - Rolling-origin/blocked temporal and spatial holdout with identical-date baselines

### MET-001 — MAE, RMSE, bias, R²
- **Joriy maqom:** `MATHEMATICALLY_VALID_WITH_REQUIREMENTS` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** Definitions are correct when paired values are same variable/units and holdout is independent. Correct metric arithmetic cannot repair leakage or mismatched target windows.
- **Case 2 uchun talablar:**
  - Paired prediction/observation values for the same variable, units and dates
  - Prespecify independent evaluation interval and missing-value policy
  - Known-answer tests and identical-sample verification

### MET-002 — Climatology and persistence baselines
- **Joriy maqom:** `MATHEMATICALLY_VALID_WITH_PROTOCOL_LIMIT` / `ALLOWED_FOR_BASELINE_ONLY`
- **Audit xulosasi:** Implemented baseline metrics are mathematically sound. Persistence is explicitly rolling one-step hindcast, not multi-year forecast. Baselines must share exact validation dates with candidate model.
- **Case 2 uchun talablar:**
  - Observed target series with explicit chronological split
  - Climatology and one-step persistence computed on the same verification dates as candidate model
  - Baseline protocol tests; label one-step persistence accurately

### GHG-001 — CO2/CH4/N2O forcing approximation
- **Joriy maqom:** `SIMPLIFIED_FORMULA_MISSING_OVERLAP_TERMS` / `RESTRICTED`
- **Audit xulosasi:** Recognizable older simplified expressions, but methane/nitrous oxide spectral overlap terms are omitted. Current IPCC formulations use concentration-dependent coefficients and overlap corrections; use a documented version consistently.
- **Case 2 uchun talablar:**
  - Versioned CO2, CH4 and N2O atmospheric concentrations and consistent units
  - Use a named IPCC formulation with concentration-dependent overlap corrections and versioned constants
  - Published benchmark reproduction and gas-by-gas sensitivity tests

### GHG-002 — CO2-equivalent inversion
- **Joriy maqom:** `APPROXIMATION_NOT_STANDARDIZED` / `EXPLORATORY_ONLY`
- **Audit xulosasi:** Maps total RF onto a CO2-only logarithmic relation; it is not standard CO2e under a defined GWP time horizon and must be named RF-equivalent CO2 concentration, with assumptions.
- **Case 2 uchun talablar:**
  - Explicitly defined GWP time horizon and gas inventory if reporting CO2e
  - Use standardized GWP aggregation or rename output RF-equivalent CO2 concentration with assumptions
  - Known-answer tests and comparison to chosen standard

### GHG-003 — Emissions-to-equivalent-concentration and temperature response
- **Joriy maqom:** `UNVERIFIED_SCENARIO_HEURISTIC` / `BLOCK_AS_PHYSICAL_PROJECTION`
- **Audit xulosasi:** Emissions are not atmospheric concentration. Linear conversion and regional response coefficients lack a carbon-cycle/climate emulator and calibration; scenario slopes/sigma are hand-set.
- **Case 2 uchun talablar:**
  - Versioned emissions inventories, atmospheric concentrations and carbon-cycle reservoirs
  - Documented carbon-cycle and climate-response emulator; no linear emissions-to-ppm substitution
  - Reproduce published concentration/forcing/temperature benchmarks and uncertainty ranges

### GHG-004 — CO2 radiative forcing
- **Joriy maqom:** `VALID_APPROXIMATION_IF_INPUTS_VALID` / `RESTRICTED`
- **Audit xulosasi:** Logarithmic CO2 forcing approximation is dimensionally valid for concentration ratio; the 5.35 coefficient is a conventional approximation. It does not convert emissions directly to concentration and is not full multi-gas forcing.
- **Case 2 uchun talablar:**
  - Verified CO2 concentration time series, baseline concentration and units
  - Apply logarithmic forcing only to concentration ratios and identify coefficient/version
  - Known-answer tests and compare with IPCC forcing values

### SCEN-001 — Legacy CO2-scaled proxy scenario
- **Joriy maqom:** `SYNTHETIC_SCENARIO_NOT_CLIMATE_FORECAST` / `BLOCK_AS_SCIENTIFIC_FORECAST`
- **Audit xulosasi:** CO2 sequence is generated, not sourced; proxy increments are scaled by arbitrary scenario multipliers without climate-response model or uncertainty.
- **Case 2 uchun talablar:**
  - Sourced scenario pathways with version, emissions/concentration forcing and provenance
  - Validated climate-response emulator; synthetic scenarios must remain test-only
  - Out-of-sample hindcast and ensemble uncertainty; never label arbitrary proxy scaling a forecast

### TREE-004 — Centered proxy window
- **Joriy maqom:** `NONCAUSAL_FOR_FORECAST` / `RETROSPECTIVE_ONLY_IF_LABELLED`
- **Audit xulosasi:** Future observations are included around target year; acceptable only for explicitly retrospective smoothing, not causal forecast validation.
- **Case 2 uchun talablar:**
  - Chronology with observation dates and explicit retrospective versus forecast target
  - Centered window allowed only as retrospective smoother; causal mode must use past-only data
  - Tests that future observations are excluded from forecast/validation modes

### ISO-007 — Legacy proxy interpolation
- **Joriy maqom:** `INVALID_MISSINGNESS_HANDLING` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** Endpoint clamping and zero fallback silently invent proxy values outside coverage or for missing data. Use strict range checks and explicit missingness.
- **Case 2 uchun talablar:**
  - Raw proxy coverage bounds, missingness flags and chronology metadata
  - Strict interpolation policy; no endpoint clamp or zero substitution
  - Tests for outside-coverage, missing values, duplicate ages and maximum gaps

### HOL-001 — Holocene proxy composite
- **Joriy maqom:** `UNVERIFIED_COMPOSITE` / `EXPLORATORY_ONLY`
- **Audit xulosasi:** Per-record centering removes absolute offsets; binning discards chronology uncertainty and sample count. Composite lacks archive-specific forward models and uncertainty propagation.
- **Case 2 uchun talablar:**
  - Archive-specific proxy records, chronology ensembles, units, sample counts and source references
  - Proxy-system-specific composite with age uncertainty propagation and transparent weighting
  - Leave-one-record-out, pseudoproxy and independent reconstruction comparison

### GHG-005 — Lagged isotope plus CO2 ridge model
- **Joriy maqom:** `UNVERIFIED_AND_VALIDATION_LEAKAGE_RISK` / `BLOCK_AS_SCIENTIFIC_FORECAST`
- **Audit xulosasi:** Some scripts fit on all samples and report in-sample R²/RMSE; other paths use a split but do not establish chronological proxy-system calibration, physical causality or uncertainty. λ depends on feature scaling.
- **Case 2 uchun talablar:**
  - Chronologically aligned proxy, CO2 concentration and target records
  - All feature scaling, lag selection and regression fitting confined to training folds
  - Nested chronological holdout and comparison against climatology/persistence

### GHG-006 — Emissions/scenario scaling
- **Joriy maqom:** `INVALID_PHYSICAL_CHAIN_WITHOUT_CARBON_CYCLE` / `BLOCK_AS_PHYSICAL_PROJECTION`
- **Audit xulosasi:** Emissions inventories cannot be converted to atmospheric concentration by a fixed ratio without carbon-cycle uptake/airborne fraction; scenario scaling factors are not a climate response model.
- **Case 2 uchun talablar:**
  - Emissions by gas/sector, atmospheric uptake and carbon-cycle reservoirs
  - Carbon-cycle mass balance and documented climate response; no fixed emissions/concentration ratio
  - Published scenario benchmark reproduction and uncertainty analysis

### AGRO-003 — GDD10 and potential ET approximations
- **Joriy maqom:** `UNVERIFIED_CLIMATOLOGICAL_HEURISTIC` / `EXPLORATORY_ONLY`
- **Audit xulosasi:** GDD summation is dimensionally valid given daily temperatures, but synthetic daily seasonal cycle and latitude-only PET baseline are not locally validated. Exponential temperature response is uncalibrated.
- **Case 2 uchun talablar:**
  - Observed or provenance-tracked daily weather inputs and crop calendar
  - Daily GDD with documented base temperature; ET0 from full FAO-56 inputs, not latitude-only PET heuristic
  - Station comparison and sensitivity to crop/season parameters

### HYD-003 — Crop effective water score
- **Joriy maqom:** `INVALID_DIMENSIONAL_COMBINATION` / `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- **Audit xulosasi:** Discharge and precipitation depth are incompatible; irrigation bonus has no defined water-volume conversion.
- **Case 2 uchun talablar:**
  - Catchment area, runoff/discharge volume, precipitation period and irrigation delivery data
  - Convert all water terms to common depth/volume/time units and model conveyance losses
  - Dimensional tests, water-balance closure and gauge validation

### SYN-001 — Synthetic Holocene demonstration series
- **Joriy maqom:** `SYNTHETIC_TEST_ONLY` / `NEVER_SCIENTIFIC_INPUT`
- **Audit xulosasi:** Random sine/noise series is demonstration data, not a measured proxy or reconstruction. Must remain clearly labelled test/demo.
- **Case 2 uchun talablar:**
  - No observational input can make the generated demonstration series a measured proxy
  - Keep strictly in synthetic/test namespace and prevent scientific feature ingestion
  - Test provenance class remains SYNTHETIC_TEST and scientific gates always reject it

### TR-004 — Calibration-only log-linear detrending
- **Joriy maqom:** `EXPERIMENTAL_METHOD_REQUIRES_SITE_VALIDATION` / `EXPLORATORY_ONLY`
- **Audit xulosasi:** Prevents validation-period data from influencing the fitted detrending curve. The log-linear age-trend assumption, minimum core length, and short calibration interval still require species/site-specific validation.
- **Case 2 uchun talablar:**
  - Raw RWL, species/site identity, measurement QC and sufficiently long chronology
  - Test log-linear detrending against alternative standardization and biological-growth assumptions
  - Calibration-only fit and independent site/species sensitivity

### TR-005 — Calibration-period chronology and EPS
- **Joriy maqom:** `MATHEMATICALLY_VALID_WITH_REQUIREMENTS` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** Median composite, calibration-only centering/scaling, and the EPS expression are explicit. EPS assumptions, inter-series dependence, minimum replication, missing-core behavior and site representativeness must be reviewed before scientific use.
- **Case 2 uchun talablar:**
  - Crossdated cores, replication depth, chronology uncertainty and inter-series correlation
  - EPS interpretation with documented assumptions and minimum replication policy
  - Known-answer EPS tests and sensitivity to missing cores/replication

### CAL-005 — Proxy-to-climate OLS calibration
- **Joriy maqom:** `EXPERIMENTAL_CALIBRATION_ONLY` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** The temporal separation is appropriate for a modern exploratory calibration. Reanalysis is not a station observation; short overlap, target season selection and site/proxy dependence prevent automatic transfer to millennial reconstructions.
- **Case 2 uchun talablar:**
  - Matched modern proxy and ERA5/station target with source and site reconciliation
  - Fit OLS only within calibration period; quantify slope/intercept and residual uncertainty
  - Independent chronological holdout; no automatic transfer to millennial intervals

### VAL-001 — Expanding-window blocked validation
- **Joriy maqom:** `METHODOLOGICALLY_APPROPRIATE_WITH_LIMITS` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** Avoids random splitting and direct temporal leakage. Results remain limited by short instrumental overlap, selected block width and the reanalysis target.
- **Case 2 uchun talablar:**
  - Versioned paired observations with sufficient temporal coverage
  - Expanding-window blocked validation with prespecified block size
  - Compare with identical-date climatology/persistence and report fold variability

### VAL-002 — Ebisuzaki phase-randomized significance and BH-FDR
- **Joriy maqom:** `METHODOLOGICALLY_APPROPRIATE_WITH_LIMITS` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** A useful autocorrelation-aware significance diagnostic when the paired series are evenly sampled and sufficiently complete. It tests association under a surrogate null, not causation or proxy calibration.
- **Case 2 uchun talablar:**
  - Evenly sampled, sufficiently complete paired series and prespecified null hypothesis
  - Autocorrelation-aware phase-randomized surrogate test and multiplicity correction
  - Simulation-based Type-I error checks; interpret association, not causation

### MET-003 — Reduction of Error and Coefficient of Efficiency
- **Joriy maqom:** `MATHEMATICALLY_VALID_WITH_REQUIREMENTS` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** The baselines differ by definition; RE and CE must be reported with their exact reference means and the verification interval. Neither alone establishes proxy-system validity.
- **Case 2 uchun talablar:**
  - Independent verification observations and exact reference means
  - Calculate RE and CE with their distinct training/verification reference means
  - Known-answer tests and report reference period alongside score

### MET-004 — Empirical ensemble CRPS
- **Joriy maqom:** `MATHEMATICALLY_VALID_WITH_REQUIREMENTS` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** Correct empirical ensemble score when each ensemble represents a predictive distribution. It does not validate interval coverage unless intervals are independently calibrated and tested.
- **Case 2 uchun talablar:**
  - Predictive ensembles representing a calibrated distribution, not point-estimate duplicates
  - Empirical CRPS plus separate interval calibration/coverage assessment
  - Known-answer CRPS tests and withheld empirical coverage

### GEO-001 — PAGES2k proxy-to-ERA5 location matching
- **Joriy maqom:** `EXPLORATORY_MAPPING_HEURISTIC` / `RESTRICTED`
- **Audit xulosasi:** Explicitly prevents unsupported elevation downscaling and separates conflicting site metadata. The 20 km and 300 m cutoffs are project safeguards, not universal physical tolerances.
- **Case 2 uchun talablar:**
  - Verified proxy coordinates/elevation and ERA5 grid metadata with CRS
  - Document geodesic distance, elevation mismatch and mapping tolerances as project choices
  - Spatial holdout and mapping sensitivity; never imply universal physical cutoff

### HYD-004 — Daily reference evapotranspiration (FAO-56 Penman–Monteith)
- **Joriy maqom:** `STANDARD_METHOD_IMPLEMENTED_NOT_SITE_VALIDATED` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** Implements the standardized FAO-56 daily grass-reference equation with explicit temperature, mean relative humidity, wind-height, radiation, latitude and elevation inputs. Missing inputs fail closed. It is not crop ETc, actual ET, a catchment water balance, or a locally validated station product; ERA5 inputs remain gridded model reanalysis.
- **Case 2 uchun talablar:**
  - Daily temperature, humidity, wind at documented height, radiation, latitude and elevation
  - FAO-56 Penman–Monteith reference ET0 with explicit units and missing-input failure
  - Compare with independent station ET0/meteorological inputs; report reanalysis limitation

### AGRO-004 — FAO-56 root-zone depletion and crop water stress
- **Joriy maqom:** `STANDARD_METHOD_IMPLEMENTED_NOT_SITE_VALIDATED` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** Explicit-input daily FAO-56 root-zone accounting; requires documented soil field capacity/wilting point/root depth, crop-stage Kc and depletion fraction p, plus measured/modelled rainfall, runoff, irrigation and capillary rise. No defaults, crop yield or site-calibrated result are claimed.
- **Case 2 uchun talablar:**
  - Daily rainfall/ET0, crop-stage Kc, root depth, field capacity, wilting point and depletion fraction
  - FAO-56 root-zone water accounting with measured/sourced soil and crop parameters
  - Water-balance closure and independent modern soil/crop validation

### HYD-005 — Catchment mass balance and runoff-depth-to-discharge conversion
- **Joriy maqom:** `STANDARD_METHOD_IMPLEMENTED_NOT_SITE_VALIDATED` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** Dimensionally explicit catchment water-balance closure and unit conversion. It is not a rainfall-runoff generation/routing model; all terms must be independently measured or supplied by calibrated models. Negative residual or inconsistent observed runoff fails closed.
- **Case 2 uchun talablar:**
  - Catchment boundary/area, precipitation, evapotranspiration, runoff/storage terms and gauge data
  - Mass-balance closure and runoff-depth/discharge conversion with explicit units
  - Independent gauge validation and residual/sensitivity checks

### GHG-007 — CO2 logarithmic radiative forcing (Myhre et al., 1998)
- **Joriy maqom:** `STANDARD_METHOD_IMPLEMENTED_NOT_SCENARIO_VALIDATED` / `ALLOWED_FOR_VALIDATION_ONLY`
- **Audit xulosasi:** Implements the published logarithmic CO2 forcing approximation only. It does not infer temperature, climate sensitivity, hydrological response or a scenario forecast; multi-gas overlap and carbon-cycle dynamics are outside scope.
- **Case 2 uchun talablar:**
  - Verified atmospheric CO2 concentration and baseline concentration with units
  - Myhre logarithmic CO2 forcing approximation only within its stated concentration domain
  - Known-answer comparison with published forcing calculations; not a full multi-gas scenario model

## 7. Yakuniy cheklov

Bu hisobot Case 1 audit/engineering paketini yopadi. U barcha paleoiqlim formulalari ilmiy tasdiqlandi, yodgorlik/voha qadimgi iqlim natijalari qayta tiklandi yoki model mustaqil validatsiyadan o‘tdi degani emas. Case 2 — zarur birlamchi ma’lumotlarni provenance bilan yig‘ish, proxy-specific calibration va mustaqil back-test bosqichi. Ma’lumot yo‘q joyda natija to‘qilmaydi.
