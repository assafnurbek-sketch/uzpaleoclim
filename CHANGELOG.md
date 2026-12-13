# Changelog

## 1.1.1 — 2026-12-12

Render/API stability hotfix on the 1.1.0 engineering baseline.

- Fix the cache-busted sidebar script route and explicitly serve the 220-site
  registry JSON requested by the frontend.
- Add a `/healthz` endpoint reporting application version.
- Fix the undeclared frontend analysis-initialization variable.
- Switch to a threaded HTTP server so synchronous analysis does not block
  static assets and health checks.
- Serialize expensive analysis requests to protect shared result files; return
  a structured HTTP 503 when another analysis is already running.
- Log unexpected calculation failures with tracebacks and distinguish known
  scientific-input/coverage and upstream-data failures from internal errors.
- Return explicit 404 responses for unknown paths.
- Add regression tests for routing, initialization, concurrency and API error
  classification.

This patch improves service stability and diagnosis. It does not complete the
scientific validation or asynchronous workflow items listed in 1.1.0.

## 1.1.0 — 2026-12-12

This release is a software-engineering and data-integrity baseline. It does
not claim that the paleoclimate methods or M01–M15 scientific modules are
complete or independently validated.

### Included

- A1–A2 foundations: package metadata, typed evidence vocabulary, data and
  method contracts, API validation/security helpers, and JSON contract schemas.
- A3 partial: shared proxy-site weighting and strict forcing interpolation.
- A4 partial: fail-closed SoilGrids handling; separate source-specific GHG
  series; removal of unsupported cross-inventory averaging and fixed SSP
  extrapolation; stronger ERA5-Seamless and GloFAS cache/source validation.
- A7 partial: bounded API query validation, typed JSON errors, safe feedback
  rendering, safe downloads, and checked frontend handling of JSON errors.
  Long-running analyses still execute synchronously.
- A8 partial: per-run provenance audits in master, seasonal, ML and multi-proxy
  workflows, plus serializable run-manifest contracts.
- An initial dataset registry, read-only data audit, proxy-measurement and
  archaeobotanical-sample schemas, plus data-governance and ML-method notes.
- JavaScript syntax validation for the served page and standalone frontend.
- Regression tests, scientific JSON contract validation and CI checks for the
  supported runtime set.

### Known limitations

- A3 remains partial: full calculation engines, composite equations, adapters
  and output contracts are not consolidated.
- A4 remains partial: empirical bonitet scoring, EDGAR units, complete GHG
  harmonization/GWP reconciliation and proxy calibration require source-backed
  work.
- A5: M01–M15 are specifications only; full implementations are not included.
- A7: no asynchronous job queue, cancellation lifecycle, rate limiting or
  deployment-level request controls.
- A8: a complete manifest is not yet attached to every API run, adapter,
  comparison and cache.
- A9 is not complete: no independent chronology/proxy validation,
  leave-one-site-out study, pseudoproxy experiment, uncertainty calibration
  or full end-to-end scientific validation is claimed.
- CI compile checks cover the supported runtime set, not every legacy script.
  Passing software tests do not establish scientific validity.

### Release and deployment

- The pre-finalization repository state is preserved in branch
  `archive/pre-1.1.0-finalization`.
- No production deployment is part of this release.
