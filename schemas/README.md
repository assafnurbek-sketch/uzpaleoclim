# UzPaC Data Schemas

These JSON Schema templates define the minimum metadata expected for future ingestion. They do not retroactively certify existing CSV or text data.

- `dataset_registry.schema.json`: registry-level identifiers, source locations and provenance classes.
- `proxy_measurement.schema.json`: one measured proxy datum with original chronology, units, age uncertainty and laboratory metadata.
- `archaeobotanical_sample.schema.json`: excavated sample, stratigraphic context, recovery method and taxon-level remains.

## Important data rules

1. Retain the original age exactly as supplied by the source. Store its unit and BP reference year separately.
2. Keep converted calendar years and calibrated age ranges as derived fields; never overwrite raw age.
3. Do not mix site-level estimates with context-level sample records.
4. Archaeobotanical counts require recovery method and sample volume / mass to be comparable.
5. A modelled or interpolated field must not be assigned the OBSERVED class.
6. Existing records should enter ANALYSIS_READY only after independent source and chronology review.
