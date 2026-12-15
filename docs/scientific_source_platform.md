# UzPaC scientific source platform

## Registry and coordinates

`data/scientific_source_points.json` contains exactly 12 source-system records
requested by the UzPaC scientific specification. Two site coordinates are
verified from source data already in the repository:

- Tonnel'naya Cave: 38.4 N, 67.23 E
- Lake Fazilman: 40.550406 N, 66.589361 E

All other coordinates remain `null` until an exact published sample/core/site
coordinate is verified. The map shows only verified point coordinates and marks
unverified source groups separately. This prevents a regional estimate from
being presented as the exact location of a section or core.

## Downloaded source data

- NOAA study JSON `noaa-cave-21350.json` and the existing TON1/TON2 text files
  preserve the Tonnel'naya archive provenance.
- PANGAEA bundle `PANGAEA.987394.zip` is stored with a license and contains six
  Lake Fazilman tabular datasets plus a summary.

These imports are source archives. They do not establish transfer-function
calibration or a scientifically validated reconstruction.

## Exports

The API exposes:

- `/api/scientific_sources.csv`
- `/api/scientific_sources.geojson`
- `/api/scientific_sources.lipd.json`
- `/api/scientific_sources.netcdf`

LiPD export is an interoperability envelope for source metadata and must not
be interpreted as a calibrated LiPD reconstruction record.

## PANGAEA period calculation

`/api/scientific_calculation/fazilman` accepts `start_cal_yr_bp` and
`end_cal_yr_bp` and reports source-table means for that interval. It does not
invent ΔT or precipitation values and does not apply GDGT or pollen transfer
functions that have not passed independent validation.

## Backup

For a local backup, run:

```bash
python3 scripts/scientific_registry_backup.py /absolute/persistent/backup/path
```

The script copies source registry and downloaded archive files and writes
SHA-256 hashes. Render Cron Jobs cannot access persistent disks, so the
Blueprint uploads a timestamped ZIP and its manifest to an S3-compatible bucket.
Configure `UZPAC_BACKUP_S3_BUCKET`, `AWS_ACCESS_KEY_ID`,
`AWS_SECRET_ACCESS_KEY`, and `AWS_DEFAULT_REGION` in the Render dashboard.
Set `AWS_ENDPOINT_URL_S3` when using a non-AWS S3-compatible provider.
The scheduled job fails explicitly if the bucket is missing; credentials,
bucket provisioning, and deployment remain dashboard tasks.
