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
status, and the original source reference. The current registry has twelve cited
geographic classifications: Axsikent (`uzpac_site_001`) is associated with the
Fergana Valley based on the Meros.uz heritage entry; Afrosiab
(`uzpac_site_004`) is associated with the Samarkand–Zerafshan oasis described
by UNESCO; Paykend/Poykent (`uzpac_site_005`) is placed in the Bukhara Oasis by
a 2021 open-access article; and Guldursun (`uzpac_site_052`) and Toprak Qala
(`uzpac_site_182`) are described as Khorezm monuments in the same UNESCO State
Party submission. Varakhsha (`uzpac_site_190`) is placed in the Bukhara Oasis
by the Archnet abstract of V.A. Shishkin's archaeological monograph. Qanqa
(`uzpac_site_002`) is placed in the Tashkent Oasis; Fayoztepa
(`uzpac_site_049`), Kampirtepa (`uzpac_site_078`), and Old Termez
(`uzpac_site_124`) are associated with Northern Bactria; and Shahrukhiya
(`uzpac_site_147`) is placed in the Tashkent Oasis. These are source-backed
classifications, not independent scientific validations. Source-table
coordinate inconsistencies are explicitly documented for Qanqa, Old Termez,
and Shahrukhiya; the regional claims follow the site-specific textual evidence,
not the coarse screening bounds. Other site-region claims remain candidates or
unassigned until a site-specific source and identity match are recorded.
Mizdaxkon (`uzpac_site_008`) is associated with Khorezm using a Karakalpakstan
regional tourism authority page that identifies the Mizdakhkan complex near
Khodjeyli and describes the city as part of Khorezm; this is a source-checked
location, not scholarly validation.

Occupation chronology is separate from the climate reconstruction's CE
`start`/`end` parameters. Each site exposes an `occupation_chronology` object
with a status and a `phases` array. A documented phase carries a date interval,
date convention (`BCE`, `CE`, or `cal_yr_BP`), optional non-negative endpoint
uncertainties in years, and a verified source citation. A `cal_yr_BP` phase
stores its `bp_reference_year`; the UI's default filter explicitly uses 1950.
Most records still have `status: "unresolved"` with an empty phase array.
Axsikent has separately sourced foundation and 9th–10th-century capital phases;
Afrosiab has a documented 7th-century BCE foundation claim; Qanqa has a
State-Party-reported 4th-century BCE foundation claim and documented 6th–7th and
11th–12th-century structures; Paykend has a documented 4th-century BCE
village-foundation claim and a 999–1211 CE Qarakhanid urban phase; Varakhsha
has a documented 4th–3rd-century BCE village-foundation claim; Old Termez has a
documented 4th–3rd-century BCE settlement claim; Shahrukhiya has a documented
9th–10th-century date for the lowest floor in one excavation; Toprak Qala has
a 1st–4th-century CE claim; and Guldursun's medieval fortress is dated to the
12th–13th centuries CE. Mizdaxkon's record preserves a tourism-source
4th-century BCE foundation claim, a 4th–3rd-century BCE Gyaur-kala component
phase, and an unresolved 2nd-century BCE cemetery claim; the broader chronology
remains `needs_review` pending archaeological corroboration. Paykend's overall chronology remains `needs_review`:
its 2021 article reports Qarakhanid occupation through 1211, while the State
Party's UNESCO Tentative List Ref. 5500 says the city ceased in the mid-9th
century. Shahrukhiya's site-wide 3rd–4th-century CE foundation claim in the
State Party submission conflicts with the later excavation article's lowest
floor date; the record preserves both without treating one trench as the
undisputed site-wide start. Broader destruction or overall-lifespan claims
remain `needs_review` where source wording dates an event, conflicts, or spans
BCE and CE without safe numeric bounds. These examples show how source wording
and limitations are retained instead of manufacturing precision.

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

## Editing records

The web interface is available at `/site-registry-editor`. It edits only the
canonical site registry's region assignments, candidate regions, chronology
phases, and source citations. Site IDs and legacy IDs are immutable. Each save
requires an edit reason, uses an ETag revision precondition to reject stale
copies, and writes the previous site record to a timestamped JSON file in a
`<registry filename>.revisions` directory beside the registry.

To enable edits, configure both environment variables on the server:

* `UZPAC_REGISTRY_ADMIN_TOKEN`: a private secret of at least 32 characters.
  The editor sends it as a bearer token; do not put it in source control or a
  URL. Serve the editor and API over HTTPS.
* `UZPAC_SITE_REGISTRY_FILE`: an absolute path on persistent storage. If the
  file does not exist, the application seeds it once from
  `data/uzb_archaeological_sites.json`. Public registry reads and edits then
  use this same configured copy. Without this setting or the admin token,
  writes are disabled.

Only mark a classification `verified` or a chronology phase `documented` when
the source URL and site identity have been checked. `citation_status:
"verified"` means the citation was opened and matched to the recorded claim;
it does not certify the source's archaeological interpretation. Keep
conflicting, indirect, or incompletely bounded claims in `needs_review`, and
leave unsupported sites unresolved. Current records cite [Meros.uz on Axsikent](https://meros.uz/object/axsikent-yodgorligi),
[Ahsiket, UNESCO Tentative List Ref. 5293](https://whc.unesco.org/en/tentativelists/5293/),
[Samarkand – Crossroad of Cultures, UNESCO property 603](https://whc.unesco.org/en/list/603/),
and the open-access Paykend article [“Qarakhanids on the Edge of the Bukhara Oasis”](https://link.springer.com/article/10.1007/s12231-021-09531-6).
Varakhsha cites the [Archnet abstract of Shishkin's archaeological monograph](https://www.archnet.org/publications/12682).
The Poykent and Varakhsha foundation claims cite the State Party's
[“Silk Roads Sites in Uzbekistan,” UNESCO Tentative List Ref. 5500](https://whc.unesco.org/en/tentativelists/5500/).
Qanqa's site-specific identification cites a [2024 archaeology article](https://tsj.enu.kz/index.php/new/article/view/527)
and the same Tentative List. Fayoztepa cites a [2026 Russian Archaeology article](https://www.ra.iaran.ru/?page_id=2588&lang=en);
Kampirtepa and Old Termez cite the Ancient Termiz entry in Ref. 5500.
Shahrukhiya cites [UNESCO Tentative List Ref. 5287](https://whc.unesco.org/en/tentativelists/5287/)
and a [2026 excavation article](https://bulletin.iicas.int/journal/article/view/71).
Mizdaxkon cites [Karakalpakstan Travel's site-specific complex description](https://karakalpakstan.travel/media-and-resources/media-and-resources-32/);
its tourism-page chronology is explicitly provisional pending scholarly corroboration.
The Khorezm monuments cite [“Desert Castles of Ancient Khorezm,” UNESCO Tentative List Ref. 5311](https://whc.unesco.org/en/tentativelists/5311/).
UNESCO Tentative List content is the submitting State Party's responsibility,
not an independent UNESCO endorsement; citations do not constitute scientific
validation.
