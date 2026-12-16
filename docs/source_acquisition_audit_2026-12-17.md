# UzPaC scientific raw-source acquisition — 2026-12-17

**Status: raw-source staging, not integration, calibrated reconstruction, or production readiness.** The source manifest lists exact download URLs, original file names, byte sizes, locally calculated SHA-256 fingerprints, available license/citation metadata, table structures and missing fields, and numeric age/depth diagnostic ranges. Files are grouped into ten ZIP archives to avoid overwriting existing project data; each ZIP member was independently checked against the source bytes. NOAA archive citations and PANGAEA embedded source citations remain intact. Do not combine source files as independent geographical records without deduplication.

## Acquisition and checks

69 sources downloaded in this package, 68 archived; one Son Kol file held back from repository staging because its CC BY-NC-SA 4.0 conditions require review of intended use. The separate TON audit on `plan/tonnelnaya-trace-elements-integration-2026-12-16` accounts for 4 more source files (2 acquired trace files + 2 verified existing isotope copies). Across both staged audits, 73 files were fetched; this is a file count, not the count of distinct paleoclimate sites.

| Family | Downloaded | In staged archives | Main finding / task |
|---|---:|---:|---|
| Kesang | 10 | 10 | KS08-2 elemental table has 10,611 rows, depth and Sr/Mg/Ba/U in ppm but no published ages in table; depth-age crosswalk with correct core only. |
| Talisman | 4 | 4 | F2 1,001 rows, both oxygen and carbon isotopes (211–4,943 cal yr BP); F11 isotope 2,001, trace 1,984, drought 1,762 rows. No independent between-core geographic replication assumption. |
| Uluu-Too | 2 | 2 | 1,807 isotope rows and 1,756 S/Ca rows; the S1000/Ca column is mmol/mol, not TON raw ITRAX ratio. Retain units. |
| Fazilman | 6 | 6 | 52 pollen/NPP, 53 published pollen reconstruction, 60 brGDGT, 58 isoGDGT, 451 XRF, 445 inorganic-geochemistry rows. The brGDGT table already includes 60 author-reconstructed MAAT, MAF, aridity and coldest-quarter precipitation values. Preserve as published model output; independent spatial validation still needed. |
| TUSDB | 10 | 10 | 95 unique Event IDs in each of geographic/ecology (981858), climate (981859), pollen (981860) and biomization (981864) tables; exact same ID sets. Join by Event, not by row order; modern calibration training data, not past climate observations. |
| Son Kol | 5 | 4 | 99, 310, 39, and 29 rows in primary tabular components; radiocarbon table includes corrected and calibrated ranges, repeated sample depths and some missing depth fields; do not model before chronology review. 908451 (50 rows) held back for NC-SA use review. |
| Guliya | 9 | 9 | Two legacy files plus seven 2022 files (raw depth-domain and distinct 100-year averages). No local Uzbekistan climate conversion; preserve versions and core IDs. |
| Tree rings | 17 | 17 | Four NOAA ITRDB raw matrix files plus 13 PAGES2k KYRG chronologies; the four sites are represented in both collections, not independent samples. |
| Solar | 3 | 3 | Steinhilber 429 rows; two older solar isotope/reconstruction files in legacy format await source-specific parsing. |
| Volcanic/aerosol | 3 | 3 | GISS 1,953 ASCII monthly AOD values; two NetCDF files read successfully (Sato-Lacis 2,076 months; GloSSAC 564 months). They describe forcing context, not local temperature. |

63 tabular sources parsed structurally, 2 NetCDF structures checked, 4 legacy text files preserved but not row-parsed. Structural checks are not age-model validation, geographic weighting or physical transfer-function validation. Some axis columns contain age uncertainties (e.g. radiocarbon standard deviation); the numeric diagnostics report source order only and are not an inversion test for the scientific age model. No data are yet connected to production or used to produce local °C/mm estimates.

## Remaining sources

- eVolv2k v3 / EVA: WDCC official dataset page explicitly requires login for download; source DOI 10.26050/WDCC/eVolv2k_v3. Acquisition remains pending.
- Central Asia loess (10.12262/lsdc.17050.2452): catalogue reached; complete source ZIP not obtained.
- Western Arid Central Asia 112-archive synthesis (10.1016/j.earscirev.2026.105754): bibliography and primary files not extracted; the count 112 is not a ready data package.
- Son Kol PANGAEA 908451: byte acquisition and structural checks complete, but NC-SA license requires review for production use or redistribution; deliberately excluded from ZIPs. Its fingerprint and source URL remain in manifest.

Run `python scripts/verify_acquired_sources.py data/external_sources/staging_2026-12-17` from repository root to verify archives and exact core TUSDB joins. This verification passed locally. No changes were made to production algorithms, original repository data, main branch or Render.
