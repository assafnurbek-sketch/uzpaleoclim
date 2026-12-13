# UzPaC ML and Paleoclimate Reconstruction Protocol

**Status:** methodology specification and current-code caveats. This document does not claim that every model has passed scientific validation.

## Target definition

A model must have one declared target variable, unit, spatial support and temporal support: e.g. annual mean 2 m temperature (°C), annual precipitation total (mm), seasonal mean/minimum/maximum temperature (°C), or a defined hydrological variable. Do not mix precipitation totals, daily rates and monthly means.

## Case 5 benchmark implementation

The reusable exploratory benchmark is implemented in `uzpac/science/ml_benchmark.py` and is gated by `uzpac/science/ml_readiness.py`. It compares Random Forest, Gradient Boosting and Gaussian Process candidates on identical expanding chronological folds with an embargo, and reports fold-wise/pooled MAE, RMSE, bias and R² against training-climatology and rolling one-step persistence baselines. GPR intervals are explicitly uncalibrated model-based intervals. A fixed equal-weight three-model comparator is exploratory only.

The CLI `scripts/run_ml_benchmark.py` consumes an annual CSV plus a metadata sidecar and writes a report with SHA-256 input checksums, source commit, software version, fold periods, predictions and warnings. Install the optional dependencies with `python -m pip install -e ".[ml]"`. CI installs `.[dev,ml]` and runs the synthetic software tests. The current calibration registry still has zero scientifically calibrated models, so no repository real-data model fit or scientific approval is claimed.

## Current prototype features

The current `build_feature_vector()` assembles six values:

1. composite speleothem oxygen-isotope signal;
2. composite speleothem carbon-isotope signal;
3. tree-ring standardised value;
4. Guliya ice-core anomaly;
5. volcanic forcing value;
6. solar forcing value.

These are not automatically equivalent to local temperature. Their physical sensitivity, sign, seasonal response, chronology, spatial representativeness and calibration relationship must be justified source by source. A missing proxy must be recorded as missing with a coverage indicator; replacing it silently with zero is not scientifically neutral. The ML feature builder now rejects values outside a proxy's time coverage rather than holding the first / last value constant. Training also requires every declared predictor series and the volcanic-forcing series to span the full calibration interval. This is intentionally fail-closed: the repository's present proxy coverage may therefore prevent a model run until modern instrumental-overlap calibration data and a post-1950 volcanic-forcing series are provided. The current embedded volcanic/solar forcing table has UNKNOWN provenance and is now blocked at the production ML entry point; a source-backed replacement or a retrained feature set without that forcing is required.

## Calibration data

Modern climate fields are calibration targets only when exact source, upstream model/product, variable definitions, temporal sampling and quality flags are documented. The Open-Meteo historical archive API currently provides gridded historical climate fields; these are not direct local weather-station observations. Until the exact upstream product is confirmed, the registry classifies them as MODELLED. The loader requires at least 300 daily values per year for annual aggregation.

The prototype calibration window is 1950–2006. This is a technical configuration, not proof it is optimal. The code rejects legacy annual CSV caches without a matching provenance sidecar and refuses synthetic climate targets when calibration records are insufficient.

## Validation design

Random splitting alone is not appropriate for serially correlated climate data. Use:
- chronological holdout;
- blocked temporal cross-validation;
- leave-one-proxy-out analysis;
- leave-one-site-out / spatial block cross-validation;
- independent proxy comparison.

The ML ensemble now evaluates a chronological final-20% holdout against two simple benchmarks on exactly the same validation years: (1) the mean of the training-period target (climatology), and (2) rolling one-step persistence (the previous year's observed target). Persistence is reported only when annual observations are consecutive across the training/validation boundary; otherwise it is explicitly unavailable. This rolling one-step hindcast is not a multi-year independent forecast. The report records whether ML beats each baseline; it does not claim skill in advance. This remains an initial holdout, not a completed blocked-CV programme. Report exact training / validation years and sample counts.

## Metrics

For every target, report MAE, RMSE, bias, R², sample count and validation period. The current ML holdout reports these metrics for temperature and precipitation, plus MAE/RMSE for climatology and MAE for one-step persistence. R² is undefined (null) when the validation target is constant. Where appropriate, calculate reduction of error (RE), coefficient of efficiency (CE), and prediction-interval coverage and width. Separate in-sample fit from out-of-sample validation; never report one undefined “accuracy” score.

## Uncertainty and extrapolation

Gaussian Process posterior SD is only one part of model uncertainty. It does not by itself include analytical measurement error, chronology / age-model uncertainty, proxy sampling and representativeness error, calibration residual variance, model selection, spatial transfer or extrapolation uncertainty.

Current CSV outputs label `Uncertainty_C` as GPR model SD only, not total reconstruction uncertainty. Years outside 1950–2006 receive `Extrapolation_Flag`. These fields must be surfaced in web tables, API records, charts and downloads.

Next implementation: propagate chronology ensembles and proxy analytical uncertainty through the complete reconstruction; then verify interval coverage against withheld modern observations.

## Ensemble design

Equal weights are not automatically optimal. Benchmark every candidate on the same blocked validation folds. Use validation-based weights only with sufficient independent evidence; otherwise show separate model outputs and describe an unweighted ensemble as exploratory.

Recommended benchmarks: climatological mean / persistence; linear regression / ridge; generalised additive model; random forest; gradient boosting; Gaussian Process with calibrated predictive intervals; and Bayesian hierarchical models for multi-proxy / multi-site inference.

The pure-Python RF / GBR / GPR classes are a lightweight prototype. Benchmark them against maintained scientific libraries before production use.

## Crop suitability

The current crop score is a heuristic using fixed temperature / water thresholds and a simplified irrigation bonus. Do not describe it as a validated FAO EcoCrop implementation. A future module should use documented crop-specific limits, growing-degree days, frost / heat stress, growing-season moisture balance, soil properties, salinity and irrigation access, with uncertainty. Modern crop suitability is not direct evidence of ancient cultivation.

## Model run manifest

Each run must record model name/version/source commit, target and units, feature schema and units, exact dataset IDs and versions, calibration/validation periods, sample counts, metrics, parameters/seeds, uncertainty method, extrapolation flags, warnings, UTC time and output checksums.

## Outstanding scientific review

- Guliya and solar parsers still infer chronology conventions from numeric ranges; source-specific header and metadata review is required.
- Cave isotope CSVs are mean-centred and ages use source-specific scale factors. Confirm age units, BP reference, standardisation and source provenance.
- Sparse `NATURAL_FORCING` points need references, units and justified interpolation. Candidate replacement chain has been registered but not ingested: eVolv2k v3 (500 BCE–1900 CE), NASA GISS Sato–Lacis AOD550 (1850–2012 monthly), and GloSSAC v2.24 (1979–2025). Use overlap diagnostics and document baseline offsets before stitching; do not concatenate products blindly.
- Flood API / GloFAS values are modern modelled hydrological estimates, not direct discharge observations at every archaeological site.
- SoilGrids is a contemporary gridded soil product; it is not direct evidence for ancient soils.
- RF, GBR and GPR share predictors and calibration targets; their agreement is not independent replication.
