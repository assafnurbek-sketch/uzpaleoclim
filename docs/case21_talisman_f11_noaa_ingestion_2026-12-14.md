# Case 21 — Talisman F11 NOAA source ingestion

## Scope

This importer preserves the three NOAA/NCEI F11 text files as separate, unmodified source artifacts. It does not merge their time axes, interpolate observations, calculate a climate variable, or create an age-depth model.

Dataset DOI: https://doi.org/10.25921/wasd-k028  
Publication DOI: https://doi.org/10.1073/pnas.2321645121  
NOAA study: https://www.ncei.noaa.gov/access/paleo-search/study/39720

## Source files and coverage

| File | NOAA collection | Declared coverage | Interpretation |
|---|---|---:|---|
| tan2024-f11_iso.txt | F11_iso | 7774–656 cal yr BP | Stable isotope series (δ18O, δ13C) |
| tan2024-f11_trace.txt | F11_trace | 7763–717 cal yr BP | Trace-element series, including Sr/Ca |
| tan2024-f11_drought.txt | F11_drought | 7760–716 cal yr BP | Published derived drought/PCA index |

The coverage limits are read from each NOAA file's header and validated independently. The three files must not be treated as a shared, identical time grid. The drought/PCA index is a derived published series, not an independent fourth proxy and not precipitation in mm or temperature in °C.

## Chronology evidence

The NOAA isotope and trace files expose the F11 U-Th chronology table. The NOAA header identifies fields including:

- `depth_top_mm`
- uranium/thorium concentration and isotope fields
- `age_corr_BP1950`
- `age_corr_2s_yr`
- `date_used`

The published chronology contains 33 dated horizons. The age and 2σ values in this table are marginal dated-horizon values. They are not per-observation age uncertainties and do not provide cross-depth covariance or the complete COPRA age-model posterior. The importer validates the presence of 33 dated-horizon rows in each file that carries the chronology table, but it does not interpolate these uncertainties to proxy observations.

## Import behavior

Run from the repository root:

```bash
python scripts/ingest_talisman_f11_noaa.py
```

By default, untouched source files and `manifest.json` are written to `data/raw/talisman_f11/`. A different destination can be supplied with `--output-dir`.

Safety properties:

1. All three downloads are fetched and validated before any file is written.
2. Collection name, first/last year, time unit and dataset DOI must match the registered NOAA metadata.
3. Isotope and trace files must each expose the 33-row U-Th chronology table.
4. Existing files are never silently overwritten if their bytes differ.
5. The manifest records source URL, byte length, SHA-256, retrieval time and extracted header metadata.
6. No chronology interpolation, resampling, proxy compositing, or proxy-to-climate conversion occurs.

The test suite uses synthetic text fixtures only to test parser and failure behavior. Those fixtures are not paleoclimate observations and are never written to the data directory by the tests.

## Known limitations

- The full COPRA posterior/ensemble and cross-depth age covariance are not included by this importer.
- The exact NOAA variable-definition block for every proxy column must be inspected from the downloaded original files before any downstream parsing or unit conversion is implemented.
- Sr/Ca and isotope observations retain their native proxy meaning; no direct temperature or precipitation conversion is authorized.
- Numerical comparison with UzPaC or other regional reconstructions remains out of scope until chronology harmonization and proxy/season comparability are independently reviewed.

## Source citations

- Tan et al. (2024), PNAS 121, e2321645121: https://doi.org/10.1073/pnas.2321645121
- NOAA/NCEI dataset 39720, DOI 10.25921/wasd-k028: https://doi.org/10.25921/wasd-k028
- NOAA source files are distributed under the CC0 1.0 license according to the NOAA catalog metadata.
