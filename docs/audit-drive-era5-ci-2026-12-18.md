# 18 December 2026: independent offline audit

No changes to main, Render or original datasets. The detailed 220-row coverage
report is in private Drive, UzPaC/16_Enrichment/coverage_audit_2026-12-18.json.

* PR 149, 150, 151 and 152 merged; scientific-validation and Case 12–13 passed,
  case2-integrated-validation skipped. PR 153/154 already merged; live Render
  verification not performed here.
* Downloaded pinned #149 Drive archive and manifest. Archive 54,720,233 bytes,
  SHA-256 c0d8ba1d78e7c621427c8c7739ee8cdd294502e21131033fec57a0daf854b166.
  All 354 ZIP members match manifest sizes and hashes (manifest inventories
  1,522 paths, not all intended for archive). Main tree at audit: 120 CSVs;
  not evidence that every file is a scientific dataset or that GitHub is data-free.
* 220-site coverage snapshot: baseline report 660 rows, 65 sites with some
  grid coverage, of which 15 report 27,759 days for TMAX/TMIN/PRCP;
  underlying baseline raw files not independently rechecked. Recovery CSVs
  independently verified against their recorded SHA-256 and continuous dates:
  sites 021–031 full core (11), 032 partial 7,305 days, 033–035 header-only.
  For reviewed evidence: 11 verified recovery core, 15 baseline report full,
  50 baseline report partial, 1 recovery partial, 143 absent/zero.
  This is evidence from the named snapshots, not global latest coverage or
  independent NOAA validation. Snow depth remains missing in recovery CSVs.
* Artifact 17096242716 (run 50013521313) contains only an HTTP 429 cooldown
  audit and no site rows, despite green workflow; 17094930432 partial failure,
  17089475419 and 17089169336 pilot snapshots. Do not retry until eligible and
  preserve source caches. No additional downloads started.
* CI run 50147199997 (PR149) 1,178s and 50147331342 (PR150) 914s
  wall time from run_started_at to updated_at. Difference 264s (22.4%),
  single non-controlled comparison, not guaranteed speedup. Five jobs
  passed on #150 including fail-closed aggregate. No test gate weakened.

Reproduce: run scripts/audit_era5_verified_coverage.py with research.zip,
manifest.json and the four recovery artifact ZIPs (in any order). Keep
raw bytes and site coverage output in private Drive, not GitHub.
