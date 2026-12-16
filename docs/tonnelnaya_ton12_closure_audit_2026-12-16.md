# Tonnel'naya TON-1 / TON-2 — closure audit

**Audit date:** 2026-12-16  
**Repository base:** `main`  
**Audit branch:** `audit/tonnelnaya-ton12-closure-2026-12-16`  
**Scope:** Only TON-1 and TON-2 chronology, proxy interpretation, trace elements, cave-process inputs and modern calibration.  
**Change policy:** Read-only audit of existing source data. No source measurements, ages, cleaned series, formulas or production results were changed.

## Executive decision

The seven requested workstreams have been audited against the NOAA source files and the current repository. The audit identifies a viable path to a chronology ensemble, but it does **not** certify a new age model or quantitative climate reconstruction.

- Published isotope series are available for proxy-based paleo interpretation.
- The NOAA files contain **73 active U–Th horizons** (27 TON-1 and 46 TON-2), not 72. This count must be reconciled with the original publication/supplement before model fitting.
- The files also contain **16 hiatus boundaries** (7 TON-1 and 9 TON-2). Any age-depth model must preserve these discontinuities and must not interpolate across them.
- One TON-2 dated horizon at 1.5 mm is inconsistent with the NOAA isotope age series by **259 years**, exceeding its source-reported 2σ uncertainty of 92 years. It must be investigated, not silently corrected or removed.
- Independent Gaussian perturbation of adjacent U–Th dates would frequently violate stratigraphic order for several horizon pairs. A naïve Monte Carlo interpolation is therefore not an acceptable final age model.
- NOAA metadata identifies Sr/Ca and S/Ca trace-element files for both stalagmites, but these files are not currently integrated in the repository's TON proxy pipeline.
- The available cave-monitoring evidence is not a modern calibration time series. Modern precipitation/dripwater isotope series and modern/farmed calcite measurements were not found in the inspected repository evidence.
- **No accepted TON-1/TON-2 temperature (°C) or precipitation (mm) transfer function exists yet.**

## 1. Check TON-1 / TON-2 chronology inputs

The NOAA/WDS isotope source files were parsed directly from the repository's `main` branch. Both files include structured U–Th chronology tables with corrected age, depth, sample ID, date-used flag and corrected 2σ uncertainty.

| Metric | TON-1 | TON-2 | Total |
|---|---:|---:|---:|
| Isotope-table rows | 3,820 | 2,489 | 6,309 |
| Rows with finite age and depth | 3,820 | 2,489 | 6,309 |
| Active U–Th horizons (`date_used=yes`, non-hiatus) | 27 | 46 | **73** |
| Hiatus boundaries | 7 | 9 | **16** |
| Missing δ18O values | 29 | 22 | 51 |
| Missing δ13C values | 29 | 22 | 51 |
| Exact sample-depth / active-horizon matches | 27 | 46 | 73 |
| Samples outside dated-horizon range | 16 | 10 | 26 |
| Brackets crossing a hiatus | 162 | 218 | 380 |
| Source ages compared within a non-hiatus bracket or exact horizon | 3,642 | 2,261 | 5,903 |

The source-reported corrected 2σ widths range from **30–617 years** for TON-1 and **41–930 years** for TON-2. These are marginal horizon uncertainties, not observation-level posterior distributions.

### Critical chronology discrepancies

1. **72-versus-73 count:** earlier planning material refers to 72 dates. The two current NOAA files contain 27 + 46 = 73 active dated horizons. The original paper/supplement and SISAL v2 chronology export must be reconciled to determine whether one horizon is an additional/revised date or a count discrepancy.
2. **TON-2 age mismatch:** at depth 1.5 mm, U–Th sample `TON 2 -1` has corrected age 691 cal yr BP and 2σ = 92 years, while the isotope table assigns 950 cal yr BP at the same depth. The 259-year difference is outside the reported 2σ interval. This is a release-blocking discrepancy until the sample identity, depth convention and age entry are checked against the source publication/supplement.
3. **TON-1 small age reversals:** the isotope age column has eight adjacent depth steps where age decreases by 1 year. U–Th central ages themselves are strictly increasing with depth. The 1-year changes may reflect rounding, but should remain visible in validation rather than be silently sorted away.
4. **Uncertain stratigraphic order:** the U–Th central ages are ordered, but their 2σ distributions overlap substantially for several adjacent pairs. Under a diagnostic independent-Gaussian approximation (reported 2σ divided by 2), estimated adjacent inversion probabilities exceed 10% for two TON-1 pairs and three TON-2 pairs. The largest are TON-1 163–167.5 mm (about 41.8%), TON-2 112.3–114 mm (about 34.7%), TON-2 149.9–151.7 mm (about 48.8%) and TON-2 208.5–210.8 mm (about 31.5%). These are risk diagnostics, **not** posterior probabilities from an accepted age model.
5. The NOAA `Age_Model_Method` header field is blank. The source isotope age columns are published age-model values; they must not be mistaken for a full imported posterior or cross-depth covariance matrix.

## 2. Bayesian / Monte Carlo chronology

