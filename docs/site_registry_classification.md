# Archaeological site registry and classification

`data/uzb_archaeological_sites.json` is the canonical site identity registry. Its
immutable `site_id` values (`uzpac_site_NNN`) are the IDs used by the web UI,
map, API, and site comparison. `data/master_220_sites.json` remains a legacy
source/ML registry with its existing integer IDs and fields unchanged.
`data/site_registry_crosswalk.json` defines the stable crosswalk: the numeric
serial in the canonical ID maps to the same integer legacy ID. The
`uzpac.site_registry` contract verifies the crosswalk against coordinates; it
never relies on row order or site names, which are not unique.

Geographic membership and coordinate screening are separate. A confirmed
`region_id` requires an explicitly verified citation; the coarse rectangles in
`data/archaeological_regions.json` can only produce `candidate_region_ids`.
Candidate records expose the catalog's `level` (for example oasis, valley, or
historical region), remain marked candidate-only, and are not promoted based on
a place name. An empty candidate list is represented as unassigned. Legacy
claims without a verifiable citation stay under review. Existing site names,
coordinates, raw source labels, and both ID schemes are preserved.

The normalized registry exposes `geography.status`,
`geography.confirmed_region_ids`, `geography.candidate_regions`, citation
status, and the original source reference. The current registry has no
verified, fully cited geographic classifications. Previously marked
`verified` records with generic or incomplete references were downgraded to
review; their former region is retained only as a candidate.

Occupation chronology is separate from the climate reconstruction's CE
`start`/`end` parameters. Each site exposes an `occupation_chronology` object
with a status and a `phases` array. A documented phase carries a date interval,
date convention (`BCE`, `CE`, or `cal_yr_BP`), optional non-negative endpoint
uncertainties in years, and a verified source citation. A `cal_yr_BP` phase
stores its `bp_reference_year`; the UI's default filter explicitly uses 1950.
The registry currently
has no documented occupation phases; missing chronology is exposed as
`status: "unresolved"` with an empty phase array, not inferred from climate
periods or site names.

Date comparisons use an astronomical-year axis internally, where 1 BCE maps
to year 0 and 1 CE maps to year 1. User-facing BCE/CE values have no year zero.
`cal_yr_BP` uses 1950 as its reference epoch. Inclusive interval overlap
includes the stated endpoint uncertainty. Unsupported conventions, invalid
bounds, and unresolved phases do not match an occupation-period filter; API
requests that cannot be evaluated fail visibly rather than falling back to the
climate CE range.

The map and comparison UI use `/api/site_registry`, the same normalized
canonical IDs and classification data as the comparison backend. The legacy
`/data/master_220_sites.json` route remains available without mutating its
source records. These contracts ensure data handling and provenance visibility;
they do not constitute independent archaeological or scientific validation.
