# Stage III — site/station geography, historical landscape and release gate (48–98)
Research-only extension of PR #145. No change to canonical coordinates, production climate algorithms, station assignment, main, or Render. Task names in the ledger are operationalized from the 4–7 block scope; they are not a claim that the original checklist text has been independently retrieved.

## Actual data
Copernicus GLO-30 and GLO-90 are digital surface models (DSM), not bare-earth site surveys. 68 one-degree tiles at each resolution were acquired and validated; URLs, ETags, bytes and SHA-256 are in source_tiles.csv. Each canonical site and NOAA station has a centered azimuthal equidistant grid in metres, bilinearly resampled; 500 m, 1, 5, 10, 25 km disk statistics use finite pixel centres. Missing windows never become zero, nor does either resolution silently replace the other. The 27 km acquisition halo is not blanket coverage of Central Asia. The 1 km height range is a location sensitivity indicator, not a measured coordinate uncertainty.

NOAA inputs are from PR #142 run 50004952441 artifact 17093415919; inputs and prior manifest retained, archive SHA recorded. 93 distinct ID records, 660 element/site recommendations, 1,980 ranked links. Scores are height-penalized prior scores at 250, 500, and 1000 m scales, not probabilities or replacement rankings. No score for 47 coordinate-review sites. Station elevation differences use the same DSM datum for both sites and stations; NOAA official elevations may have a different vertical datum. 90 m transects sample approximately every kilometre along linear geographic interpolation, with maximum height above endpoint chord; missing coverage leaves barrier values blank. No wind/precipitation prediction.

HydroBASINS Asia v1c level 6 and HydroRIVERS v1.0 Asia are modern mapped hydrology from HydroSHEDS. Point association and mapped reach distance <=50 km are derived, not river-channel verification. See https://www.hydrosheds.org/products/hydrobasins and https://www.hydrosheds.org/products/hydrorivers for terms and citations (Lehner & Grill 2013). HydroRIVERS omits small or unmapped channels; modern layers do not establish historic river or irrigation geometry. Local D8, HAND/TWI and other measures depend on a 3 km half-width window and boundary inflow; not basin-scale discharge. Horizon/solar outputs are purely geometric extraterrestrial direct-energy estimates, with representative solstice/equinox declinations, not surface radiation or wind observations.

Historical evidence uses published Aral levels (Krivonogov et al. 2010), Samarkand canal chronology (Malatesta et al. 2012), Khorezm context and an Aral drainage review. Period bounds encode reported century ranges, not exact dated events; BP is not CE, and sediment height is not necessarily lake surface height. Historical GeoJSON has null geometries on purpose. No interpolation from the present DEM to ancient shorelines.

Independent elevation accuracy (SRTM, AW3D30, FABDEM), ERA5 native grid orography, calibrated climate lapse rates, independent site survey, and dated vectors remain open. No climatic outputs are produced. The 30/90 comparison is not independent validation. No map/API deployment performed.

## Reproduce (open-source GDAL, SciPy, NumPy; repository root)
Use `/usr/bin/python3` on Ubuntu after installing python3-gdal python3-scipy python3-numpy. Set `D=data/dem_integration` and use a separate output directory. First run:
```sh
for RES in 90 30; do
  /usr/bin/python3 scripts/dem_site_acquire.py --sites data/uzb_archaeological_sites.json --stations "$D/noaa_station_input.csv" --cache /tmp/uzpac-dem-cache --out /tmp/uzpac-dem-run --res "$RES" --budget 1800
done
/usr/bin/python3 scripts/dem_site_analysis.py --sites data/uzb_archaeological_sites.json --passports data/archaeological_passports/passports.csv --stations "$D/noaa_station_input.csv" --recommendations "$D/noaa_recommendations_input.csv" --candidates "$D/noaa_candidates_input.csv" --cache /tmp/uzpac-dem-cache --run /tmp/uzpac-dem-run --out /tmp/uzpac-dem-output
```
Download the exact HydroBASINS and HydroRIVERS URLs in their source manifests and check SHA-256 before rerunning. Extract the river archive; keep it outside Git.
```sh
/usr/bin/python3 scripts/dem_spatial_links.py --out /tmp/uzpac-dem-output --run /tmp/uzpac-dem-run --cache /tmp/uzpac-dem-cache --basins /tmp/hybas_as.zip
/usr/bin/python3 scripts/dem_river_distance.py --out /tmp/uzpac-dem-output --archive /tmp/hyriv_as.zip --shapefile /tmp/river/HydroRIVERS_v10_as_shp/HydroRIVERS_v10_as.shp
/usr/bin/python3 scripts/dem_historical_catalog.py /tmp/uzpac-dem-output
python3 scripts/dem_research_access.py uzpac_site_001
```
The last command reads the committed, checksummed snapshot, not an unfinalized rerun. To finalize a new run, copy the audited input files and task ledger, then run dem_finalize.py with all original artifact paths. If upstream rasters change, compare and explicitly review; do not overwrite approved snapshots. Raw archives are not in Git; source URLs and hash provenance retained.
