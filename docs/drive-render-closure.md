# Drive → Render closure checklist (PR #153)

Existing uploads remain immutable and all Git data remain available while this
verification runs. A passing GitHub readback is not a passing Render readback.

## Real data gate
The branch workflow uses the existing GitHub-only archive credential for GET/copy
downloads; it never sends that credential to Render. It checks every one of the
24 pinned DEM files against the original size/SHA-256 (also checks the current
Git counterpart) and compares the existing DEM research profile calculation
for all 220 sites. It then reads the immutable #149 repository archive and runs
the existing safe restore check against the current checkout. The profile outputs
are exploratory and do not establish climate-model validation.

## Dedicated Google Drive reader (account owner action)
1. In a Google Cloud project, enable the Google Drive API and create a dedicated
   service account with no project-level IAM roles and a JSON key. Keep it
   private. Share only the two folders below with its email as **Viewer**:
   - `UzPaC/12_Research/2026-12-17/files`
   - `UzPaC/14_Repository_Data`
   No public link sharing, no write access, no domain-wide delegation, no copying
   GitHub's `UZPAC_RCLONE_CONFIG` writer token. If organization policy prevents
   key creation or folder sharing, stop and use an approved alternative.
2. In Render's UzPaC Environment, add a secret file named
   `uzpac-drive-reader.json` containing the dedicated service account JSON.
   Do not send the key in chat/email, include it in Git, or paste it into logs.
3. Set these environment variables (folder IDs are the ID portions of their
   Google Drive folder URLs, not URLs or shared-link access tokens):

   | Key | Value |
   | --- | --- |
   | UZPAC_DRIVE_READ_CONFIG | /etc/secrets/uzpac-drive-reader.json |
   | UZPAC_DRIVE_FOLDER_ID | ID of the first shared folder |
   | UZPAC_REPOSITORY_DRIVE_FOLDER_ID | ID of the second shared folder |
   | UZPAC_DATA_COMMIT | 416d79059b89cb34c880f71f1bd2094e16d77be9 |
   | UZPAC_DATA_MANIFEST_SHA256 | d8e44b01321113bda7cf013964a78f544325335d4987fce4a7d3d7e345079662 |

   The commit and manifest pin come from the successful #149 archive job
   154634899424. The reader requests only the Drive read-only OAuth scope and
   accepts only unique files in the exact folder path. It verifies checksums
   before making data available. The existing rclone path remains usable in CI.
4. After the PR passes and is merged, rebuild and deploy (or use an existing
   staging instance). For one-time Render audit use start command
   `python3 -m scripts.render_drive_start`. It serves the unchanged application
   and runs background verification once per process; no data is replaced by it.
   In logs require both `UZPAC_DRIVE_REPOSITORY_VERIFIED` and
   `UZPAC_RENDER_DRIVE_AUDIT` with status VERIFIED, 24 files and 220 profiles.
   A FAILED log, sign-in failure, missing result, or timeout does not pass.
   Monitor service memory, disk, boot and response latency.
5. The three existing GET endpoints /api/drive-tables/terrain,
/api/drive-tables/stations and /api/drive-tables/basins must return 200,
   exact body length and SHA-256 matching the original manifest. A 404/503
   is a failure, not a local fallback. They intentionally expose only these
   already public tables; the private archive is never sent through HTTP.
   Restore the ordinary start command after the audit to avoid redundant work.

## Code-only release
Once the live audit is verified, use `python3 -m scripts.start_with_drive_data
--restore-only` on a disposable code-only checkout before launching the app.
The wrapper can instead start the app after verification. It pins the manifest,
checks every ZIP member, rejects an existing differing file, and never starts
on invalid data. In staging compare actual permitted analysis outputs against
the same Git-backed requests; blocked/not-validated functions must stay blocked.
Review the inventory for source licences and paths that are safe to remove; only
then submit a separate source removal PR. Do not remove Git history or metadata.
The full private research archive, scheduled acquisition, and post-merge
readback have their existing archive workflows; future data require explicit
versioned manifest approval before they can influence scientific calculations.

This PR does not grant account access, change production settings, claim
scientific validation, or delete Git data. The live check requires the account
owner's dedicated Viewer credential and folder IDs.
