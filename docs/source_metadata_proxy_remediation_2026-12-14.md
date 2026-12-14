# UzPaC source metadata and proxy chronology remediation — 2026-12-14

## Scope and policy

This remediation addresses the source-status defects surfaced in the scientific formula dashboard. It preserves source files and legacy cache files; unverified inputs are rejected or blocked rather than deleted or silently replaced. A passing software test does not constitute palaeoclimate validation.

## UZPAC-SOIL

- SoilGrids v2.0 values are classified as MODELLED modern-soil spatial predictions.
- The accepted SoilGrids API/cache profile must retain coordinates, 0–30 cm depth, mean statistic, property values, retrieval timestamp and source identity.
- Existing `AutoFallback_GeoModel` cache entries and regional serozem-standard JSON files are not treated as SoilGrids observations.
- The legacy 0–100 bonitet calculation is retained only as historical code context; runtime score output is disabled pending local measured-profile calibration and spatially independent validation.
- SoilGrids, IDW interpolation and elevation heuristics are separate methods. No one method may silently fill another method's missing values.
- Modern SoilGrids predictions are not ancient-soil observations. No palaeosol inference is made from these values.

## UZPAC-SOLAR-TSI

- NOAA file: `data/external_sources/solar_tsi_steinhilber2012-noaa.txt`.
- Parser reads `age_calBP`, the named sixth column `TSI`, and the named seventh column `TSIErr`. It explicitly rejects a header where the sixth column is not `TSI`; the first principal component `1.PC` is not a TSI substitute.
- The TSI field is a difference relative to the PMOD 1986 solar minimum (1365.57 W/m²), not an absolute irradiance value.
- Each source row remains a 22-year mean. No annual resampling, annual averaging, interpolation or local temperature conversion is performed.
- `cal yr BP` and the BP reference epoch 1950 are retained. The converted CE coordinate is fractional (`1950 - age_calBP`) and is not rounded to annual observations.
- Provenance: NOAA study 12894, dataset DOI 10.25921/ytyh-f437; Steinhilber et al. (2012), DOI 10.1073/pnas.1118965109.

## UZPAC-TON1 / TON2 δ13C and δ18O

The four Ton isotope series remain distinct by core and isotope:

- TON1 δ13C: 3791/3791 cleaned isotope values match NOAA. Four exact age/value matches remain ambiguous and cannot be assigned a unique source row/depth; 29 NOAA rows lack finite age or isotope value; 22 cleaned ages repeat; 26/3791 observations have a unique exact-depth chronology-uncertainty link.
- TON2 δ13C: 2467/2467 cleaned isotope values match NOAA; 22 NOAA rows lack finite age or isotope value; 9 cleaned ages repeat; 46/2467 observations have a unique exact-depth chronology-uncertainty link.
- TON1 and TON2 δ18O remain separately registered, each with its own source sample and coverage.

All Ton ages remain `cal yr BP` with BP reference year 1950; isotope values remain ‰ VPDB. The cleaned TON1 series spans 7,969–134,059 cal yr BP (no Common Era overlap); TON2 spans −58–114,822 cal yr BP (through 2008 CE). Period mismatch is therefore an expected coverage result for TON1 when a Common Era interval is selected, not a missing or corrupted dataset. Exact source-value matches establish data identity only. The minority of unique depth/uncertainty links does not provide complete age-depth uncertainty propagation. δ13C requires site-specific proxy-system calibration and cannot be treated as direct temperature or precipitation. Cheng et al. (2016) describe different dominant precipitation seasons at Ton (winter) and Kesang (summer), so local hydroclimatic behavior must not be collapsed into a supra-regional δ18O signal.

## UZPAC-TREE-RING-KYRG

- Preserve all 14 NOAA raw RWL files.
- The current 1313-row master composite spans 694–2006 CE, but it uses full-record Z-scores and simple annual means. It is not a standard validated chronology or climate reconstruction.
- The 14 raw NOAA headers now register site name, species, species code, investigator, publication DOI, coordinates and reported elevation per file. KYRG008–011 have no elevation; KYRG001–005 and KYRG007 share identical supplied coordinates and need reconciliation.
- Per-site crossdating/measurement QC, chronology statistics, detrending/standardization, EPS/Rbar and replication depth remain unverified. The paper's method description does not validate the separate UzPaC master composite.
- No temperature or precipitation transfer is enabled. Raw chronology diagnostics may be inspected; scientific climate reconstruction remains blocked pending site/species/season-specific calibration and independent validation.

## UZPAC-VOLCANIC-FORCING

- The legacy `NATURAL_FORCING` table has 21 points but no verified mapping to primary source rows, variable identity, units, sign convention, chronology or uncertainty.
- The table remains in the repository for audit/history. Runtime interpolation, extrapolation and forcing-to-local-temperature conversion are blocked.
- A future volcanic dataset must include a versioned primary source, named aerosol/forcing variable, units, age convention, uncertainty and documented interpolation/resampling rules before activation.

## Verification coverage added

- NOAA TSI parser tests verify the named sixth/seventh columns, PMOD reference, 1950 BP epoch and preservation of 22-year source rows.
- Soil tests verify MODELLED provenance, rejection of legacy fallback caches, raw-property retention and disabled bonitet scalar output.
- Case 12–13 audit tests include TON1/TON2 δ13C as partially source-verified but chronology/calibration-incomplete.
- Formula policy tests verify soil, tree-ring climate transfer and volcanic forcing remain blocked.

## Remaining scientific work

This PR does not invent missing metadata or complete calibration. Remaining work includes per-file tree-ring metadata and chronology review, age-depth posterior propagation for Ton, local soil-profile validation, and source-level volcanic aerosol ingestion. These items remain explicitly pending.
