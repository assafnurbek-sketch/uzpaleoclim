# Case 5 — ML Development

**Status:** first implementation slice; readiness contract only. No production ML model or scientific reconstruction is approved by this document.

## Goal

Develop Random Forest, Gradient Boosting and Gaussian Process models only for target variables and proxy feature sets whose source, units, spatial/temporal support, provenance and calibration eligibility are explicit. Each target is a separate modelling problem; temperature, precipitation and hydrological targets must not be mixed.

## Required model protocol

1. Declare target variable, unit, spatial support, temporal support and source dataset.
2. Declare each feature separately with source ID, unit, spatial/temporal support, provenance and calibration eligibility.
3. Align observations on an explicit annual/seasonal time axis. Missing values remain missing; no zero-fill, edge-hold or silent interpolation.
4. Use chronological expanding-window blocked cross-validation with an embargo. Random splitting is not an acceptable primary validation for serially correlated climate data.
5. Compare every model on identical folds against training-climatology and persistence baselines where persistence is estimable.
6. Report MAE, RMSE, bias, R² (null when undefined), sample counts, exact fold periods and target units.
7. For Gaussian Process, assess predictive interval coverage and width on withheld data. GP posterior standard deviation alone is not total reconstruction uncertainty.
8. Keep model comparison and any top-3 ensemble exploratory unless independent evidence justifies validation-based weights and scientific review.

## First implementation slice

uzpac/science/ml_readiness.py adds assess_ml_training_readiness. It checks:
- explicit target and feature metadata;
- verified provenance and explicit exploratory-model calibration eligibility;
- finite, complete and aligned values;
- unique feature IDs and consecutive annual time axes;
- feasibility of at least three expanding chronological validation folds, with at least 20 training years, five-year test blocks and an embargo.

The function is a fail-closed readiness assessment only. It never fits a model, creates predictions, grants scientific permission or changes formula-registry status. A ready result means only that the declared inputs meet this structural contract.

## Current repository constraints

The current calibration inventory reports zero scientifically calibrated models. Speleothem δ18O/δ13C lack matched modern monitoring/seasonal calibration; legacy ERA5 files are not eligible because provenance/cadence/coordinate linkage is insufficient; tree-ring overlaps remain exploratory or unverified; PAGES2k experiments produced no scientifically validated models. The legacy ml_paleo_ensemble.py also contains a mixed synthetic lake_p feature and uses a natural-forcing table with unknown provenance, both of which prevent production use.

Therefore this first slice does not run the legacy ensemble and does not claim that RF/GBR/GPR are trained or validated. Model implementation, per-proxy feature design, fold-wise benchmarking, uncertainty calibration, and top-3 ensemble evaluation are subsequent Case 5 tasks, each gated by eligible data.

## Validation

The new readiness tests cover eligible synthetic fixtures, provenance failures, missing/non-finite data, time gaps, duplicate feature IDs, insufficient fold coverage, and the explicit non-approval state. Synthetic fixtures test software behaviour only; they are not paleoclimate evidence.
