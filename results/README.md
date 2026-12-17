# Legacy generated results — inventory and use restrictions

**Inventory snapshot:** 2026-12-15  
**Scope:** tracked files under `results/` after removal of unverified Axsikent–Qanqa legacy outputs.

## Inventory

The directory contains 161 tracked files after cleanup:

| Format | Count |
|---|---:|
| CSV | 87 |
| HTML | 68 |
| GeoJSON | 3 |
| JSON | 1 |

Additional filename patterns:

- 67 filenames include the period label `300_400_CE`.
- 25 filenames include a negative-year range.
- 7 files use the `MASTER_` prefix.
- 56 files use the `SEASONAL_` prefix.
- No per-file or directory-wide manifest/provenance file was found under `results/`.

These counts describe filenames and file types, not scientific validity.

## High-priority aggregate-series finding

The tracked file `series_220_1900_2025.csv` was parsed as a quoted CSV on the inspected revision:

- 16,720 rows across 220 site IDs; exactly 76 rows per site.
- The actual year axis is **1950–2025**, despite the filename containing `1900_2025`.
- 16,698 rows (99.87%) have `series_mode=synthesized_1900_2025`.
- The remaining 22 rows have `series_mode=ml_top3_direct`: 8 for Axsikent, 8 for Qanqa and 6 for Siypantosh. “Direct” here identifies a legacy model-output mode, not a measured climate observation.
- `geo_unit` is blank in all 16,720 rows.
- The file has no row-level source ID, calibration record, uncertainty field or reproducible run manifest.

**Use restriction:** do not use this file as a 1900–2025 observational climate dataset, a paleoclimate reconstruction, a calibration target, or ML training/validation data. Preserve it as an unverified legacy output pending lineage review.

## Classification

Unless an individual result is accompanied by a complete, independently reviewed run manifest, classify it as:

`UNVERIFIED_LEGACY_OUTPUT`

Examples inspected:

- `MASTER_Axsikent_IV_asr_300_400_CE.csv` contains δ18O, δ13C, tree-ring, air temperature, feels-like temperature, precipitation, river discharge, aridity, crop and yield fields. The file has no row-level source, method-version, calibration, uncertainty, or run-provenance columns.
- `SEASONAL_Axsikent_300_400_CE.csv` contains seasonal summary values but no source or run manifest.
- `complete_uzb_climate_ai_report.html` combines instrumental-period values with 2050–2100 scenario projections. The associated projection CSV contains predicted δ18O, temperature and precipitation values without a validated proxy-specific transfer function or calibrated uncertainty.
- `uzb_calibrated_temp_precip_2100.csv` is a legacy scenario output, not an independently validated forecast.

The presence of plausible-looking numbers, a site name, or a historical period in a filename does not establish that the values are observations or validated reconstructions.

## Use restrictions

Until each result is reconciled to its source inputs and calculation version:

1. Do not present these files as measured archaeological-site climate observations.
2. Do not use them as calibration targets or ML training data.
3. Do not use them as independent validation evidence.
4. Do not cite their numerical values as paleoclimate reconstructions.
5. Do not merge them into the current proxy evidence product.

A result may be reclassified only after a reproducible manifest records at minimum:

- input dataset IDs, source URLs/DOIs, local file hashes and retrieval/version metadata;
- site ID, coordinate provenance, grid cell and spatial resolution where relevant;
- selected calendar period and explicit BCE/CE convention;
- formula/model IDs and versions, parameters and code commit SHA;
- units, transformations, missing-data treatment and any interpolation;
- uncertainty and validation results, including baseline comparisons;
- a clear status separating observation, descriptive proxy evidence, exploratory output and validated reconstruction.

## Removed unverified Axsikent–Qanqa outputs

The paired `axsikent_qanqa_paleo_300_400_CE` CSV/HTML, per-site 300–400 CE ML/seasonal/master/agro outputs for Axsikent and Qanqa, and legacy `COMPARE_*_300_400_CE` exports containing these targets were removed because their values lacked verified site-specific paleoclimate calibration and provenance. They must not be restored or cited as scientific reconstructions.

## Preservation

The unverified Axsikent–Qanqa paired 300–400 CE reconstruction, its site-specific 300–400 CE ML/seasonal/master/agro outputs, and legacy multi-site comparison exports containing these targets were removed from the current repository tree. Canonical Axsikent and Qanqa site records and their separate modern-climate source files were retained. Git history still contains prior versions; they are no longer available as current project results. Other result files were not changed.

## Scientific quarantine (2026-12-18)

59 legacy CSVs are excluded from active runtime and downloads; see `docs/csv_quarantine_manifest.json`. Archive originals remain intact. Missing citation alone is not proof of fabrication: other uncertain files require separate review. Do not regenerate or reinstate these legacy outputs until their scientific provenance and independent validation are established.
