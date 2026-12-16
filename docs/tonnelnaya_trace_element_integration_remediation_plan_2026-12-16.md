# Tonnel'naya TON-1 / TON-2 trace-element integration remediation plan

Date: 2026-12-16

**Correction (2026-12-17):** see [the verified raw-file audit](tonnelnaya_trace_audit_2026-12-17.md). TON-1's 1.5 mm age matches the U–Th date (8171 BP); the earlier 202-year discrepancy was a misread of the 0 mm row. Raw elements have been acquired and audited; this older preparation plan is historical, not the current source QA status.
Status: preparation only; no source observations copied, no proxy product rebuilt, no application code changed.

## Objective
Prepare the existing four TON-1/TON-2 interpretation directions to use NOAA Sr/Ca and S/Ca records without altering published values, hiding chronology conflicts, interpolating across hiatuses, or creating climate-variable conversions.

The four directions already exist in the API and bilingual UI:
1. Moisture source and atmospheric circulation (calcite delta18O).
2. Effective moisture conditions (calcite delta13C).
3. Hydrological variability (delta13C + Sr/Ca + S/Ca).
4. Climate events and chronology (proxy excursions with age uncertainty and hiatus constraints).

The outstanding work is to ingest and validate the trace-element records, then activate direction 3 and enrich direction 4 with trace-element chronology QA. Do not duplicate the four cards/functions.

## Primary sources
NOAA/WDS study 21350, dataset DOI 10.25921/73x9-kn53; Cheng et al. (2016), DOI 10.1038/srep36975.
- TON-1 trace elements: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/tonnelnaya2016ton1elem-noaa.txt
- TON-2 trace elements: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/tonnelnaya2016ton2elem-noaa.txt
- TON-1 isotopes: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/tonnelnaya2016ton1iso-noaa.txt
- TON-2 isotopes: https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/uzbekistan/tonnelnaya2016ton2iso-noaa.txt
- NOAA landing page: https://www.ncei.noaa.gov/access/paleo-search/study/21350

The element files declare four tab-separated columns: depth_mm, age_calBP, Sr/Ca, S/Ca. Both element variables are dimensionless raw ITRAX ratios. The current proxy parser recognizes SrCa but does not recognize S/Ca; this is a concrete implementation gap.

## Verified source-level coverage
- TON-1 element file metadata: 133,832 to 8,104 cal yr BP; core length 0.3812 m. The data are sampled at 0.2 mm increments in the visible series. Seven hiatus depths are listed: 49.45, 58.45, 80.15, 149.95, 169.05, 245.55, 302.45 mm.
- TON-2 element file metadata: 115,989 to 2,602 cal yr BP; core length 0.2504 m. Nine hiatus depths are listed: 46.35, 51.95, 68.35, 94.55, 111.95, 115.15, 124.45, 159.95, 176.25 mm.
- NOAA web text extraction for TON-2 currently returns the metadata/chronology block flattened into a short response rather than complete tabular data rows. Do not treat this extraction failure as evidence that the NOAA source dataset has only metadata. Obtain the raw file by a byte-preserving download or another NOAA-supported route before ingestion; record checksum and access date.

## Chronology discrepancies requiring explicit resolution
Never overwrite one published age with another. Keep the isotope-file age and the U-Th age as separate source observations, and attach a discrepancy record.

1. TON-1 at 1.5 mm: isotope series age is 7,969 cal yr BP; U-Th chronology table has sample TON-1-12 at 1.5 mm with corrected age 8,171 +/- 110 yr (2 sigma). Difference = 202 years, outside the reported 2 sigma range.
2. TON-2 at 1.5 mm: isotope series age is 950 cal yr BP; U-Th chronology table has sample TON 2 -1 at 1.5 mm with corrected age 691 +/- 92 yr (2 sigma). Difference = 259 years, outside the reported 2 sigma range.

These conflicts may reflect different age-model revisions, depth/sample conventions, or source-table issues; the available NOAA metadata does not adjudicate them. Preserve both values and flag exact-depth matches with a discrepancy status. Exclude these conflicting points from chronology-calibrated alignment or event-timing claims until the source authors/NOAA metadata clarify the issue. Do not correct either age by substituting the U-Th age or isotope age.

