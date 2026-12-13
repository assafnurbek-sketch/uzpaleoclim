# UzPaC Data Governance and Provenance

**Status:** working specification based on repository inspection on 2026-12-12. It does not claim that every source has passed scientific validation.

## Provenance classes

Every value exposed by the platform must be classified:

- `OBSERVED`: directly measured observations, for example a traceable weather-station record.
- Gridded historical archive / reanalysis outputs should be marked `MODELLED` until the exact upstream product is identified.
- `PROXY`: measured material that indirectly records environmental conditions (speleothem isotope, tree-ring, ice-core).
- `RECONSTRUCTED`: environmental estimate calibrated from proxy evidence.
- `MODELLED`: numerical/statistical model output (for example gridded hydrology or crop suitability).
- `SCENARIO`: conditional future / what-if output.
- `SYNTHETIC`: generated test, demonstration, or heuristic values.

Never present a proxy as a direct temperature reading, model output as a local observation, or synthetic data as real measurements.

## Immutable data lifecycle

1. **RAW** — original bytes unchanged; save source URL, access date, licence, citation, checksum and original file name.
2. **PROCESSED** — parsed values with parser version; never overwrite RAW.
3. **ANALYSIS_READY** — harmonised chronology, units, coordinates, quality flags and missing-value policy.
4. **RESULTS** — model outputs linked to exact input versions, code commit and configuration.

Derived records should include `dataset_id`, `source_id`, `source_file`, `provenance_class`, `processing_version` and UTC creation time. Preserve raw and transformed values in separate fields.

## Current repository inventory and known gaps

| Dataset | Current path | Status / next check |
|---|---|---|
| Archaeological sites | `data/master_220_sites.json` | 220 records / unique IDs; region is empty in inspected version; repeated names need identity review |
| Kesang speleothem | `clean_ks06a.csv`, `clean_ks08.csv`, d13C variants | Age unit, BP reference year, proxy units and citations need verification |
| Tonnel'naya speleothem | `clean_ton1.csv`, `clean_ton2.csv`, d13C variants | Age convention, value units and citations need verification |
| Tree rings | `data/kyrg_treering_master.csv` | Verify species, site, chronology, detrending and source citation |
| Guliya ice | `data/external_sources/guliya_ice_2437_guliya-d18o.txt` | Source-specific NOAA 2004-057 parser now reads declared 1000–1990 CE decadal d18O rows; other variants remain disabled pending review |
| Solar forcing | `data/external_sources/solar_tsi_steinhilber2012-noaa.txt` | Source-specific NOAA 12894 parser reads named TSI column and converts `cal yr BP` using 1950 reference; TSI is anomaly relative to PMOD 1986 minimum and 22-year averaged |
| Volcanic forcing | `NATURAL_FORCING` in `paleo_master_cli.py` | Sparse curated points need references, units and interpolation justification |
| Gridded modern climate | `data/era5_archive_daily_*.json`, `data/era5_master_*.csv` | Classify as MODELLED / gridded archive; daily and annual caches require matching source metadata and SHA-256 sidecars; legacy unverified caches are rejected |
| Seasonal baseline | `data/era5_seasonal_*.json` | Only new Open-Meteo archive caches with metadata are accepted |
| Hydrology | `data/external_sources/glofas_*.json` | Require source URL, product/version, coordinates, units, temporal coverage and a matching SHA-256 sidecar; modelled discharge is not a local gauge observation |
| Soil | `soil_self_healing.py` | SoilGrids profiles are current gridded model estimates, not ancient soil observations; empirical bonitet scoring remains unvalidated |
| Anomaly results | `results/all_sites_3stage_anomalies.csv` | Previous audit found zero ML records and empty Stage1–Stage3 fields; regenerate before use |

A machine-readable starting register is stored in `data/dataset_registry.json`. Entries flagged for review must not be used as if their chronology or units were verified.

## Archaeology and archaeobotany data model

Keep archaeological evidence separate from climate-proxy tables, then link it through stable IDs.

Recommended entities:
- `sites`: stable ID, name variants, region, coordinates, CRS, positional uncertainty and source.
- `contexts`: context / trench / locus ID, site ID, stratigraphy, period range, excavation project and dating.
- `archaeobotanical_samples`: sample ID, context, volume/mass, recovery method, mesh size, lab, analyst and date.
- `plant_remains`: taxon, identification level, plant part, count, mass, preservation, ubiquity and notes.
- `phytolith_records`, `starch_records`, `pollen_records`, `charcoal_records`: method, reference collection, lab, counts and confidence.
- `isotope_records`: material, isotope, value, units, lab, standards, analytical error and pretreatment.
- `chronologies`: raw age, unit, BP reference year, calibration curve, lab code, probability interval and calibrated range.

For Axsikent and Qanqa, connect finds such as grape, apple, peach, rice, wheat, pistachio, cotton or jiyda to their actual excavation context and sample record. A climate suitability score is not evidence that a crop was cultivated.

## Chronology and spatial standards

Never infer time scale from a numeric value's magnitude. Declare CE, BP (with reference year), ka BP (with scale factor), calibrated radiocarbon age, or depth tied to an age-depth model. Store original and converted age fields separately, with age uncertainty.

Coordinates need an explicit CRS (EPSG:4326 only when confirmed), precision, source and uncertainty. Record a river basin ID and source; do not infer river identity from proximity alone.

## Analysis-ready data gate

Require schema / range / missingness checks, chronology and unit review, duplicate / outlier review, CRS validation, source citation, access date, licence, checksum, and independent parser comparison with original material. A failed gate must produce a visible quality warning, not a silent fallback.

## Known site-register audit

Inspection found 220 records and 220 distinct `site_id` values, but 215 distinct names. Five repeated-name groups were Devatepa, Jiydamozortepa, Mozortepa, Nomsiztepa and Zargʻaldaqtepa. These are not automatically duplicate archaeological sites; preserve their separate IDs until the identity is resolved. All 220 `region` strings were empty. At that audit, 19 of 220 sites had an ML CSV flag; this is a coverage indicator, not proof the other 201 lack source evidence.

Use FAIR principles: every public dataset should include a description, citation, version, licence, variables, units, chronology, processing methods, missing-data policy and limitations.
