# Repository data migration: safe preparation
The versioned Drive archive is at `UzPac:UzPaC/14_Repository_Data/<source commit>/`.
The manifest inventories every tracked file, including Git object ID, size, mode,
SHA-256 and classification. Research categories are archived losslessly. Names
suggesting metadata, provenance or registries are retained in Git; other ambiguous
paths require review. Tests/code/docs remain in Git. Classification is a proposal,
not an authorization to delete. Existing backup folders and scheduled archive
jobs are unchanged. Git history and expired Actions artifacts are not migrated by
this workflow.

The archive workflow copies without deleting, downloads a fresh copy, compares the
manifest, verifies every archive member, restores a disposable checkout, verifies
every tracked byte and runs its regression tests. No production service is changed.
A failed transfer, checksum or test blocks externalization. The workflow retains
the verified manifest as an artifact; pin its SHA-256 and commit for consumption.

## Render preparation (not enabled)
Provision rclone on the target runtime, supply a dedicated read-only rclone
credential securely via RCLONE_CONFIG (remote named UzPac), and set
UZPAC_DATA_COMMIT and UZPAC_DATA_MANIFEST_SHA256 to the approved values. Change
the build command in a staging deployment to install dependencies and run
`python scripts/start_with_drive_data.py --restore-only` before testing; alternatively
the start wrapper hydrates then launches app_web.py. Verify available disk space,
boot latency, token refresh, health endpoints, and actual application outputs.
Keep the existing start/build commands until these tests pass. No secrets in
Git, build output or logs. If a folder-limited OAuth credential cannot see the
archive, do not broaden access silently. Testing-mode OAuth refresh tokens may
expire. Use a sustainable approved read-only access arrangement.

## Before removing tracked payloads
Review the manifest including ambiguous files, verify artifact backups and source
licences, record the pinned version, test actual Render staging and all CI
consumers with hydrated data, compare baseline and restored scientific outputs,
then open a separate deletion PR. Retain the source commit for rollback and do
not rewrite history. GitHub historical storage does not shrink merely by deleting
files from the new branch. No synthetic data or fallback is introduced.