**Status: not scientifically closed.**

A full posterior ensemble has not been generated for TON-1 or TON-2 in this audit. The existing repository precedent `scripts/run_talisman_f11_copra2.py` is an exploratory COPRA2 reproduction for a different archive; it is not a TON chronology model and cannot simply be reused without adapting for the TON hiatus structure.

A valid TON implementation must:

- model TON-1 and TON-2 independently;
- use all verified active U–Th horizons and source-reported 2σ errors;
- represent each hiatus as a break in growth, with separate growth segments or a model that explicitly supports hiatuses;
- impose stratigraphic ordering in the posterior rather than independently perturbing dates and accepting inversions;
- retain common Monte Carlo realizations across depths so age covariance can be calculated;
- report the probability distribution, median and 95% interval for every dated and interpolated isotope sample;
- keep outside-range and hiatus-crossing samples unassigned rather than extrapolating or interpolating across a hiatus;
- run explicit sensitivity analyses for the TON-2 1.5 mm mismatch and for any uncertain/rejected U–Th date;
- compare the resulting ensemble against the published age column and exact U–Th horizon values.

**Method decision:** use StalAge or a Bayesian/COPRA-style age-depth model that retains posterior realizations and cross-depth covariance. A simple independent-normal Monte Carlo over dates followed by linear interpolation is only a diagnostic; it is not an acceptable final model because the horizon uncertainties overlap and the archive contains multiple hiatuses.

## 3. Chronology acceptance tests

| Test | Current evidence | Decision |
|---|---|---|
| U–Th central ages ordered by depth | No central-age inversions in either active-horizon list | Pass for central values only |
| Hiatus boundaries retained | 7 TON-1 and 9 TON-2 boundaries present | Pass for source inventory; model handling pending |
| Sample-to-horizon depth matching | 27/27 TON-1 and 46/46 TON-2 exact matches | Pass for depth identity |
| Age agreement at exact horizons | TON-1: all within source 2σ; TON-2: one out of 46 outside 2σ | **Fail / investigate TON-2 outlier** |
| Published linear age comparison | Most non-hiatus samples closely track adjacent-horizon interpolation; hiatus-crossing samples must be excluded | Partial; requires documented segment-level comparison |
| 95% interval coverage | No posterior ensemble exists yet | Not testable |
| Reproducibility / repeated run | No TON ensemble implementation or run artifact exists | Not testable |

The original NOAA age column and all U–Th dates must be preserved unchanged while this discrepancy is investigated.

## 4. Physical interpretation of δ18O, δ13C and trace elements

### Data already in the repository

- TON-1 and TON-2 δ18O and δ13C are retained as separate measured proxy series in the NOAA source files.
- Their age convention is cal yr BP with BP = 1950 CE; isotope values are ‰ VPDB.
- The existing `scripts/build_speleothem_proxy_evidence.py` preserves core identity and proxy meaning and deliberately does not convert isotope values directly into temperature or precipitation.

### Trace-element availability

The NOAA study metadata lists separate TON-1 and TON-2 trace-element datasets:

- TON-1: Sr/Ca and S/Ca, ITRAX energy-dispersive X-ray fluorescence, dimensionless ratios; NOAA coverage 133,832–8,104 cal yr BP.
- TON-2: Sr/Ca and S/Ca, ITRAX energy-dispersive X-ray fluorescence, dimensionless ratios; NOAA coverage 115,989–2,602 cal yr BP.

The metadata and source URLs are known, but the trace-element tables are not currently present in the repository's TON data files and are not included in the existing TON proxy-evidence product. They must be retrieved, checksum-recorded, parsed and depth/age-crosswalked before a joint δ18O–δ13C–Sr/Ca–S/Ca analysis can be claimed complete.

### Interpretation contract

- **δ18O:** interpret primarily as precipitation-water isotope composition, moisture source/trajectory and large-scale circulation, with seasonal weighting, local hydrology and cave fractionation caveats. It is not a direct local rain gauge or thermometer.
- **δ13C:** interpret as a local hydroecological / effective-infiltration signal influenced by soil and vegetation productivity, drip rate, CO2 degassing and prior calcite precipitation (PCP). It is not a direct temperature or rainfall measurement.
- **Sr/Ca and S/Ca:** use as additional cave-water / PCP / hydrological-process indicators only after checking the exact NOAA variables, depth registration, measurement quality and archive-specific interpretation. Do not assign a universal wet/dry sign without validation.

The published paper reports that TON-1/TON-2 replication and Hendy tests suggest limited kinetic disequilibrium influence in the tested intervals. This supports proxy use, but does not remove the need to test local cave processes or calibrate a quantitative climate transfer function.

## 5. CaveCalc / ISOLUTION input inventory

