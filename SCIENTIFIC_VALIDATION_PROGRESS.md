# UzPaC Scientific Validation — Master Progress

Started: 2026-12-14
Working branch: `feature/uzpac-scientific-validation-2026-12-14`
Base branch: `main`
Base commit: `86a9b34eff3220d0a93a9d27d51e2f6a6aa7e618`

## Governing workflow

All work for the post-Case-26 scientific validation programme is kept on this single branch. Work is committed in small, reviewable checkpoints. Do not merge this branch into `main` until the agreed programme is complete and the final checks have been reviewed. Do not deploy to Render without separate explicit authorization.

Do not rewrite or delete original source data. Preserve missingness. Keep measured proxies, archaeological observations, regional comparators, instrumental/reanalysis data, derived values and model outputs distinct. No proxy-to-temperature/precipitation conversion without archive-specific calibration and independent validation. A passing software test is not scientific acceptance.

## Main-branch baseline and merge ledger

- `main` at start: `86a9b34eff3220d0a93a9d27d51e2f6a6aa7e618`.
- PR #95 (Cases 22–26 consolidated) is merged to `main` at the base commit above.
- PR #57 (user-selected analysis period and removal of hidden site/period defaults) is merged to `main`; do not reimplement it.
- PR #86 (Case 21 Talisman F11 source audit/archive) is still OPEN, draft, and not mergeable at start. Its head is `6b98f50ecbd9bc25dfa3dfb9c8257af6a1a7fc7d`; it diverges from current main (15 commits ahead, 5 behind). It contains source archive/manifest and import/audit tooling.
- PR #88 (Case 22 F11 proxy evidence integration) is still OPEN, draft, based on PR #86's feature branch, not directly on main. Its head is `77f234ad7d0e4c1082ed534fc7471d1e221805c7`; it diverges from current main (19 commits ahead, 5 behind). It depends on #86.
- PR #86 and #88 must be reconciled into this one working branch in dependency order, after inspecting conflicts and tests. Do not treat either as merged into main unless main ancestry verifies it. Avoid duplicating work already included in PR #95.

## Workstreams

| ID | Workstream | Status | Evidence / next action |
|---|---|---|---|
| W00 | Main/PR inventory and branch ledger | COMPLETED | 1,356 tracked paths inventoried at baseline; 35 script paths and 75 test paths; PR #86/#88 dependency and CI failure causes recorded. |
| W01 | Dataset, chronology, units and provenance audit | IN_PROGRESS | Full Phase-1 inventory reviewed; F11 raw archive verified. Phase-6 and Case19 now being extended to include F11’s three raw series and exact/bracketed/outside horizon classes. Broader source-sidecar and chronology posterior gaps remain. |
| W02 | Formula, physical assumptions and method audit | IN_PROGRESS | 48 formula/method families and execution policies reviewed; scientific reconstruction remains fail-closed. Literature comparison and active runtime trace still pending. |
| W03 | Analysis/readiness/calculation-mode integrity | IN_PROGRESS | PR #57 period controls and Case 8/9 modes are in main; full UI/API end-to-end check remains. |
| W04 | Instrumental calibration readiness | IN_PROGRESS | Phase-3 run completed: 16 raw-RWL model attempts (2 provisional, 10 no holdout skill, 4 insufficient overlap); 13 PAGES2k records/26 models (4 weak, 0 provisional). No model accepted. |
| W05 | Independent back-testing and leakage controls | IN_PROGRESS | Phase-4 completed: 42 model reports, 192 folds (93 positive and 99 non-positive climatology-skill folds); LOSO/LOPO executed. No scientifically validated model. |
| W06 | Metrics and baseline skill | IN_PROGRESS | Climatology/persistence baselines and RE/CE diagnostics are present; Phase-7 uncertainty intervals substantially under-cover. |
| W07 | Bayesian/Monte Carlo uncertainty | BLOCKED | Full COPRA posterior/cross-depth covariance unavailable; Phase-7 90% interval coverage is only 5.8–57.2% (mean 30.3%) across 54 synthetic scenarios. |
| W08 | Pseudoproxy and external comparison | IN_PROGRESS | 54 controlled synthetic scenarios completed; 4 regional comparators registered, but no eligible like-for-like numerical comparison completed. |
| W09 | Archaeological evidence integration | IN_PROGRESS | Case11/18 inventories preserve target-site gaps; 8 literature records include 3 separate regional archaeobotanical sites. No Axsikent/Qanqa sample data are inferred. |
| W10 | Bilingual UI, provenance display and Scientific Report | IN_PROGRESS | Case26 PDF and release-gate generation are now added to the scientific-validation workflow; awaiting fresh CI execution. |
| W11 | Scientific acceptance and release gate | BLOCKED | Case14–16 reports 0 scientifically validated models; scientific release remains BLOCKED. |

## Checkpoint log

