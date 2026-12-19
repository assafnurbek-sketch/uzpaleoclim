# ERA5 next 50: three-day recovery pilot (research only)

The earlier run 50013521313 exited before acquisition while waiting for the
provider cooldown; its green status and 223-byte artifact are not evidence of
coverage. Keep the 50 audited IDs 031–040 and 066–105, 1950–2025, the explicit
ERA5 endpoint, 12 original fields and inherited nominal-date GHCN-Daily QC.
Do not rerun the 150-site workflow concurrently, invent missing values, merge,
change production, or launch other provider jobs.

## Schedule and limits

The same-repository PR workflow accepts provider requests only 04:00–08:00
Europe/Rome, 19–21 December 2026. A separate scheduled launcher reruns the
existing branch job once per day; a default-branch GitHub cron is deliberately
not introduced. The first out-of-window run is a test/preflight, intentionally
INCOMPLETE, not an acquisition. Acquisition reserves the final 30 minutes for
archive/readback; a late launch may be rejected.

Serial requests, 120s DNS/TCP/TLS deadline, 100s response socket timeout,
45s minimum request-start spacing, up to three additional transient retries.
HTTP 429 checkpoints immediately and honors Retry-After (at least ten minutes;
24h if missing/invalid). The next scheduled window must honor persisted
cooldown; no IP switching or bypass.

Open-Meteo's [pricing and call definition](https://open-meteo.com/en/pricing)
counts long periods and more than ten variables as multiple calls. We estimate
ceil(days / 14 * variables / 10) for each ERA5 attempt, conservatively cap
3,000 estimated units per rolling hour and 6,000 per rolling 24h, and preserve
the request ledger across restarts. These are local safety caps, not provider
guarantees. 50 sites x 76 years x 12 fields is roughly 119,000 weighted calls
before retries and cached data; three days is only a pilot, not a completion
promise. An authorized bulk ERA5 source is a later separately validated option.

## Recovery and evidence

Before acquisition, restore the latest immutable verified ZIP for this run from
`UzPac:UzPaC/13_Automatic/era5-next50-resume-v1/<run>/<attempt>/`, check bytes
and SHA-256, then seed only missing PR141 raw candidates. The original pilot
validates each cached ERA5 block against the URL, SHA-256, dates, schema and
physical checks. NOAA station cache uses SHA-256 and source URL; existing QC
and nominal-date pairing preserved. Raw data and cooldown ledger are preserved
in the checkpoint; no source deletion. An attempt directory without a valid
receipt blocks future acquisition until recovered/reviewed. If interrupted
before archive, recover the matching temporary GitHub artifact, not stale data.
The same-repo branch job uses the existing rclone secret only in restore/save
steps; actual availability has to be proved by the real job. No credentials in
artifacts. After upload, read back full ZIP and publish immutable VERIFIED.json.

Final CI gate requires ten exact groups and all 50 sites, all 12 ERA5 fields,
NOAA pairing, no deferred blocks, successful acquisition and verified archive.
Missing values remain missing. Pairing is not scientific accuracy certification
and does not validate ET0. A completed partial checkpoint is still INCOMPLETE.
The existing main archiver is not changed; this pilot uses its own dedicated
Drive destination. After the three-day pilot, review remaining coverage and
decide whether to continue before extending to 220 sites.
