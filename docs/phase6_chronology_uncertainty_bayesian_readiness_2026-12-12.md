# UzPaC — Phase 6: chronology uncertainty and Bayesian model readiness

**Branch:** `feature/phase6-chronology-uncertainty-bayesian-readiness`  
**Base:** `main` at `cf6fa01baa56442f0084e0fbca2648aa69008bd5`  
**Scope:** source-reported age intervals, chronology evidence gaps, and a fail-closed gate for future Bayesian hierarchical proxy fitting.  
**Scientific status:** partial evidence; no new paleoclimate reconstruction is approved by this phase.

## 1. Why Phase 6 is deliberately conservative

The NOAA cave-isotope exports inspected for Kesang KS06A/KS08 and Tonnel'naya TON1/TON2 contain dated-horizon tables with corrected-age uncertainty columns. The exports do not document a usable age-depth model method in the inspected `Age_Model_Method` field, and they do not provide a cross-depth chronology covariance matrix.

The ingestion code currently links a cleaned observation to a dated horizon only when the source observation has a unique exact depth match. This preserves source identity and avoids inventing age uncertainty at undated depths. It also means most measured isotope values do not have a directly linked chronology interval.

## 2. Implemented: marginal reported 2σ age intervals

New module: `uzpac/science/chronology_uncertainty.py`.

- Accepts only explicitly identified source units: `ka (2σ)` and `yr (2σ)`.
- Converts the reported 2σ width to calendar years BP (1950 reference) without changing the observation's central age.
- Returns the marginal bounds `age ± reported 2σ`.
- Converts BP bounds to ordered CE bounds when requested.
- Keeps missing, unsupported, ambiguous, or unlinked uncertainty as missing; it never imputes, interpolates, or substitutes zero.
- Rejects negative uncertainty and non-finite ages. Negative BP ages are retained because BP is referenced to 1950; an interval may legitimately cross 0 BP.
- Labels the interval as `reported_2sigma`; it does not claim an exact 95% probability or assume a Gaussian distribution.
- Explicitly records that cross-depth covariance is not provided.

These are pointwise dated-horizon bounds only. They are not a coherent chronology realization and must not be used as if all sample ages were independent.

## 3. Implemented: Bayesian hierarchical readiness gate

The new `assess_bayesian_hierarchical_readiness` gate requires all of the following before a fit can be started:

1. A documented, proxy-specific response function.
2. Overlapping instrumental calibration.
3. Independent validation evidence.
4. An age-depth chronology covariance model.
5. Characterized proxy measurement error.
6. Verified site and archive metadata.
7. At least two independently characterized sites for hierarchical partial pooling.

If any requirement is absent, the result is `BLOCKED` with explicit reasons. The gate is not a fitted model and does not generate posterior estimates.

## 4. Current scientific blockers

- The cave NOAA exports provide marginal uncertainty at dated horizons but not the covariance needed to propagate coherent age-depth realizations.
- The inspected `Age_Model_Method` field is empty; a named chronology algorithm and its assumptions cannot be recovered from these exports alone.
- Exact-depth matching cannot justify interpolating age uncertainty to all isotope measurements.
- The Phase-4 audit records speleothem δ18O/δ13C as not estimable for instrumental back-testing because a matched modern cave-water, precipitation-isotope, and carbonate monitoring series has not been verified.
- Tree-ring instrumental experiments are separate from cave-isotope calibration; their response functions must not be transferred to δ18O or δ13C.
- Archaeobotanical remains from Axsikent/Qanqa are contextual ecological evidence, not direct annual instrumental climate observations. They remain outside the numerical proxy likelihood until context, chronology, preservation, human selection, and ecological response are characterized.

## 5. Reproducible audit

Run:

```bash
python scripts/audit_phase6_chronology_uncertainty.py \
  --json-out phase6_chronology_uncertainty.json \
  --markdown-out phase6_chronology_uncertainty.md
```

The report includes dataset-level counts, interval coverage, Bayesian readiness status, and blockers. The source NOAA files, cleaned isotope series, and existing reconstruction outputs are read-only inputs.

CI uploads the JSON and Markdown audit as the `phase6-chronology-uncertainty` artifact.

## 6. Not implemented, by design

This phase does **not**:
- draw Monte Carlo age ensembles from unsupported independent/Gaussian assumptions;
- interpolate uncertainty between dated horizons;
- fit a Bayesian model without validated proxy-specific calibration data;
- combine δ18O, δ13C, tree rings, and archaeological plant remains under one unverified response function;
- replace legacy coefficients or existing scientific outputs;
- claim any model has passed scientific validation.

## 7. Evidence needed to unlock full Bayesian chronology reconstruction

A future phase can implement chronology ensembles and hierarchical posterior reconstruction when the primary source provides:

- the chronology model identity/version and construction method;
- posterior age-depth draws or a covariance/correlation representation across dated depths;
- the correct interpretation and units of uncertainty fields;
- proxy-specific response functions and calibration data over an overlapping instrumental period;
- analytical measurement errors and site/archive metadata;
- independent validation data that were not used for model selection.

Until then, the defensible output is an explicit uncertainty-coverage report and a blocked model status, not a synthetic reconstruction.

## 8. Acceptance interpretation

Passing unit tests and CI verifies software behavior and reproducibility. It does not validate the climate interpretation. The scientifically validated model count must remain unchanged unless a separate, documented scientific review accepts the relevant proxy, calibration interval, target variable, and independent validation evidence.
