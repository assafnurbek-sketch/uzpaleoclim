# Case 5 — ML Development

**Engineering status:** implementation complete for a reproducible, fail-closed exploratory ML benchmark.  
**Scientific status:** no repository proxy/target family is currently eligible for scientific reconstruction; no real-data model fit is claimed by this case.

## 1. Purpose and boundary

Case 5 provides a reusable benchmark path for one declared climate target at a time. Temperature, precipitation and hydrological targets are separate modelling problems. The benchmark compares Random Forest (RF), Gradient Boosting Regressor (GBR) and Gaussian Process Regression (GPR), with simple climatology and persistence baselines.

A successful software readiness check is not scientific approval. The benchmark always reports `production_execution_allowed: false` and `scientific_approval: false`. It does not update the formula registry or grant permission for scientific reconstruction.

## 2. Data eligibility gate

`uzpac/science/ml_readiness.py::assess_ml_training_readiness` is the fail-closed gate. The target and every feature must declare:

- `source_id`, `unit`, `spatial_support`, `temporal_support`;
- `provenance_status = VERIFIED`;
- `calibration_status = ELIGIBLE_FOR_EXPLORATORY_MODELING`.

The input must have a unique, strictly increasing, consecutive annual time axis; finite target and feature values; aligned lengths; unique feature IDs; and enough years for at least three expanding chronological folds. No zero-fill, imputation, edge-hold or silent interpolation is performed. A missing value blocks the run.

The default validation design uses at least 20 training years, five-year test blocks, a one-year embargo and expanding training windows. Random train/test splitting is not used.

## 3. Models and benchmark protocol

`uzpac/science/ml_benchmark.py::benchmark_exploratory_models` fits all three predeclared candidate families on exactly the same folds:

- **RF:** 300 trees, `max_features=1.0`, `min_samples_leaf=2`, fixed random seed.
- **GBR:** 150 estimators, learning rate 0.03, depth 2, Huber loss, fixed random seed.
- **GPR:** standardized features and a `ConstantKernel × RBF + WhiteKernel` covariance model; kernel fitting sees training folds only.

Hyperparameters are fixed in the protocol; there is no test-fold tuning, random splitting, feature selection or validation-derived feature weighting. RF/GBR mean fold feature importances are diagnostic only and are not causal evidence.

Each fold reports exact train/test years, sample counts, MAE, RMSE, bias and R² (null when undefined). The same withheld years are compared with:

1. **Training climatology:** mean target over that fold's training period.
2. **Persistence:** rolling one-step baseline using the preceding year's observed target. This is a one-step hindcast, not a multi-year forecast.

Pooled out-of-fold metrics and baseline comparisons are reported. Model skill is not assumed in advance; a model that fails to beat simple baselines must be reported as such.

## 4. Gaussian Process uncertainty and ensemble

GPR reports its native model-based 95% predictive interval, empirical holdout coverage and mean interval width. These are explicitly labelled `uncalibrated_model_based_95pct`. They are not a calibrated total uncertainty interval: chronology/age-model, proxy measurement, representativeness, calibration residual and model-selection uncertainty are not fully propagated.

The three candidate predictions are also combined using a fixed equal-weight mean on identical folds. This is a transparent exploratory comparator, not an optimized top-3 ensemble and not a scientifically approved reconstruction. Validation-fitted weights are deliberately not estimated on the same folds used for scoring.

## 5. Reproducible command-line interface

The optional CLI accepts an annual CSV and a metadata JSON sidecar. Example metadata structure:

```json
{
  "target": {
    "column": "annual_temperature",
    "metadata": {
      "source_id": "SOURCE-ID",
      "unit": "degC",
      "spatial_support": "declared site/grid support",
      "temporal_support": "annual",
      "provenance_status": "VERIFIED",
      "calibration_status": "ELIGIBLE_FOR_EXPLORATORY_MODELING"
    }
  },
  "features": [
    {
      "id": "proxy_1",
      "column": "proxy_1_value",
      "metadata": {
        "source_id": "PROXY-SOURCE-ID",
        "unit": "dimensionless",
        "spatial_support": "declared proxy site",
        "temporal_support": "annual",
        "provenance_status": "VERIFIED",
        "calibration_status": "ELIGIBLE_FOR_EXPLORATORY_MODELING"
      }
    }
  ],
  "validation": {
    "min_train_years": 20,
    "block_years": 5,
    "step_years": 5,
    "embargo_years": 1,
    "min_folds": 3,
    "random_state": 42
  }
}
```

Run with:

```bash
python scripts/run_ml_benchmark.py \
  --input-csv annual_features.csv \
  --metadata-json annual_features.metadata.json \
  --output-json ml_benchmark_report.json \
  --source-commit <git-commit-sha>
```

The report records UTC generation time, source commit, SHA-256 checksums of both inputs, scikit-learn version, random seed, model specifications, exact folds, metrics, predictions, intervals and model warnings. Missing CSV cells are retained as non-finite values and blocked by readiness; they are never imputed. Exit code `2` means the input failed readiness and no model was fitted.

Install the optional ML stack with `python -m pip install -e ".[ml]"`; CI installs `.[dev,ml]` and runs the benchmark unit tests.

## 6. Current repository evidence and real-data status

The calibration registry currently records **zero scientifically calibrated models**. The audited candidate families remain blocked:

- legacy ERA5 files: cadence, source lineage, coordinate extraction and/or sidecar provenance are insufficient;
- raw-RWL KYRG012–KYRG015: exploratory holdout experiments exist, but site representativeness and independent dendrochronological review remain open;
- PAGES2k v2.0.0 Kyrgyz `trsgi`: separate exploratory source family, with site/elevation and transfer-function limitations;
- broader tree-ring master series: nominal overlap does not establish site-specific instrumental calibration;
- speleothem isotope families: matched modern seasonal calibration and chronology/provenance checks remain incomplete.

Consequently, no existing result CSV, legacy `ml_paleo_ensemble.py` output, synthetic test fixture or reanalysis file is promoted to a verified training dataset by this PR. The current scientific-validation workflow's tree-ring/PAGES2k and independent back-test artifacts remain separate exploratory evidence; they do not satisfy the ML eligibility gate automatically.

## 7. Tests and acceptance

The new tests cover:

- three-model execution on identical chronological folds;
- GPR interval coverage/width reporting and explicit uncalibrated status;
- fixed equal-weight ensemble reporting;
- fail-closed behavior for unverified provenance and missing values;
- CLI preservation of missing CSV cells as non-finite values.

Synthetic fixtures test software behavior only. They are not paleoclimate observations and cannot establish model skill.

### Case 5 completion decision

The reusable ML benchmark, data gate, CLI, documentation and CI integration are implemented. The engineering deliverable is complete when the PR workflow passes. Real-data training and scientific validation remain blocked until a target and its proxy features independently meet the evidence registry's source, unit, spatial/temporal support, chronology, calibration and review requirements. No universal R² threshold is imposed; acceptance must be justified per target, proxy family, season and spatial scale.