## Corrective implementation design
### A. Source acquisition and integrity
- Download the two original NOAA element text files without manual editing.
- Store them under data/ with original NOAA filenames.
- Record SHA-256, retrieval timestamp, source URL, dataset DOI, publication DOI, byte size and row count in a source manifest.
- Preserve original raw files unchanged. Any normalized data product is derived.

### B. Parser and data schema
- Extend parser aliases to include S/Ca as canonical SCa, alongside Sr/Ca as SrCa.
- Add proxy metadata: SPELEOTHEM_SR_CA (dimensionless Sr/Ca ratio, raw ITRAX) and SPELEOTHEM_S_CA (dimensionless S/Ca ratio, raw ITRAX).
- Retain depth_mm, NOAA age_calBP, original variable name, raw measurement, core ID, source file, DOI, checksum and source row number.
- Treat blank/NA/non-finite values as missing, not zero.
- Do not convert ratios to concentrations or climate units.
- Do not standardize across cores. If within-core z-scores are retained for visualization, keep raw values alongside them and label standardized series clearly.

### C. Depth crosswalk
- Match trace-element and isotope observations by exact depth first.
- For non-exact depths, use a nearest-depth diagnostic only; do not silently interpolate. Record depth difference and a justified tolerance.
- Keep each core and proxy as an independent series.
- Compare both NOAA age columns at matched depths; flag differences separately from depth-match status.
- Never align by row number or array index.

### D. Chronology and hiatus handling
- Parse the NOAA U-Th chronology table independently for each core.
- Classify each observation as direct dated horizon, bracketed within one growth segment, hiatus boundary/crosses hiatus, outside dated-horizon coverage, or chronology conflict.
- Do not interpolate across hiatuses or extrapolate beyond dated horizons.
- Retain source-reported U-Th 2 sigma only at exact dated horizons. For bracketed points, do not invent marginal uncertainty.
- Existing age-depth ensemble may be used only with assumptions stated; it is not a full covariance-aware posterior. Conflicting 1.5 mm observations must be explicitly excluded/flagged, not silently assimilated.

### E. Activate the four directions
1. Delta18O circulation/moisture-source direction: retain current interpretation; show source coverage and chronology flags, no direct local rainfall or air-temperature conversion.
2. Delta13C effective-moisture direction: retain current interpretation; no universal wet/dry sign and no mm conversion.
3. Hydrological variability: activate only where delta13C, Sr/Ca and S/Ca are present for the same core and overlapping depth/growth interval. Show each proxy sample count, coverage, missingness and alignment quality. If only some proxies exist, status remains PARTIAL.
4. Climate events and chronology: candidate excursions are generated separately per proxy/core; event timing/duration is withheld where chronology conflicts, hiatuses or inadequate age uncertainty prevent robust dating. Do not automatically name a proxy excursion as a regional climate event.

## Required tests before integration is accepted
- Parser tests for Sr/Ca and S/Ca, units, missing values, invalid numeric values and exact column mapping.
- Raw-file checksum/manifest tests and source row-count checks.
- No row-index alignment; exact-depth crosswalk tests.
- TON-1 and TON-2 1.5 mm discrepancy regression tests (202 yr and 259 yr) assert conflict flags and preserve both source ages.
- Every listed hiatus boundary and samples crossing hiatuses are classified; no interpolation crosses a hiatus.
- No extrapolation beyond dated-horizon coverage.
- API tests verify all four directions remain present; direction 3 transitions from missing to available/partial only based on real ingested rows.
- UI tests verify counts, missing proxies, chronology conflicts and source citations are displayed in Uzbek and English.
- Existing quantitative temperature and precipitation locks remain unchanged.
- Full relevant test suite passes before PR; no deployment until review/approval.

## Acceptance criteria
Integration is ready only when both raw NOAA element files are locally available and checksummed; all four columns parse; row/depth/age QA is reproducible; both 1.5 mm chronology conflicts are surfaced; hiatus-aware alignment passes tests; and the four API/UI directions report actual source coverage without fabricated values.

## Current decision
Preparation branch only. TON-1 and TON-2 Sr/Ca/S/Ca integration is not yet scientifically accepted. TON-1 has a directly inspectable NOAA element table; TON-2 requires reliable raw-file retrieval. Both cores have a 1.5 mm isotope-vs-U-Th age discrepancy that must remain visible pending adjudication. No T/P transfer function is enabled by this work.