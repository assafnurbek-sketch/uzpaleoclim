# UzPaC calculation-mode policy — Case 4

**Purpose:** Separate descriptive data analysis, exploratory calculations and scientifically validated reconstruction. This policy is a readiness contract; it does not itself execute a model or validate an input dataset.

## 1. Data analysis

- Label: `DATA_ANALYSIS`.
- Scope: inspect source observations, proxy values, chronology metadata, coverage, units, missingness and statistical properties.
- Formula registry entries are exposed for diagnostics only. Reconstruction formula execution is disabled in this mode.
- A data-analysis result must not be presented as a reconstructed past temperature or precipitation series.
- Before execution, the caller must verify source provenance, dataset integrity and report coverage.

## 2. Exploratory reconstruction

- Label: `EXPLORATORY_NOT_VALIDATED`.
- Requires explicit user opt-in and an allowlisted formula ID for every formula used.
- The allowlist is intentionally narrow: SOIL-001, AGRO-001, AGRO-002, AGRO-003, ISO-005, ISO-006, ML-001, ML-002, HOL-001 and TR-004.
- Each allowlisted formula has formula-specific conditions recorded in `data/formula_registry.json`.
- Any unregistered or blocked dependency blocks the whole request. An allowlisted top-level method does not make an invalid proxy, forcing or transfer function valid.
- Results must retain provenance, input coverage, uncertainty and the formula-specific limitations. They must never be labelled scientifically validated.

## 3. Scientific reconstruction

- Label reserved for independently validated scientific reconstruction.
- Every requested formula must be explicitly `SCIENTIFICALLY_VERIFIED`, have permission `ALLOW_SCIENTIFIC`, and pass an independent-review gate.
- Archive/site/season-specific calibration, chronology uncertainty, source provenance and independent validation are mandatory.
- The current registry has 48 entries and none is approved for scientific reconstruction. This mode therefore remains closed.

## Runtime contract

`uzpac.science.calculation_modes.assess_calculation_mode` returns policy eligibility and readiness diagnostics only. It always reports execution as disabled and `execution_integration: NOT_CONNECTED`; the caller must not treat a positive policy result as permission to execute until calculation-block dependencies and verified-data checks are integrated. The function requires boolean flags, does not trust string-valued UI flags, and does not execute calculations.

The existing legacy reconstruction entry points remain fail-closed under `require_scientific_formula_use`. This Case 4 step does not silently enable them. UI selection, actual data-analysis execution, and formula-by-formula integration are follow-up implementation work.

## Registry invariants

- All 48 existing formula records are preserved; their scientific statuses, findings, coefficients and evidence requirements are unchanged.
- Every record now declares permissions for all three modes.
- Data analysis is diagnostic-only at formula level.
- Exploratory permission is explicit, labelled and accompanied by formula-specific conditions.
- Scientific reconstruction remains blocked pending evidence and independent review.
