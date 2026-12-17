# UzPaC archive and low-memory exports

The migration targets UzPac:UzPaC/12_Research/2026-12-17/files. The first run uses original SHA-256 and length for 338 sources (3,383,144,240 bytes), including 140 public Copernicus tiles, their original metadata, NOAA, HydroSHEDS and tracked tables. It reuses the already archived station ZIP. A differing or unavailable source is recorded and fails the run after other verified copies have been checked. The public index excludes 25 local-only files (3,534,329 bytes) delivered as a separate private ZIP. The station ZIP also exists in the initial archive. This is not a measurement of Render disk usage. Copies are never synchronized with deletion.

After merge, the daily workflow runs at 02:23 UTC or by dispatch on main. It saves changed Git data trees plus unexpired same-repository main Actions ZIPs matching ALLOWED in scripts/drive_daily.py under 13_Automatic. Only a readback-checked copy gets a VERIFIED marker. Git data archives cover tracked files and not Git history or runtime state. No arbitrary private server files are collected. Review Actions failures and update UZPAC_RCLONE_CONFIG securely if the OAuth grant expires. A one-off successful grant does not establish indefinite access.

Optional reader: provision rclone on the host and set UZPAC_DRIVE_READ_CONFIG to a protected file path with a dedicated UzPac remote that can access the archived tables. Keep credentials outside the repository. Verify that the reader can see the same files before enabling. The only approved GET keys under /api/drive-tables/ are terrain, stations and basins. These are already public Git data. Requests are serialized and SHA-256 checked. Missing configuration returns 404, and unavailable or changed inputs return 503. Remove the setting to disable. No production setting or existing scientific input is replaced automatically.

CSV exports use temporary disk space proportional to output size to preserve valid UTF-8 output and avoid partial malformed downloads. HTML and PDF downloads stream in 64 KiB blocks. Test representative requests and measure process RSS on staging before production. A partial archive, a provenance entry or a successful byte check does not certify scientific quality or authorize deletion.

## Future research and recovery outputs (#152)

Independent Drive readback (run 50126072846) verified all 363 local inventory
files against the original SHA-256 manifest; the earlier 336-file partial run
is retained for audit. The #149 tracked-repository archive separately verified
354 research files and restored all 1,522 tracked files. These sets overlap and
must not be added as unique files. Neither validation authorizes source deletion.

The daily archive retains prior main rules, includes five previously omitted
main scientific artifact names, and snapshots research classified by the
#149 inventory outside `data/` (results, reports and other classified payloads).
The separate research ZIP is keyed by path, Git blob ID and mode, so code-only
commits do not repeat it. No arbitrary runtime or local private files are read.

The known ERA5 recovery runs 50000894980 and 50013521313 may finish on the
original same-repository PR branches, not main. The allowlist binds each
original run ID, head repository, head branch, head SHA and exact artifact
name pattern. A workflow_run completion on main invokes a targeted archive of
the approved run; the daily job also discovers eligible artifacts as fallback.
No acquisition is launched or retried by this workflow. The 18 December
scheduled retry is unchanged. Future non-main acquisition runs need their
own explicit reviewed registration; no blanket PR/fork access. Partial
acquisition outputs may be archived for recovery, not declared complete.
Each eligible artifact requires original ZIP SHA-256/size verification,
immutable copy, full Drive readback, and only then a VERIFIED marker.
Previously verified IDs are skipped. The archive job reports eligible/saved/
already verified/errors. This is byte integrity, not scientific validation.
No production service changes or Git data deletion.
