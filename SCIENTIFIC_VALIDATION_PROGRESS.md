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
| W01 | Dataset, chronology, units and provenance audit | IN_PROGRESS | Reconciled F11 archive source manifest, 3 NOAA components, native units, checksums and 33 exact-depth horizon links; broader site/proxy/ERA5 inventory still pending. |
| W02 | Formula, physical assumptions and method audit | NOT_STARTED | Validate formula registry and active runtime entry points; do not activate unsupported methods. |
| W03 | Analysis/readiness/calculation-mode integrity | NOT_STARTED | Verify period scoping, readiness API, descriptive vs conditional vs reconstruction modes. |
| W04 | Instrumental calibration readiness | NOT_STARTED | Audit actual ERA5/ERA5-Land/station lineage, overlap and calibration targets. |
| W05 | Independent back-testing and leakage controls | NOT_STARTED | Review chronological, site/proxy holdouts and leakage barriers. |
| W06 | Metrics and baseline skill | NOT_STARTED | Verify metrics, climatology/persistence baselines and uncertainty coverage. |
| W07 | Bayesian/Monte Carlo uncertainty | NOT_STARTED | Audit assumptions and readiness; do not invent distributions or chronology posteriors. |
| W08 | Pseudoproxy and external comparison | NOT_STARTED | Verify experimental design and comparability of independent reconstructions. |
| W09 | Archaeological evidence integration | NOT_STARTED | Preserve context, chronology and evidence class; no archaeology-as-climate-calibration shortcut. |
| W10 | Bilingual UI, provenance display and Scientific Report | NOT_STARTED | Verify report inputs and actual reproducible PDF/JSON generation. |
| W11 | Scientific acceptance and release gate | NOT_STARTED | Keep blocked until every acceptance criterion is explicitly evidenced. |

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