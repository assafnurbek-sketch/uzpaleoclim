# UzPaC A1–A9 implementation record

This document records the implementation boundary for the A1–A9 hardening work.
It distinguishes delivered infrastructure from scientific modules that remain
specifications or blocked work. A specification is not evidence that a module
has been implemented or scientifically validated.

## A1 — Project standards and repository hygiene
- Added `pyproject.toml`, Python >=3.11 declaration, package discovery, Ruff baseline.
- Added development-only dependency manifest.
- CI will use Python 3.11 and explicit validation steps.
- Tracked legacy/generated artifacts are not deleted in bulk because some may be
  inputs to historical analyses. Cleanup requires lineage and call-site review.

## A2 — Domain and data contracts
- Added typed evidence vocabulary and dataset evidence record.
- Added strict calibration eligibility: only reviewed OBSERVED, PROXY,
  EXTERNAL_DATA, or RECONSTRUCTED evidence is eligible.
- Added method-card and run-manifest dataclasses with coordinate and period checks.
- Added JSON Schemas for run manifests and module contracts.

## A3 — Module decoupling
- Added a new `uzpac/` package boundary for future domain and API services.
- Existing monolith and parallel engines remain intact to preserve behavior.
- Consolidation is intentionally deferred until golden-output and characterization
  tests exist; no legacy engine is silently selected as canonical.

## A4 — Scientific method and data-path integrity
- Unified runtime provenance vocabulary with the evidence registry, including
  EXTERNAL_DATA, DERIVED, and SYNTHETIC_TEST.
- Legacy SYNTHETIC remains accepted only for backwards-compatible audit records.
- No empirical coefficient, proxy chronology, or reconstruction formula was
  changed without source/calibration evidence.
- Fallbacks and unverified caches remain blockers; no synthetic provenance was
  fabricated for existing source files.

## A5 — M01–M15 module contracts
- Added a 15-module contract registry derived from the existing evidence registry.
- Every module is explicitly marked `specification_only`; outputs and dependencies
  are not guessed where not yet established.
- The contracts define evidence needs, validation criteria, known blockers, and
  an explicit uncertainty limitation.

## A6 — Automated quality gates
- Added schema validation script and tests for domain contracts.
- CI compiles supported runtime modules, runs unit tests, validates JSON Schemas,
  and lints the new package. Legacy patchers are not executed by CI.

## A7 — API and frontend hardening
- Added a typed API error taxonomy separating request errors (400), unavailable
  scientific inputs (422), upstream outages (503), and internal failures (500).
- The existing HTTP layer is not yet fully migrated to this taxonomy.
- Remaining blockers include path containment in downloads, feedback safe DOM
  rendering, request bounds, and synchronous long-running API operations.

## A8 — Reproducible pipeline and run manifests
- Added a serializable run-manifest contract carrying site, period, code version,
  method, parameters, inputs, outputs, and unavailable events.
- This is a foundation only; current ML and seasonal workflows do not yet emit
  one unified manifest for each API run.
- A DAG scheduler is not introduced until input/output dependencies are explicit.

## A9 — End-to-end scientific validation and release readiness
- Added automated contract tests and schema validation.
- Full end-to-end report generation, independent proxy/chronology validation,
  pseudoproxy experiments, leave-one-site-out validation, uncertainty coverage,
  and deployment smoke tests remain release blockers.
- No result is labelled scientifically validated solely because unit tests pass.

## Release status
A1–A9 infrastructure foundations are committed on the work branch. This does
**not** mean all fifteen modules are implemented or scientifically validated.
Production code migration, end-to-end tests, and remaining API security fixes
must pass before release. Main merge and deployment require separate approval.
