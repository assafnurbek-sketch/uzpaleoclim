# Phase 8 — Axsikent–Qanqa archaeological evidence inventory

Date: 2026-12-12  
Base: `main` at `1163fc633c606c62fc53cbfe369f670054c9e7d0`  
Branch: `feature/phase8-archaeological-evidence-audit-2026-12-12`  
Status: **initial read-only inventory; no archaeological observations imported and no scientific calculation changed**

## Scope

This is the first task in the archaeological-evidence integration workstream described in the UzPaC independent-validation plan. The purpose is to establish what archaeological and archaeobotanical evidence is actually present in the repository before designing an analysis-ready integration. Archaeological evidence must remain distinct from climate proxies and model outputs.

## Verified repository facts

1. The current site registry is `data/uzb_archaeological_sites.json`. It contains explicit records for:
   - Axsikent — `uzpac_site_001`, 40.88 N, 71.45 E, region `fergana_valley`.
   - Qanqa — `uzpac_site_002`, 40.87 N, 69.00 E, region `tashkent_oasis`.
   These are site-level records, not excavation-context or sample-level evidence.

2. A JSON Schema exists at `schemas/archaeobotanical_sample.schema.json`. It requires sample/site/context identifiers, sample material, recovery method, sample volume and mass fields, plant-remain records, and `provenance_class: OBSERVED`. Plant-remain records include taxon, plant part, preservation and count. The schema is a contract, not evidence that any samples have been ingested.

3. The recursive `main` tree contains the archaeological site registry and archaeobotanical schema, but no dedicated Axsikent/Qanqa archaeobotanical sample dataset, phytolith dataset, starch-grain dataset, pollen dataset, or charcoal-context dataset was found by filename inventory.

4. `data/axsikent_era5_1950_2025.csv` and `data/qanqa_era5_1950_2025.csv` contain annual temperature and precipitation columns. They are climate-context files, not archaeological finds and not evidence for ancient crop presence. Their source lineage and scientific eligibility must be evaluated separately.

5. `DATA_GOVERNANCE.md` specifies that archaeological contexts, samples, plant remains, phytolith/starch/pollen/charcoal records, isotopes and chronologies should be separate linked entities. It also explicitly warns that climate suitability is not evidence that a crop was cultivated.

6. The current registry and schemas do not establish, for any individual Axsikent or Qanqa plant find, an excavation context, sample identifier, recovery method, sample volume, laboratory identification, preservation state, count, chronology, or primary publication/source.

## Initial gap register

| ID | Finding | Status | Consequence |
|---|---|---|---|
| P8-01 | Site-level Axsikent and Qanqa identifiers exist | VERIFIED in repository | Stable site links can be used; do not regenerate IDs |
| P8-02 | Archaeobotanical sample schema exists | VERIFIED in repository | Contract can guide future ingestion, but is not a dataset |
| P8-03 | Context-linked archaeobotanical sample records not found in tracked tree | NOT FOUND in repository inventory | No crop occurrence or abundance analysis can yet be run |
| P8-04 | Dedicated phytolith/starch/pollen records not found by filename inventory | NOT FOUND in repository inventory | These evidence types must not be inferred from plant-remain records |
| P8-05 | Annual ERA5 site files exist | PRESENT; provenance/eligibility separate | Must not be conflated with archaeological observations |
| P8-06 | Sample-level chronology and primary-source links not established | NOT VERIFIED | No archaeological-to-climate temporal alignment yet |

## Scientific safeguards

- Do not create sample records from remembered or literature-mentioned crop names without the original excavation publication or field/laboratory record.
- Do not turn the known mentions of grape, apple, peach, rice, wheat, pistachio, cotton or jiyda into observed site records unless each occurrence is traceable to a source, context and sample.
- Do not convert crop presence, absence, counts or suitability directly into temperature or precipitation values.
- Preserve the original wording/taxon identification and distinguish species-level identification from genus, family, morphotype or tentative identification.
- Keep observed archaeological evidence (`OBSERVED`) separate from proxy measurements (`PROXY`), modern gridded climate (`MODELLED`) and synthetic tests (`SYNTHETIC`).
- No existing raw files, caches, reports, registry entries or results were changed in this task.

## Next bounded task

Obtain and audit the primary Axsikent and Qanqa archaeobotanical source records/publications. For every candidate find, capture the exact citation/page/table, site and context, sample/recovery method, taxonomic confidence, plant part, preservation, count or mass, and chronology evidence. Only after source-level review should the ingestion schema or analysis code be extended.

## Validation performed

- Inspected the recursive Git tree at the stated `main` commit for archaeobotanical, phytolith, starch, pollen, charcoal and site-specific sample files.
- Read the site registry, archaeobotanical sample schema, dataset registry, and data-governance specification.
- Confirmed the two annual site climate CSVs have only `year`, `temp_mean_C` and `precip_mm` columns; they are not archaeobotanical sample records.
- Documentation-only change. No runtime tests were applicable; no code or data was modified.
