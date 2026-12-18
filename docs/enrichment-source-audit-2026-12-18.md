# Enrichment audit, 18 December 2026

Private Drive bundles 50189744054-1 and 50189096027-1, all 73 individual
listed file hashes independently rechecked. This is structural/provenance
QA, not validation of inference or live acquisition. Earlier staging manifest
lists 69 acquired raw records in ten groups. Do not copy raw files to GitHub.
Reproduction: python scripts/audit_enrichment_bundles.py SMALL.zip LARGE.zip.
Detailed private output: UzPaC/16_Enrichment/enrichment_audit_2026-12-18.json.

## Chronology
Existing bundle has three exploratory sensitivity runs (linear, PCHIP, penalized
nonnegative rates); original isotope file hashes match TON1, TON2, KS06a,
KS08-2. 27+46+7+7 dated anchors from that bundle; this count is not reconciled
to earlier 72 TON dates. KS08-2 depth origin remains unresolved. Published
uncertainty definitions and hiatus evidence must be verified before choosing
a scenario. Existing MC and COPRA2 tools remain untouched.
New exploratory module implements three comparable methods with a common set
of accepted draws, explicit 1/2 sigma, positive-rate regularization,
no extrapolation and no hiatus crossing. Tested on constructed monotonic and
inversion cases; both error scenarios also ran using the 4 staged anchor sets,
100 draws each. No site ages approved. No holdout-based winner selection;
prior and sensitivity tuning, actual sample-depth alignment, and independent
validation are outstanding. Reference StalAge:
https://www.sciencedirect.com/science/article/pii/S1871101411000094
Use the original StalAge implementation for an actual StalAge reproduction.

## Solar
429 Steinhilber 2012 observations of proxy-derived 22-year means matched
exactly by named source columns TSI & TSIErr and BP1950 age.
Source https://www.ncei.noaa.gov/access/paleo-search/study/12894
DOI 10.25921/ytyh-f437. Anomaly relative to the PMOD 1986 minimum,
not a temperature and not suitable for 2–3 or 4–7-year cycles.
SILSO and other solar raw files exist in staging; require separate calibration.
https://sidc.be/SILSO/datafiles ; https://www.ncei.noaa.gov/products/climate-data-records/total-solar-irradiance

## Volcanoes
Staged Smithsonian GVP snapshot: 1,209 Holocene and 1,457 Pleistocene
volcano records, 11,109 eruption records, 18 surrounding-bbox volcano
candidates (6 Holocene and 12 Pleistocene). No matches in the provider country
field for the five Central Asian republics. That is a catalog result, not a
claim that no geological volcanism exists. Epoch is not an active/extinct
classification; mud volcanoes and ancient geology need separate sources.
For climate use eVolv2k forcing (DOI 10.26050/WDCC/eVolv2k_v3) rather than
assuming local eruption dates equal aerosol forcing.
https://volcano.si.edu/volcanolist_regions.cfm?RegionGroup=Arabia-Central+Asia+Volcanic+Regions

## Soil and fertilizer
MELDATA Uzbekistan farm measurements https://hdl.handle.net/20.500.11766.1/FK2/T18H7O:
six wheat/cotton tables, 2,050 rows and 12,300 finite nonnegative salinity
entries in dS/m. Measurement methods are not automatically ECe.
Two actual SoilGrids responses (site 001/002) contain clay, sand and SOC;
no EC. No extrapolation to all 220. Pair depth/date/method-compatible fields,
audit soil-temperature anomalies, validate by held-out farms and report
uncertainty before attempting salinity inference.
https://maps.isric.org/soilgrids.html
https://www.fao.org/global-soil-partnership/soil-data/global-map-of-salt-affected-soils-gsasmap/en

Staged OWID nitrogen fertilizer application per cropland area: 12,775 global
records, 33 country-years each 1992–2024 for UZB/KAZ/KGZ/TJK/TKM.
Country aggregates only; not archaeological site-specific fertilizer dosage.
Original FAOSTAT direct download returned 403; historical HaNi 1860–2019
file is metadata, not gridded observations. The 1938 cotton historical PDF
is present, but not a geocoded quantitative fertilizer time series.
Sources: https://ourworldindata.org/grapher/nitrogen-fertilizer-application-per-hectare-of-cropland
https://doi.org/10.1594/PANGAEA.942069
https://doi.org/10.1594/PANGAEA.863323
https://data.fao.org/catalog/dataset/4e50bf79-ddf5-41b1-8608-468eca2697e2
Do not use a fixed fertilizer correction for historical salinity, or assume zero
before 1992. Include irrigation, drainage, groundwater, ET and independent EC.

All results remain research-only. No synthetic data or production endpoints
modified. New SciPy algorithms require the existing ML environment.
