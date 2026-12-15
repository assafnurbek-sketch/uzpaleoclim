# UzPaC Professional Research Workspace — Architecture and Delivery Record

## Purpose
Evolve UzPaC from a long-form single-page interface into a professional, modular paleoclimate and archaeological research workspace without changing scientific calculations or silently changing data.

## Non-negotiable scientific and repository rules
- Keep original source files and data. Never permanently delete source records or files flagged for deletion; deactivate functionality reversibly and document the reason on a reviewable branch.
- Keep observed measurements, proxy measurements, archaeological observations, regional comparators, reanalysis/model outputs, reconstructions and synthetic test data explicitly distinct.
- Missing data remain missing. Do not silently fill, interpolate, extrapolate, substitute coordinates, or turn proxies into °C/mm.
- A selected start/end period is the single active time boundary for all applicable analyses. No hidden 300–400 CE period or default archaeological site. Undated and out-of-period evidence is displayed separately.
- A software test passing is not scientific acceptance. Each model needs a documented source, physical rationale, calibration and independent validation.
- No paid external AI API is required. Prefer local/server-side computation on platform data.
- Oasis/valley classification is a separate, source-backed bilingual field, not part of the site name.
- Do not merge this work to main without explicit authorization. Render currently auto-deploys main; a merge can therefore publish a deployment.

## Current implementation baseline
The application is served from the HTML template embedded in app_web.py by UnifiedPaleoHandler. The frontend/index.html file is a legacy parallel copy and is not the authoritative HTML response in this server route. Existing server endpoints include site registry, data analysis, oasis comparison, proxy evidence, calculation readiness, scientific status audit, calibration validation and report/export routes. Existing DOM IDs and inline handlers are used by current features; preserve them during the shell migration.

The current workspace enhancement adds a persistent desktop navigation shell, responsive mobile navigation, a global module search, active module state, an overview/quick-access panel and a consistent footer. It is a progressive enhancement: existing analytical panels, endpoint contracts, forms and calculations remain in place.

## Target information architecture
1. Overview — project landing, current data coverage, readiness and latest task summaries. Only display metrics returned by actual APIs; do not hardcode scientific status or fabricate KPIs.
2. Analysis Studio — user-selected site/coordinates and period, descriptive analysis, conditional calculation and scientific reconstruction states; explicit readiness reasons.
3. GIS Workspace — archaeological site registry, verified region/oasis layers, proxy locations and source-backed map layers. Unverified geography stays visibly unassigned/candidate.
4. Data Explorer — searchable and filterable source registry, chronology, units, spatial coverage, missingness, provenance class and source passport. No derived values are presented as raw observations.
5. Proxy Evidence Center — separate δ18O, δ13C, tree-ring and other proxy series with their own units, chronology and uncertainty.
6. Regional & Oasis Comparison — compare only selected, source-verified regions and the same user-selected period; distinguish site, oasis and proxy identity.
7. Scientific Validation Center — formula registry, source audit, calibration overlap, chronological blocked validation, LOSO/LOPO, leakage checks, baseline skill and uncertainty coverage.
8. Report Builder — reproducible report assembled from the exact selected inputs, source citations, commit/version, methods, limitations, figures and tables; PDF and machine-readable export.
9. Terminology & Settings — central Uzbek/English controlled terminology, display preferences and platform configuration.

## Existing-module mapping
| Workspace | Existing implementation anchor | Current capability boundary |
|---|---|---|
| Overview | welcomeView | Landing page; no invented live KPIs |
| Analysis Studio | analysisView, /api/data_analysis, /api/calculation_readiness | Existing analysis/readiness controls |
| GIS Workspace | uzpaleoclim-map-card, /api/site_registry | Existing site map; source-backed region layers remain future work |
| Proxy Evidence | speleothemProxySummary, /api/speleothem_proxy_evidence.json | Existing speleothem evidence route; other proxies need their own validated adapters |
| Oasis Comparison | cmpRegionFilter, /api/oasis_comparison | Existing regional comparison and selected-period contract |
| Validation Center | scientificStatusAuditCard, /api/scientific_status_audit, /api/calibration_validation | Audit/readiness display; not scientific acceptance |
| Report Builder | allResultsExportCard, existing PDF/CSV/JSON exports | Existing export functions; full provenance-rich PDF verification still required |
| Data Explorer | sourcesView, /api/site_registry and dataset registry | Dedicated query/filter/table experience not yet implemented |
| Terminology | /i18n/terms.json, frontend/uzp_i18n.js | Controlled term loader exists; full UI coverage/integration must be audited |

## Delivery scope
The current commit establishes the common shell and interaction pattern. The target architecture is intentionally broader than this first shell commit: the modules above are the complete product design, but a module is not considered implemented until it has a working data contract, user interactions, empty/error states, bilingual terminology, accessibility behavior and tests.

Integrated implementation increments should be delivered under the same approved workspace branch and reviewed together as one coherent PR:
- make the existing page panels behave as navigable workspace modules while preserving DOM/API compatibility;
- implement Data Explorer against actual dataset/site registries and provenance metadata;
- upgrade GIS with independently verified geography and proxy layers;
- build validation views from existing audit/calibration/back-test reports, including baseline and uncertainty metrics;
- expand Report Builder only where source-backed content and export verification are available;
- complete Uzbek/English terminology coverage and browser/device QA.

## Verification and release gates
- Static syntax and import checks for all new assets.
- Existing unit/regression test suite and relevant Case workflows.
- Smoke tests for /healthz, /api/site_registry, /api/data_analysis, /api/oasis_comparison, /api/scientific_status_audit, asset routes and exports.
- Browser QA at desktop, tablet and mobile widths; keyboard-only navigation and reduced-motion behavior.
- Confirm all existing inline handlers, DOM IDs, map initialization, language controls and selected-period validation still work.
- Verify no source-data file or scientific formula was changed by the UI work.
- PR checks and browser QA must be green before merge. A merge to main may auto-deploy to Render; obtain separate explicit authorization first.

**Status labels:** IMPLEMENTED means present and tested; IN_PROGRESS means partially wired; PROPOSED means architecture only. Do not present proposed modules as working functionality.
