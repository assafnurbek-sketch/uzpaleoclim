# Experimental station ensemble

Run python -m scripts.station_ensemble after python -m scripts.station_selection in a clean checkout. Inputs must pass the complete 660-row audit and match raw station hashes. Nothing here updates daily.csv, ERA5, station assignments or production.

Each site has a gzip CSV with one row per nominal date. TMAX and TMIN use °C, PRCP uses mm. Each variable has three separate columns:

* observed: unchanged QC-accepted observation at proposed primary station.
* blend3: spatial estimate only with three valid sources. Distance to the registry site sets inverse-square weights with a 1 km floor.
* gap2: exploratory estimate only when the primary is absent, both reserves are present and the block passes. No inferred value becomes a donor. For rain both donors must agree on wet vs dry. Blank means unavailable. Conflicting temperature estimates are suppressed, original observations retained.

validation.json gives station IDs in primary and then nearest-reserve order, distances, normalized weights, counts, conflicts, input/output SHA-256 and metrics by decade (last block 2020–25). The primary is withheld from the two-donor calculation. On identical eligible dates compare against the nearer reserve using bias (estimate minus observed), MAE, RMSE and r. Require 365 eligible dates, 30 positive target days for rain, lower RMSE and no higher MAE. These provisional rules screen each block using its observed days. They are retrospective, not independent future validation. Missing-day patterns may differ. No evaluation of the three-way estimate against its own contributors. Nominal dates, lack of DEM, uncertain site locations and distance from primary limit interpretation. These are not measurements at the archaeological sites or verified microclimate reconstructions.