### 2026-12-14 — Initial baseline
- Confirmed current `main` SHA and the merged status of PR #95 and PR #57.
- Identified open dependency chain PR #86 → PR #88; neither is in `main` at the baseline.
- Compared both open PR heads with current `main`: both are diverged and each is 5 commits behind.
- Inventory: 1,356 tracked paths, including 35 files under `scripts/` and 75 under `tests/`; root `__pycache__` artifacts remain tracked on `main` (not removed in this pass).
- Main scientific-validation CI for the Case 26 merge was still running during this inspection; it is not assumed passed.

### 2026-12-14 — F11 dependency reconciliation checkpoint
- Reconciled the Case 21 source archive and Case 22 proxy integration into this single branch, preserving Case 23–26 files already on `main`.
- Preserved the existing F11 archive umbrella dataset record and added the three separate component dataset records (isotopes, Sr/Ca trace, published derived drought index); registry inventory will contain 33 records.
- Updated the archive registry from “raw ingestion pending” to hash-verified raw files archived; native units are recorded from the NOAA source-file variable definitions.
- Retained 33 U-Th dated horizons and marginal 2σ values only at exact depth matches; the full COPRA posterior remains unavailable (HTTP 403), and no age interpolation or climate conversion is authorized.
- Kept 2021/2024 F11 versions separate; source manifest records 106 isotope value differences at matching age points.
- Prior PR CI evidence: PR #86 had 3 stale hardcoded dataset-count assertions (447 tests, 3 failures); PR #88 unit/regression tests passed but Ruff failed on one unused import. Dedicated Case 21 source-access audit and Case 12–13 audit passed on PR #86; Case 14–16 scientific analysis stages passed on PR #88, but final job failed at lint.
- These are CI observations from prior PR heads, not a validation result for this combined branch. Next: run the complete workflow on this branch and address any new failures.

## Completion rule

Update this file after every checkpoint with commit SHA, files changed, tests run and outcomes, unresolved blockers, and whether the change is software-only or has scientific evidence. The final PR must target `main` and contain the entire validated workstream history.

### 2026-12-14 — Full scientific-validation workflow completed on integration checkpoint
- Branch commit tested: `17835c3985b0eefa420ec7734fb56542d567a747`.
- Full GitHub Actions scientific-validation workflow succeeded: https://github.com/assafnurbek-sketch/uzpaleoclim/actions/runs/49406782812
- Unit/regression suite: 469 tests passed; Ruff/lint and all workflow stages succeeded.
- Phase-1 data audit artifact: 122 tracked data files, approximately 201 MB; 0 parse errors and 0 structurally unverified files, but 7 dataset-registry paths have no matching file. Six ERA5 annual CSVs each contain 76 rows (1950–2025); no safe daily ERA5 cache was found by the audit.
- Site inventory: 220 legacy site records lack region, geo_unit and period bounds; canonical site records retain candidate regions but membership remains unverified. Five duplicate-name groups require identity review. Runtime loader blocks unverified region assignments; no region was inferred from site names.
- Tree-ring inventory: 14 raw RWL files; 4 lack elevation metadata and 6 share coordinates. These are not treated as independent spatial sites without further identity review.
- Existing speleothem chronology audit before the F11 extension: 10 datasets, 12,978 observations, 169 observations with reported marginal 2σ intervals (1.30%); F11 was not included in that Phase-6 aggregate. The current checkpoint extends the Phase-6 and chronology reports to include 3 F11 raw proxy series, expected aggregate 13 series / 18,964 observations / 268 exact-horizon marginal 2σ links. This extension must pass fresh CI before being accepted.
- Formula registry: 48 formula/method families; 27 block scientific claims, 9 allow exploratory-only execution, 11 allow validation-only execution, 1 baseline-only. No formula status is promoted by this audit.
- Calibration registry: 14 datasets remain blocked; scientifically calibrated model count remains 0.
- Phase-3: raw-RWL sensitivity yielded 16 model attempts (2 provisional holdout-skill candidates, 10 without holdout skill, 4 insufficient overlap). PAGES2k yielded 13 proxy records / 26 models; 4 weak non-robust results and 0 provisional candidates. PAGES2k inputs are pre-standardized published TRSGI; the full-record standardization recipe is not reproducible from available metadata.
- Phase-4: 42 model reports and 192 validation folds; 93 folds had positive climatology skill and 99 were non-positive. LOSO and LOPO were executed, but no model passed scientific acceptance.
- Phase-7: 54 synthetic pseudoproxy scenarios; nominal 90% interval coverage ranged 5.8–57.2%, mean 30.3%; no scenario achieved nominal coverage. Current site-bootstrap intervals are not total reconstruction uncertainty.
- Case11 report: selected period 300–400 CE; Axsikent/Qanqa sample-level archaeobotanical records are absent and no plant samples, counts or dates were invented. Modern climate context is separate from ancient evidence.
- Case17–19 report: 4 regional comparators, numerical comparison not performed; 8 archaeobotanical literature records and 3 regional archaeobotanical sites; two site-level sample-count discrepancies remain unresolved.
- Next checkpoint: integrate F11 exact/bracketed/outside chronology accounting into Phase-6 and Case19, generate the Case26 PDF/release-gate artifact from actual CI report inputs, then rerun the complete workflow.
