# UzPaC archaeological passports: evidence staging (2026-12-17)

This **reserve ledger** covers the 220 immutable canonical site IDs and legacy IDs
without changing either registry, station mappings, weather data, runtime or Render.
Names and coordinates are preserved byte-for-value from the canonical JSON.

## Final audit disposition — staging complete, scientific identity review open

- All 220/220 records have a final staging disposition. 8,157 candidate rows
  parsed from the 807-page archived register. 208/220 (94.5%) have at least
  one VMQ-846 name candidate, **not an identity accuracy rate** (1,175 retained
  candidate rows). 12 have no candidate, including explicit conflict cases.
- Mutually exclusive statuses: 10 previously reviewed name/context matches;
  142 single screened candidates; 45 multiple/unscreened candidates; 6
  complex/component reviews; 5 explicit identity conflicts; 2 shared-entry
  reviews; 10 plain no-name-match records.
- 101 listed-object date intervals conservatively parsed; these are **not
  occupation lifespans**. CE negative years denote BCE (no year zero).
  13 pre-existing source-backed geographic assignments, 10 existing cited
  chronologies, 48 IDs with external record evidence, 23 IDs with numeric
  coordinate comparison (13 within 1 km against all available numeric
  references, 10 with at least one divergent reference). 1 malformed coordinate
  reference without numeric comparison; 196 without compared coordinates.
- Ownership left blank except the two previously reviewed entries. No
  unsupported mapping of PDF right-hand cells.
- PDF extraction is not spatially faithful: review page and map before
  approval. Candidate search is not exhaustive; listed object dates must not
  be treated as occupation dates.
- GIS screening: 190 canonical points lie in a single interior region in the
  pinned community OSM-derived geometry; 15 overlap, 10 lie near boundaries,
  and 5 are outside polygons. Four district layers cover 58 geometries; 4
  canonical points have a single interior district, 186 lack an applicable
  layer, 30 require region review first. Community geometry is not official
  cadastral data, and a point's polygon does not establish site identity.
  The Tashkent city/region overlaps are retained rather than resolved by guess.
- DEM triage (mutually exclusive): 47 priority coordinate/identity reviews
  (do not use for site-local interpretation before review); 7 source-concordant
  screens with no flagged conflict (still not independently validated);
  166 canonical-point-only exploratory screens. **None is promoted to a
  production-certified site coordinate.** DEM sampling is a separate step.
- No canonical names, coordinates or runtime data changed. The audit is closed
  as a reserve working ledger, not as 220 confirmed archaeological passports.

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
* `administrative_point_screen.csv`: polygon membership and border/overlap flags for all 220 original points.
* `administrative_boundary_sources.json`: five pinned source files, SHA-256, Git blob hashes and license notes.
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
  export not verified; an attempted live connection produced a protocol error; no claim that all 220 were matched).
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
- UNESCO inscribed property component table (https://whc.unesco.org/en/list/1675/maps/) provides newer coordinates for Poykent, Chor Bakr and Varakhsha, among others. Retain the earlier divergent references rather than silently correcting points.
- 102 Maracanda and 004 Afrosiyob require historical extent/identity review; 008, 021, 033, 041, 052 and 194 require whole-site/component review.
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
  --admin data/archaeological_passports/administrative_point_screen.csv \
  --out /tmp/uzpac-passports
python -m unittest discover -s tests -p test_archaeological_passports.py -v
```

To independently reproduce the GIS screen, retrieve the five exact files from the pinned URLs in administrative_boundary_sources.json into a local directory, then run:

```sh
python scripts/screen_archaeological_admin.py \
  --sites data/uzb_archaeological_sites.json \
  --boundaries /tmp/uzpac-boundaries \
  --manifest data/archaeological_passports/administrative_boundary_sources.json \
  --out /tmp/uzpac-admin.csv
```

The 220-site canonical/legacy input snapshot is base
`873055fb450b48e379a8657ff146b1873a4aada2`. Tests validate ID/data contracts
and explicit conflict gates, not archaeological conclusions.
