# National oasis geography and paleoclimate background model

## Purpose
Case 3 establishes a national, extensible geography layer for Uzbekistan's valleys, oasis systems, deltas, irrigation landscapes and micro-oases. The registry is an inventory of research units, not a finished historical atlas. It distinguishes an oasis from a valley, a modern irrigation landscape, a historical region and a micro-oasis.

## GIS boundary evidence
A boundary record must be tied to a defined historical period and a source map or archaeological/historical publication. The accepted GIS record must retain the original source scan or stable reference, page/map number, map scale, coordinate reference system, georeferencing control points and residual error, digitisation method, reviewer, positional uncertainty, validity interval, geometry checksum and licence. Geometry remains null until that evidence is reviewed. DEM-derived watersheds and modern hydrography are useful physical landscape layers, but are not historical oasis borders.

## National coverage policy
The current registry includes candidate research units for Fergana, Chach–Ilak, Ustrushana, middle and lower Zarafshan, Bukhara, Kashkadarya, Surkhandarya, Khorezm, the Uzbek sector of the Amu Darya delta, Mirzachul/Jizzakh and Sherabad. This list is deliberately open-ended. A new named oasis or valley can be proposed by a source, but it enters the registry only after a stable identifier, geographic rationale, period scope and source record are reviewed. Overlapping units are allowed; no parent-child relation is inferred without evidence.

## Geographic parameters
For each region, the database is designed to hold elevation distribution, relief, slope and aspect from a cited DEM; basin and sub-basin identifiers, rivers, palaeochannels and irrigation networks; observed-station and reanalysis climate baselines, seasonality, aridity and potential evapotranspiration; soil organic carbon, pH, texture and bulk density; modern land cover separately from pollen, phytoliths, charcoal and plant macroremains; and period-specific settlement, land-use and water-management evidence.

Unknown values remain unknown; they are never filled with zero or regional averages merely to make a complete feature vector.

## Background model contract
Regional information enters reconstruction workflows as contextual covariates, spatial stratification or metadata for interpreting proxy representativeness. It does not automatically modify a proxy value, create a temperature/precipitation correction or become a regional calibration coefficient. Direct correction requires a documented mechanism, training domain, independent validation and uncertainty propagation.

A site can receive confirmed regional context only when its region membership has a citable source and the evidence is chronologically compatible. A coordinate-in-bounding-box match returns a candidate only and cannot be passed to a scientific reconstruction as confirmed background context.

## Source radar
The weekly source radar searches Crossref and OpenAlex for publications and DataCite for research-data records using national and region-specific topics. It deduplicates DOI/work records and uploads a review queue. DOI-less records fall back to stable URLs rather than a shared empty DOI key. Metadata hits do not prove a historical boundary, site attribution or dataset suitability. Human review must record full-text/map inspection, chronology, geographic relevance, access/licence, evidence class and acceptance/rejection rationale.

A separate curated lead register, `data/oasis_historical_map_catalog.json`, records known catalogue leads for historical maps, topographic series, national atlases and archaeological landscape databases. These are discovery leads only: the original sheet/plate, scan, scale, legend, date, projection, spatial extent and licence must be inspected before georeferencing. The review protocol and current lead list are documented in `docs/oasis_historical_maps_and_metrics.md`.

## Regional evidence register
The file `data/oasis_regional_evidence_register.json` links candidate landscape units to region-specific research leads, including the Khorezm NDVI boundary study (1998/2010/2014), Samarkand canal geoarchaeology and radiocarbon study, Bukhara–Qaraqöl palaeochannel/OSL work, Sherabad landscape survey, Sokh Basin archaeology, Central Fergana irrigation archives, Kashkadarya irrigation technology and historical Zarafshan cartography. These records distinguish abstract/bibliographic review from full-text, map, raster or vector-data acquisition. A citation can support a particular method, chronology or local feature without proving a complete oasis boundary. Each record states allowed use and limitations; the validator checks that region-level source IDs resolve to this register.

## Initial candidate data sources
- ERA5-Land: modern gridded land reanalysis, not historical observation; cite the CDS catalogue and Copernicus attribution: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land and https://confluence.ecmwf.int/pages/viewpage.action?pageId=462906181.
- HydroBASINS/HydroRIVERS: modern basin and river-network layers, useful for physical hydrology but not historical channels or oasis borders: https://www.hydrosheds.org/products/hydrobasins and https://www.hydrosheds.org/products/hydrorivers.
- SoilGrids: modelled soil-property predictions with spatial uncertainty; field and palaeosol evidence remain separate: https://isric.org/explore/soilgrids.
- Historical maps, archaeological survey maps, excavation gazetteers and palaeochannel studies must be evaluated individually before georeferencing.

## Current limitations
No authoritative historical oasis polygons are supplied by this change. No site membership is promoted. Geographic parameter values are explicitly marked as awaiting measurement or source review. No oasis ranking, climate superiority statement or regional correction coefficient is allowed.
