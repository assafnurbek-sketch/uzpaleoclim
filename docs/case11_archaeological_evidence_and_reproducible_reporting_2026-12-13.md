# Case 11 — Archaeological evidence inventory and reproducible reporting

Date: 2026-12-13
Base: main after Case 9–10 merge 798bbbfc953fee23a0582044691e4bffaeaa465a
Branch: feature/case11-archaeology-reproducible-reports-2026-12-13

## Scope
Case 11 combines roadmap phases 5 and 6. It adds a site-level evidence inventory for Axsikent and Qanqa and a reproducible report bundle covering data analysis, cross-oasis evidence comparison, calibration/readiness and archaeological inventory outputs.

## Evidence boundary
The Phase 8 repository baseline records the project-owner clarification that no archaeobotanical investigations have been conducted at Axsikent or Qanqa in this workstream. The tracked tree contains the site registry and archaeobotanical sample schema but no site-specific sample dataset. Therefore no taxa, counts, sample IDs, contexts, stratigraphic units or sample dates are fabricated. Missing counts remain null, not zero. Regional membership remains unresolved. Annual site climate CSVs are MODELLED modern context with provenance review required, not archaeological observations or ancient climate reconstructions.

NOT_PRESENT_IN_REPOSITORY_INVENTORY is a repository gap statement, not a claim that evidence does not exist outside this repository.

## Implementation
- data/archaeological_evidence_catalog.json: source-aware gap register linked to stable site IDs.
- schemas/archaeological_evidence_catalog.schema.json: contract for evidence and missing-data states.
- scripts/run_case11_archaeological_reporting.py: validates the catalog, inventories climate-file coverage/missingness, calls existing analysis APIs, and writes JSON/Markdown reports, SHA-256 input/output manifest and append-only parameter history.
- tests/test_case11_archaeological_reporting.py: checks evidence boundaries, status separation, hashes and parameter history.
- CI builds and retains the report bundle as an artifact.

## Status semantics
EXPLORATORY means descriptive inventory/readiness only. BLOCKED means required sample-level evidence, verified regional assignment or a verified training matrix is unavailable. VALIDATED is reserved for a future independently reviewed scientific result; this Case 11 does not set it.

## Reproducibility
Each report records code commit, CE interval, site IDs, inclusion flags, input hashes, output hashes and parameter history. The history is append-only within an output directory; GitHub Actions retains the per-run bundle. The manifest does not recursively hash itself.

## Validation
CI runs the full unit/regression suite, lint checks and this report builder. A successful software check validates report generation only, not scientific models or archaeological interpretations. No source data, existing results, caches or legacy reports are deleted or rewritten. No deployment is performed.
