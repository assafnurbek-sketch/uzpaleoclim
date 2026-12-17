# UzPaC archaeological passports: evidence staging (2026-12-17)

This **reserve ledger** covers the 220 immutable canonical site IDs and legacy IDs
without changing either registry, station mappings, weather data, runtime or Render.
Names and coordinates are preserved byte-for-value from the canonical JSON.

## Audit results

- 220/220 records screened, 8,156 candidate register rows parsed from all 807 pages.
- 192/220 (87.3%) have at least one VMQ-846 name candidate; this is **search
  coverage, not identity accuracy or scientific validation**.
- 10 previously reviewed name/context matches (2 ownership cells reviewed); 132
  single coarse-geography-screened candidates; 47 multiple/unscreened candidate
  records; 2 shared-entry conflicts; 4 explicit identity conflicts; 25 without
  a found name candidate in the current selection logic. Some conflict records
  have candidate rows. The categories are mutually exclusive.
- 95 proposed listed-object date intervals conservatively parsed; original
  chronology is retained. They are **not occupation lifespans**, CE negative
  years denote BCE (no year zero), and no numeric occupation bounds are invented.
- 13 pre-existing source-backed geographic assignments, 10 existing cited
  chronologies, external record evidence for 35 IDs, coordinate comparisons
  for 19 IDs. No new canonical classification is promoted.
- Ownership left blank except the two previously reviewed entries. No
  unsupported mapping of PDF right-hand cells.
- PDF extraction is not spatially faithful; **review page and map before
  approval**, including district, address and period. Category and address
  may be incomplete on page transitions; candidate search is not exhaustive.

## Files

* `passports.csv`: one UZ/EN staging row per immutable ID; proper names retained
  when a source-reported spelling is unavailable. The search-only spellings
  and independent names are not accepted aliases.
* `register_candidates.csv`: all retained name candidates with page, entry,
  original period/address extraction, match score and coarse region screen.
  The score ranks string evidence, not an estimated probability.
* `external_sources.json`: manually curated public source comparisons and
  matching claims, including competing identities; `independent_evidence.csv`
  adds distances where numeric coordinates are interpretable.
* `summary.json`: counts and archived input SHA-256.
* `manifest.json`: input/output hashes (manifest excludes itself).

The archived register is the repository's `data/official-heritage-register`
branch, `data/official_heritage_register/vmq_846_2019_heritage_register_2026-05-13.txt`,
Git blob `bea7309351af5289135f834e1807484dcfffe489`; SHA-256
`6fa9655d8dc0399a8363b1bb9e5a1715e6d09f11e8c4da5c6daf51a8387f63ea`.
This is the archived 13 May 2026 revision, not a check of the law as of today.
Official source: https://www.lex.uz/acts/-4543266?ONDATE=13.05.2026+00 .
The script rejects different source hashes. A new legal version must be separately reviewed.

Additional sources:
- Official archaeology portal https://www.uzarchaeology.uz/map (record-level
  export not verified; no claim that all 220 were matched).
- CAAL https://uclcaal.org/database/ (public viewer has location/zoom limits;
  authorized research access may be requested; no export/bypass attempted).
- UNESCO State Party Tentative List refs 5500, 6649, 5293, 5311, 5298, 5299,
  7051 and archaeological publications in the evidence table. Tentative
  List material is the submitting state's responsibility, not UNESCO
  independent validation. Ref 6649 table headings appear inverted; coordinate
  order interpreted geographically and annotated. Ref 5293 contains invalid
  minutes; other malformed locations are not silently corrected.

## High-priority review before DEM/microclimate

- 003 vs 031: UNESCO 6649 UZ-28 is Pop/Chilhujra/Chillamozortepa, very close
  to ID 031, while the same name is present in Quva in VMQ. ID 003 must not
  be merged with 031 or reidentified using that source.
- 006 and 038 share a candidate Dalvarzintepa register entry and differ in
  canonical points; no automatic deduplication.
- 013 Anghilak has a field-publication location discrepancy; 014 Antiochia's
  identity is disputed; 086 Koktepa vs 088 Payariq needs separation.
- 167 Tagisken is listed by a Kazakhstan source; country code and VMQ
  applicability require review. Keep it in the ledger.
- Other flagged source coordinate discrepancies include older UNESCO
  table values for Qanqa, Poykent, Chor Bakr, Shahruhiya, Varakhsha and Zarautsoy.
  A distance is a comparison, not a correction. Threshold 1 km is a triage
  choice, not a scientific accuracy requirement; retain all source values.
- No source coordinate exists for most IDs. Do not equate absence with
  agreement. For DEM, confirmation of physical location and actual elevation
  is separate from listed object-date verification.

## Reproduce

From repository root, retrieve the archived file from its existing branch,
without checkout or modifying any existing branch:

```sh
git fetch origin data/official-heritage-register
git show FETCH_HEAD:data/official_heritage_register/vmq_846_2019_heritage_register_2026-05-13.txt > /tmp/uzpac-register.txt
python scripts/build_archaeological_passports.py \
  --sites data/uzb_archaeological_sites.json \
  --legacy data/master_220_sites.json \
  --reviewed data/official_heritage_register/site_enrichment.json \
  --register /tmp/uzpac-register.txt \
  --external data/archaeological_passports/external_sources.json \
  --out /tmp/uzpac-passports
python -m unittest discover -s tests -p test_archaeological_passports.py -v
```

The 220-site canonical/legacy input snapshot is base
`873055fb450b48e379a8657ff146b1873a4aada2`. Tests validate ID/data contracts
and explicit conflict gates, not archaeological conclusions.
