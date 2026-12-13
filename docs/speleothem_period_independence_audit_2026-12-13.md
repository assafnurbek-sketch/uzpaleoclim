# Speleothem proxy period-independence audit — 2026-12-13

## Audit finding

The published speleothem source pipeline was not restricted to 300–400 CE. The restriction was introduced at the user-interface/API boundary: the export panel reused the platform-wide `start` and `end` inputs, and the CSV endpoint supplied 300 and 400 as fallback values when query parameters were absent. The panel itself only exposed a CSV download button, not a descriptive analysis.

## Source time coverage observed in the repository

The age columns in the five NOAA source tables were scanned directly. The following are the minimum/maximum envelopes of the signed year coordinate calculated as `1950 - age_calBP`; negative values are pre-CE. These envelopes do not imply continuous sampling:

| Core | Rows with at least one valid isotope | Available signed-year envelope |
|---|---:|---:|
| TON-1 | 3,791 | -132,109 to -6,019 |
| TON-2 | 2,467 | -112,872 to 2,008 |
| KS06A-H | 134 | -7,940 to -1,620 |
| KS08-2-H | 51 | -13,059 to -6,479 |
| KS08-6 | 46 | 632 to 1,098 CE |

For the old 300–400 CE filter, the NOAA tables contain exactly two TON-2 observations: 328 CE (depth 2.50 mm; 1,622 cal yr BP) and 395 CE (depth 2.40 mm; 1,555 cal yr BP). Both contain δ18O and δ13C, so the former export contains four isotope rows in total. The other four cores have no observations in that interval.

## Algorithm and code inventory

| File / function | Actual operation | Relationship to 300–400 CE | Decision |
|---|---|---|---|
| `scripts/build_speleothem_proxy_evidence.py::parse_noaa_speleothem_file` | Parses source-declared NOAA columns; normalizes source-declared cal ka BP to cal yr BP | No fixed CE window | Retain as general source-ingestion logic |
| `scripts/build_speleothem_proxy_evidence.py::_z_scores` | Calculates population z-scores within each complete core/isotope series | No fixed CE window; uses the full source series, not the selected display window | Retain, label as relative within-series standardization only |
| `scripts/build_speleothem_proxy_evidence.py::build_proxy_records` | Builds ten independent core/isotope series; attaches chronology status only under existing exact-depth rules | Processes all available source rows | Retain as period-independent evidence builder |
| `uzpac/api/evidence_analysis.py::build_speleothem_proxy_evidence` | Converts cal yr BP to CE using 1950 − age and optionally filters an inclusive CE interval | The filter itself is general, but its old caller always supplied the platform's 300–400 defaults | Generalized: no bounds now means the full archive; bounds remain optional |
| `app_web.py::downloadSpeleothemProxyEvidence` | Requests and downloads a CSV | Previously read global page fields, whose defaults were 300 and 400 | Decoupled: now reads dedicated speleothem period fields; blank fields mean all available records |
| `app_web.py::/api/speleothem_proxy_evidence.csv` | Serializes source observations to CSV | Previously defaulted to 300–400 when query parameters were absent | Generalized: no bounds means all available records |
| `app_web.py::/api/speleothem_proxy_evidence.json` | New summary endpoint | No fixed period | Added for descriptive analysis by core and isotope |
| `app_web.py` global `start`/`end` fields and `/api/data_analysis` defaults | Defaults for the wider site-analysis workflow | Still default to 300–400 for the general site-analysis example; the speleothem inventory attached to this response now loads the full archive independently | Retained as separate platform defaults, not proxy algorithm constants |
| `.github/workflows/scientific-validation.yml` Case 11 command | Generates a reproducible archaeological report for its named test case | Explicitly runs the archaeological Case 11 window 300–400 | Retained: a named regression/reproducibility case, not a speleothem limit |
| `README.md` CLI example | Demonstrates one historical-analysis invocation | Illustrative example only | Retained as documentation example |

## New descriptive analysis

The speleothem panel now has its own optional CE start/end fields, independent from the general site-analysis period. With both fields blank, it reports the complete published archive. With both supplied, it filters that interval. Supplying only one bound or an invalid interval is rejected.

For every individual site/core/isotope series the summary reports:
- available observation count and source time coverage;
- selected observation count and selected CE coverage;
- mean, population standard deviation, minimum and maximum of the original isotope values in ‰ VPDB.

No records are pooled across cores or isotope types. The union coverage envelope is explicitly labelled as an envelope, not continuous coverage. CSV export uses the same optional period controls.

## Scientific boundaries

- `age_calBP` is converted to CE using the source archive's 1950 CE reference: `year_CE = 1950 - age_calBP`.
- δ¹⁸O and δ¹³C remain distinct proxies with their source units and interpretations.
- Descriptive statistics are not temperature or precipitation estimates.
- Within-core z-scores are relative standardized proxy values, not physical climate variables.
- No interpolation, extrapolation, cross-core averaging, or synthetic observations are introduced.
- Modern instrumental transfer calibration remains pending; scientifically calibrated transfer-function models remain 0.

## Preservation and scope

No NOAA source values, chronology tables, legacy formula coefficients, caches, or prior reconstruction outputs are changed. The 300–400 CE archaeological Case 11 validation remains intact. This change only makes the speleothem analysis/export period-independent and adds descriptive summaries.
