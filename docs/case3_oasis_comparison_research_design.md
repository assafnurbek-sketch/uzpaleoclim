# Case 3 — Fergana Valley and Tashkent Oasis scientific comparison

**Status:** evidence inventory and research design in progress  
**Decision:** no oasis ranking, climate-superiority claim, or authoritative historical boundary is permitted at this stage.

## Objective

Build a reproducible, source-backed comparison of the Fergana Valley and the Tashkent (Chach–Ilak) oasis. A coordinate or mean-temperature comparison is insufficient. The comparison must preserve historical period, hydrological setting, archaeological evidence, archive-specific proxy behaviour, and uncertainty.

The machine-readable control register is `data/oasis_comparison_registry.json`.

## Current repository audit

- `data/archaeological_regions.json` explicitly marks both Fergana Valley and Tashkent Oasis geometries as `coarse_candidate_screening_only`. Their rectangles may generate candidate IDs only; they are not historical boundaries.
- The canonical site registry has 220 stable `site_id` records. The two illustrative core records Axsikent and Qanqa currently have `region_id: null`, `classification_status: needs_review`, and unverified generic references. Their labels in legacy names do not constitute a cited assignment.
- `docs/site_registry_classification.md` states that the current registry has no verified, fully cited geographic classifications and no documented occupation phases.
- Existing climate/proxy infrastructure is not yet a substitute for regional coverage: ERA5-Land is a reanalysis, SoilGrids are model predictions, and the repository's Kesang/Ton cave series are geographically distant from both target oasis systems. Their use as local oasis proxy records is not justified.

## Required evidence groups

| Group | Required evidence | Current status | Release rule |
|---|---|---|---|
| Historical geography | Period-specific descriptions, maps, boundary interpretation and citations | Textual source leads only | No modern administrative outline or bounding box as historical border |
| GIS geometry | Source map, polygon, CRS, scale, digitisation method, positional uncertainty, validity period and checksum | No authoritative polygons | Polygon must be traceable to reviewed source map |
| Site membership | Immutable site ID, cited regional attribution, period compatibility and review | Unresolved | Coordinate screening is candidate-only |
| Climate, hydrology and soil | Temperature, precipitation, seasonality, river networks/basins, soil type, SOC, pH, texture; versions, units, resolutions and quality flags | Candidate data products identified; regional extraction/audit pending | Compare equivalent spatial support and common time interval; distinguish observations from modelled products |
| Proxy and chronology | Archive-specific proxy, source, units, chronology, age uncertainty, temporal resolution and representativeness | No regionally validated common proxy set established | No proxy transfer from distant archives without evidence |
| Common time window | Intersect verified archaeological phases and usable environmental/proxy coverage | Not established | Calculate explicitly; do not inherit default model dates |

## Source leads identified

1. **Tashkent / Chach–Ilak:** Kamoliddin's *Genesis and Stages in Development of the City Culture of Tashkent Oasis* describes archaeological micro-areas including Chirchiq–Keles, the interfluve, Ohangaron basin and the right bank of the Syr Darya. This is a source lead; maps and full text need review before digitisation. [Archnet record](https://www.archnet.org/publications/12527).
2. **Choch rural settlements, IX–XII c.:** Mamatov analyses settlement names, natural geography and historical sources in the Chirchiq and Ohangaron basins. [DOI](https://doi.org/10.69617/nuuz.v1i1.4.1.8828).
3. **Early Medieval Fergana, V–VIII c.:** Matboboev reports a water-source → micro-oasis/oasis → irrigation-area classification and a mapped inventory of sites. The underlying full text, site list and GIS outputs must be obtained and checked before any boundary is adopted. [Article record](https://ilmiz.uz/maqola/106616-oasis-based-distribution-of-archaeological-sites-along-the-water-sources-and).
4. **Chach historical geography:** the chapter *Merchants and Nomads* describes Chach in relation to the Chirchiq and Ohangaron tributaries of the middle Syr Darya. [DOI](https://doi.org/10.1515/9783110607628-005).

## Candidate environmental datasets — with evidence class

- **ERA5-Land:** hourly gridded reanalysis from 1950 onward; native resolution about 9 km (distributed regular grid 0.1°). It is a model/reanalysis product, not a station observation at every site. DOI: 10.24381/cds.e2161bac. [Copernicus dataset](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land).
- **SoilGrids:** 250 m modelled soil-property predictions, including SOC, pH, sand, silt and clay, across standard depth intervals, with pixel-level uncertainty. It is not a field soil survey and does not directly reconstruct ancient soil conditions. [ISRIC SoilGrids](https://isric.org/explore/soilgrids).
- **HydroRIVERS / HydroSHEDS:** derived modern river-network geometry and reach attributes. It can support modern hydrographic context but does not by itself establish ancient channels or irrigation systems. [HydroRIVERS](https://www.hydrosheds.org/products/hydrorivers).

## Required next implementation sequence

1. Obtain and inspect the full historical/archaeological publications and maps for both regions; extract dated boundary statements and map references.
2. Georeference source maps, digitise separate period-specific polygons, record CRS/scale/control points/positional uncertainty, and retain source scans.
3. Reconcile archaeological sites against those polygons using cited site-level evidence and occupation chronology; leave unresolved records unassigned.
4. Extract ERA5-Land by polygon and matched sub-regions; compare with NOAA/GHCN station observations, reporting bias and coverage. Extract river network/basin descriptors and SoilGrids depth-specific properties with uncertainty.
5. Inventory regional proxy archives, validate source/chronology/age uncertainty and spatial representativeness, then calculate common intervals separately by research question.
6. Only after all gates pass, run descriptive and inferential comparisons with uncertainty. No single composite score should conceal missing data or incompatible evidence.

## Reproducibility and guardrails

- Preserve original site IDs, names, source data and legacy records.
- Never set `region_id` from coordinate rectangles, modern province boundaries, or name strings alone.
- Keep observed station data, proxy observations, reanalysis, gridded soil predictions and derived GIS layers as separate evidence classes.
- Every derived polygon and time series must retain source URL/DOI, version, retrieval date, license, units, CRS, resolution, quality flags and SHA-256.
- Missing evidence remains missing; no synthetic values, invented common interval, or unverified attribution.
- Ranking and claims of climatic superiority remain blocked until all release conditions in the registry are satisfied.
