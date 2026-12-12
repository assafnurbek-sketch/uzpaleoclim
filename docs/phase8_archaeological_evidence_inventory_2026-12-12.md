# Phase 8 — Archaeobotany evidence strategy and repository baseline

Date: 2026-12-12  
Base: `main` at `1163fc633c606c62fc53cbfe369f670054c9e7d0`  
Branch: `feature/phase8-archaeological-evidence-audit-2026-12-12`  
Status: **read-only baseline and scope correction; no archaeological observations imported and no scientific calculation changed**

## Scope and project direction

Phase 8 establishes an archaeobotany evidence section for UzPaC using traceable, openly accessible scholarly sources from relevant archaeological sites and historical-geographical oases. The section is intended to grow as sources are found and verified; it must not imply that every UzPaC climate site has been archaeobotanically investigated.

**Project-owner clarification (2026-12-12):** archaeobotanical investigations have not been conducted at Axsikent or Qanqa. Therefore these two sites are not targets for searching for nonexistent sample registers, flotation records, laboratory reports or archaeobotanical contexts. They must not be assigned archaeobotanical finds from other sites. If the project later obtains new excavated samples or published evidence, those can be assessed as new, separately sourced records.

The initial repository inventory below is a technical baseline. It does not independently establish the full state of archaeological research outside the repository.

## Verified repository facts

1. The current site registry is `data/uzb_archaeological_sites.json`. It contains:
   - Axsikent — `uzpac_site_001`, 40.88 N, 71.45 E, region `fergana_valley`.
   - Qanqa — `uzpac_site_002`, 40.87 N, 69.00 E, region `tashkent_oasis`.
   These are site-level records, not excavation-context or sample-level evidence.

2. A JSON Schema exists at `schemas/archaeobotanical_sample.schema.json`. It requires sample/site/context identifiers, sample material, recovery method, sample volume and mass fields, plant-remain records, and `provenance_class: OBSERVED`. Plant-remain records include taxon, plant part, preservation and count. The schema is a contract, not evidence that any samples have been ingested.

3. The recursive `main` tree contains the archaeological site registry and archaeobotanical schema, but no dedicated Axsikent/Qanqa archaeobotanical sample dataset, phytolith dataset, starch-grain dataset, pollen dataset, or charcoal-context dataset was found by filename inventory.

4. `data/axsikent_era5_1950_2025.csv` and `data/qanqa_era5_1950_2025.csv` contain annual temperature and precipitation columns. They are climate-context files, not archaeological finds and not evidence for ancient crop presence. Their source lineage and scientific eligibility must be evaluated separately.

5. `DATA_GOVERNANCE.md` specifies that archaeological contexts, samples, plant remains, phytolith/starch/pollen/charcoal records, isotopes and chronologies should be separate linked entities. It also explicitly warns that climate suitability is not evidence that a crop was cultivated.

## Initial repository gap register

| ID | Finding | Status | Consequence |
|---|---|---|---|
| P8-01 | Site-level Axsikent and Qanqa identifiers exist | VERIFIED in repository | Stable site links can be used; do not regenerate IDs |
| P8-02 | Archaeobotanical sample schema exists | VERIFIED in repository | Contract can guide future ingestion, but is not a dataset |
| P8-03 | No Axsikent/Qanqa archaeobotanical sample dataset found in tracked tree | NOT PRESENT in repository inventory | Do not create site-level crop occurrence or abundance records |
| P8-04 | Dedicated phytolith/starch/pollen records not found by filename inventory | NOT PRESENT in repository inventory | These evidence types must not be inferred |
| P8-05 | Annual ERA5 site files exist | PRESENT; provenance/eligibility separate | Must not be conflated with archaeological observations |
| P8-06 | Sample-level chronology and primary-source links not established in repository | NOT PRESENT in repository inventory | No archaeological-to-climate temporal alignment can be claimed |

## Scientific safeguards

- Treat Axsikent and Qanqa as sites without archaeobotanical investigations, according to the project owner's clarification. Do not spend the current workstream trying to locate sample-level data that are not known to exist there.
- Build the archaeobotany section from openly accessible scholarly sources for other relevant archaeological sites and historical-geographical oases, as those sources are identified and assessed.
- A find from one site must never be copied, spatially reassigned or attributed to Axsikent or Qanqa merely because the site lies in the same valley/oasis or has a similar chronology.
- For every imported published record, preserve exact source citation and page/table/figure, original site and context terminology, chronology and its uncertainty, taxonomic identification level, plant part, preservation, count/mass where reported, recovery/sampling method where reported, and any missing fields.
- Missing source details must remain explicitly unknown; never fabricate sample IDs, stratigraphic contexts, recovery methods, counts or dates.
- Do not convert crop presence, absence, counts or suitability directly into temperature or precipitation values.
- Preserve the original wording/taxon identification and distinguish species-level identification from genus, family, morphotype or tentative identification.
- Keep observed archaeological evidence (`OBSERVED`) separate from proxy measurements (`PROXY`), modern gridded climate (`MODELLED`) and synthetic tests (`SYNTHETIC`).
- No existing raw files, caches, reports, registry entries or results were changed in this task.

## Next bounded task

Create a literature-led source inventory for archaeobotanical studies from relevant Central Asian / Uzbekistan archaeological sites and oases. Search only for sources that can be inspected and cited. Prioritise records that provide primary archaeobotanical observations; record secondary syntheses separately. For each candidate source, capture bibliographic identity, access/open status, studied site and context, chronology, methods (including flotation/sieving and mesh size if stated), taxa and identification confidence, plant parts/preservation, quantitative results, and page/table/figure references. Do not ingest records until the source has been checked and the site/context attribution is unambiguous.

## Validation performed

- Inspected the recursive Git tree at the stated `main` commit for archaeobotanical, phytolith, starch, pollen, charcoal and site-specific sample files.
- Read the site registry, archaeobotanical sample schema, dataset registry, and data-governance specification.
- Confirmed the two annual site climate CSVs have only `year`, `temp_mean_C` and `precip_mm` columns; they are not archaeobotanical sample records.
- Documentation-only change. No runtime tests were applicable; no code or data was modified.
