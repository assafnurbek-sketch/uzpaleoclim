# UzPaC Phase 7 — final audit and merge-readiness record

**Audit date:** 2026-12-12  
**PR:** [#27 — Phase 7 pseudoproxy experiments](https://github.com/assafnurbek-sketch/uzpaleoclim/pull/27)  
**Head branch:** \`feature/phase7-pseudoproxy-experiments\`  
**Base branch:** \`main\`  
**Merge state:** NOT MERGED; PR remains draft pending final CI and human review.

## Phase 7.1–7.6 completion matrix

| Step | Work product | Status | Remaining scientific gate |
|---|---|---|---|
| 7.1 Source audit | \`docs/phase7_pseudopages2k_source_audit_2026-12-12.md\` | Audit documented | pseudoPAGES2k v1.4 reuse licence unspecified; canonical ZIP MD5 not locally verified; mirror SNR variants have repeated Git blob SHAs; actual NetCDF schema not inspected |
| 7.2 Field compatibility | \`docs/phase7_2_central_asia_field_compatibility_2026-12-12.md\` | Compatibility contract documented | Monthly iCESM temperature/precipitation arrays, coordinates, units, calendars, time bounds and missing masks not ingested/verified |
| 7.3 Noise and coverage | \`scripts/phase7_pseudoproxy_experiments.py\` | Implemented and tested | Current experiment is a synthetic \`tpwn_reference\`; random availability masks do not reproduce the published PAGES2k \`rta\` chronology mask |
| 7.4 Truth-field verification | Same runner and \`tests/test_phase7_pseudoproxy_experiments.py\` | Implemented and tested | Test field is synthetic, annual, one-dimensional and has arbitrary units; no iCESM climate field was used |
| 7.5 Error/skill/uncertainty | Same runner and report | Metrics implemented; uncertainty diagnostic fails coverage | Site-bootstrap 90% interval coverage is far below nominal 90%; total uncertainty remains uncalibrated |
| 7.6 Published reconstruction comparison | Reference register and strict metadata-gated comparator in runner | Literature candidates identified; numerical comparison correctly blocked | No eligible UzPaC physical reconstruction output with matching variable, unit, season, period and geography exists yet |

## Repository changes in this PR

The Phase 7 branch contains:

1. \`docs/phase7_pseudopages2k_source_audit_2026-12-12.md\` — Phase 7.1 source/licence/integrity/site-overlap audit.
2. \`docs/phase7_2_central_asia_field_compatibility_2026-12-12.md\` — Phase 7.2 Kyrgyz TRW climate-field compatibility contract.
3. \`scripts/phase7_pseudoproxy_experiments.py\` — deterministic synthetic PPE runner and strict external-reference metadata gate.
4. \`tests/test_phase7_pseudoproxy_experiments.py\` — tests for SNR, noise, missingness, deterministic output, RE/CE, comparison gating, artifacts and the full 54-case design matrix.
5. \`docs/phase7_3_6_pseudoproxy_experiments_and_validation_2026-12-12.md\` — Phase 7.3–7.6 methods, measured synthetic results, literature reference register and limitations.
6. This merge-readiness record.
7. \`.github/workflows/scientific-validation.yml\` — compile/lint and reproducible Phase 7 suite/artifact steps.

## Reproducibility and test evidence

Local isolated test run:

\`\`\`text
python -m unittest discover -s tests -v
Ran 9 tests — OK
\`\`\`

Local full matrix:

\`\`\`text
python scripts/phase7_pseudoproxy_experiments.py --suite --bootstrap-replicates 40 --output-dir out40
54 scenarios — generated successfully
\`\`\`

The full suite is deterministic for the declared seed and records both requested and realized SNR. The summary includes MAE, RMSE, bias, correlation, R², RE, CE, skill against climatology and one-step persistence, plus bootstrap interval width and empirical coverage.

A local Ruff executable was not available in the isolated work environment; GitHub Actions is the authoritative repository lint/test gate. The full existing repository test suite was not run locally because this isolated workspace contains only the new Phase 7 files. CI must therefore complete successfully against the entire branch before merge.

## Explicit non-actions / safety

- No pseudoPAGES2k v1.4 binary files or NetCDF fields were ingested, mirrored, or redistributed.
- No real proxy values, NOAA raw-RWL files, PAGES2k \`trsgi\` values, ERA5 values or existing result files were modified.
- No synthetic series are relabelled as observed or as real paleoclimate.
- No production model was promoted or marked scientifically validated.
- \`scientifically_validated_model_count\` remains 0.
- \`main\` was not modified by direct commits.
- No merge was performed.
- No Render deployment was triggered.

## Merge recommendation

**Recommendation: reviewable as a software/method-demonstration PR only, not as a scientifically completed real-data PPE.** Merge is appropriate only after:

1. GitHub Actions completes successfully for the final head commit, including the repository-wide tests, Ruff, and the Phase 7 suite artifact.
2. A reviewer confirms the new script is appropriately scoped as \`SYNTHETIC/MODELLED\` and the bootstrap under-coverage warning is visible.
3. The PR description is updated to describe 7.3–7.6 as synthetic benchmark implementation, not as an iCESM/PAGES2k scientific result.
4. A separate future task resolves the v1.4 licence, canonical archive checksum, duplicate-SHA warning and NetCDF metadata before any real pseudoPAGES2k ingestion.

This record does not grant permission to merge. The PR should remain draft until final CI and review evidence are available. Any future transition to ready-for-review or merge must be an explicit, separate decision.
