# P2 Repository Inventory — 2026-12-12

## Scope and method
- Repository: `assafnurbek-sketch/uzpaleoclim`
- Audited ref: `main`
- Audited commit: `47e5abd56948cc9c65a6506f6532159627a4a094`
- Method: GitHub recursive Git tree inventory plus open PR / issue review. This is a repository-state inventory, not yet a full scientific formula audit.
- Tree response: complete.

## Repository inventory
- Tracked files at audited commit: 1120.
- Top-level path counts:
  - `data`: 750
  - `results`: 184
  - `[root]`: 135
  - `tests`: 17
  - `schemas`: 9
  - `uzpac`: 9
  - `docs`: 4
  - `frontend`: 3
  - `.cache_era5`: 2
  - `__pycache__`: 2
  - `i18n`: 2
  - `.github`: 1
  - `backend`: 1
  - `scripts`: 1
- File-extension counts:
  - `.json`: 497
  - `.csv`: 361
  - `.py`: 123
  - `.html`: 83
  - `.txt`: 30
  - `.md`: 10
  - `.geojson`: 4
  - `.ds_store`: 2
  - `.pyc`: 2
  - `.js`: 2
  - `.yml`: 1
  - `.gitignore`: 1
  - `[no extension]`: 1
  - `.xlsx`: 1
  - `.toml`: 1
  - `.sh`: 1

## Pending deletion / deactivation review
- No literal `pending deletion` marker was found by repository code search.
- Open PR #13, `Remove confirmed synthetic monument data caches`, proposes 663 file deletions (2 cache JSON, 215 daily ERA5 templates, 12 seasonal templates, 3 master templates, 219 empty ERA5 CSV, 209 mislabelled GloFAS JSON, 3 synthetic SoilGrids cache files). It also changes/adds supporting documentation/tests; 669 changed paths total.
- PR #13 is open and unmerged; its head is `cleanup/remove-confirmed-synthetic-caches`, based on audited main commit. Therefore these deletions are NOT present on `main`.
- Per safe-branching instructions, no files were deleted or altered on `main`. Candidate files remain subject to branch-only review and reversible deactivation/cleanup.

## Existing open pull requests / branch dependencies
- PR #2: `Stabilize UzPaC data provenance and paleo-ML validation`; 91 commits, 31 files; currently `mergeable=false`, based on an older main SHA. Do not force-merge. Next review must compare its 31-file diff with current main and extract only non-duplicate, safe changes.
- PR #13: cleanup proposal described above; open, unmerged.
- PR #14: P0 strict proxy / unknown-forcing guards; draft, open, based on cleanup branch.
- PR #15: P1 chronological baselines; draft, open, based on PR #14 branch.
- PR #16: P1 temporal leakage fix; draft, open, based on PR #15 branch.
- These PRs form a dependency chain; none is merged by this inventory.

## Immediate risks identified
1. The repository has a large data/results footprint; filename patterns alone do not prove source provenance or scientific validity.
2. Legacy `results/` outputs and retained cache files need explicit lineage review before scientific reuse.
3. PR #2 is stale/conflicted and cannot be treated as an approved integration baseline.
4. PR #13–#16 are separate review branches; their changes must not be assumed present on `main`.
5. The 220-site registry has known incomplete geo-unit / region / period metadata from prior audits; unknown values must remain unknown rather than guessed.

## Work deliberately NOT done
- No file deletion, rename, code edit, merge, or deployment.
- No formula or model validity claim.
- No scientific gap filling.
- No modification to `main`.

## Next bounded step
Review PR #2 against the current `main` by changed file and commit ancestry; identify only non-duplicate, safe changes, with special scrutiny of API/security, source provenance, and ML chronology. Do not merge the PR wholesale.
