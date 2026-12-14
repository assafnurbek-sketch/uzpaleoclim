# CSV coordinate provenance

Site-aware CSV downloads are enriched at download time from the canonical
220-site registry. Original files in the repository are not rewritten.

## Coordinate columns

- `canonical_site_id`: stable UzPaC site identifier.
- `site_latitude`, `site_longitude`: registry coordinates in decimal degrees.
- `coordinate_crs`: `EPSG:4326` (WGS 84).
- `coordinate_units`: `decimal_degrees`.
- `coordinate_source`: the source label recorded in the canonical registry.
- `coordinate_status`: `registry_recorded_source_not_independently_verified`
  when a registry record is matched; otherwise
  `missing_or_unmatched_site_identity`.
- `coordinate_precision_m`: blank until a documented precision estimate exists.

Rows are matched by canonical site ID, legacy numeric site ID, or a unique exact
site name. Ambiguous names and unmatched IDs do not receive guessed coordinates.

## Historical ERA5 anomaly CSV

The historical climate anomaly export additionally records the selected site's
coordinates, the requested coordinates, the actual ERA5 grid-cell coordinates,
nearest-cell selection, model/source identifiers, source DOI and URL, analysis
period, baseline period, export timestamp and software version. Site coordinates
and ERA5 grid-cell coordinates are separate fields because the nearest reanalysis
grid cell need not coincide with the archaeological site point.

The coordinate source label is retained as recorded metadata; it is not presented
as independent geospatial verification. Existing climate values and source files
are not altered by this export enrichment.