| Required input | Evidence found | Status |
|---|---|---|
| Cave air temperature | Published summary about 3.1 °C, described as nearly constant | Summary only; raw dated logger series not retrieved |
| Relative humidity | Published summary about 100%, described as nearly constant | Summary only; raw dated logger series not retrieved |
| Cave-air pCO2 | No machine-readable TON time series identified | Missing |
| Epikarst / soil pCO2 | No target-site series identified | Missing |
| Dripwater δ18O / δ2H | One August 2012 sampling campaign reports water isotopes | One-off context only; not a repeated monitoring series and not crosswalked to TON-1/TON-2 drip sites |
| Precipitation δ18O / δ2H | No repeated target-site series identified | Missing |
| Drip interval / drip rate | 2012 poster distinguishes slow, medium-fast and very-fast drips, but no repeated quantitative time series is available | Insufficient |
| Dripwater chemistry | 2012 campaign reports water samples and dissolved-element analyses | One-off context only; sample-to-stalagmite link unverified |
| Modern/farmed calcite δ18O / δ13C | No target-site modern carbonate time series identified | Missing |
| Soil / vegetation / soil CO2 context | No paired monitoring series identified | Missing |
| Cave mineralogy / calcite saturation / DIC / alkalinity | No complete TON parameter series identified in the inspected repository evidence | Missing or unverified |

CaveCalc and ISOLUTION are forward proxy-system / cave-geochemistry tools. They do not automatically invert δ18O into temperature and rainfall. Their use is blocked until the required cave, water and geochemical inputs are available and traceably linked to the relevant drip site and stalagmite.

## 6. Temperature and precipitation calibration

**Status: blocked for quantitative transfer calibration; qualitative proxy interpretation remains allowed.**

The inspected evidence does not provide:

- at least a decade of target-site precipitation amount and temperature observations paired with precipitation δ18O/δ2H;
- repeated dripwater δ18O/δ2H observations linked to TON-1 / TON-2 cave drip sites;
- modern/farmed calcite δ18O/δ13C observations paired with dripwater and cave conditions;
- sufficient cave temperature, RH, pCO2 and drip-rate time series;
- independent local validation data.

Consequently:

- no numerical TON-derived temperature in °C is accepted;
- no numerical local precipitation in mm is accepted;
- δ18O can be used for regional moisture-source / circulation interpretation;
- δ13C plus trace elements can be used for local effective-moisture / cave-hydrology interpretation, with proxy-specific caveats;
- quantitative temperature or precipitation estimates must remain unavailable until calibration and independent validation pass.

## 7. Scientific acceptance and closure decision

| Output | Acceptance |
|---|---|
| Published TON-1 / TON-2 isotope observations with provenance | **Accepted as proxy evidence** |
| Current source age columns | Retain as published values; not a posterior ensemble |
| New TON-1 / TON-2 age-depth posterior | **Not accepted / not yet generated** |
| Quantitative temperature reconstruction | **Blocked** |
| Quantitative precipitation reconstruction | **Blocked** |
| Qualitative regional δ18O interpretation | Allowed with chronology and seasonality caveats |
| Qualitative local δ13C / trace-element interpretation | Allowed only after trace-element source integration and cave-process caveats |

### Remaining work required to close the seven steps

1. Reconcile the 72-versus-73 active U–Th horizon count against the original paper and SISAL v2 chronology export.
2. Resolve the TON-2 1.5 mm / 259-year age mismatch against the original U–Th lab record, supplementary table and sample identity.
3. Build and validate a hiatus-aware StalAge or Bayesian/COPRA posterior for each stalagmite, retaining full realizations and cross-depth covariance.
4. Import NOAA TON-1 and TON-2 Sr/Ca and S/Ca files, verify checksums and variable metadata, and depth/age-align them with the isotope series without crossing hiatuses.
5. Request the original Tonnel'naya cave logger time series and monitoring metadata from the authors.
6. Obtain repeated precipitation and dripwater isotope measurements, drip-rate / cave pCO2 observations and modern/farmed calcite data with exact cave/drip/stalagmite crosswalks.
7. Run proxy-system forward tests, modern instrumental calibration, independent validation and final uncertainty / coverage tests. Only then change the status of quantitative temperature or precipitation outputs.

## Sources and provenance

- NOAA/WDS TON-1 isotope source: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/tonnelnaya2016ton1iso-noaa.txt
- NOAA/WDS TON-2 isotope source: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/tonnelnaya2016ton2iso-noaa.txt
- NOAA/WDS TON-1 trace-element source: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/tonnelnaya2016ton1elem-noaa.txt
- NOAA/WDS TON-2 trace-element source: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/tonnelnaya2016ton2elem-noaa.txt
- NOAA study metadata: https://www.ncei.noaa.gov/access/paleo-search/study/21350
- Dataset DOI: https://doi.org/10.25921/73x9-kn53
- Cheng et al. (2016), *Climate variations of Central Asia on orbital to millennial timescales*, DOI: https://doi.org/10.1038/srep36975
- Existing repository pipeline: `scripts/build_speleothem_proxy_evidence.py`
- Existing chronology classifier: `uzpac/science/chronology_evidence.py`
- Existing exploratory COPRA2 precedent (Talisman F11 only): `scripts/run_talisman_f11_copra2.py`

**Validation note:** this is a read-only source-data audit and independent parsing of the current NOAA files. No application code or data was modified, and no project test suite or Render deployment was run. The report is intentionally not marked as scientific closure.
