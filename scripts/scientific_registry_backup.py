import hashlib
import json
import os
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "backups"
SOURCES = [
    ROOT / "data" / "scientific_source_points.json",
    ROOT / "data" / "external_sources" / "noaa-cave-21350.json",
    ROOT / "data" / "external_sources" / "PANGAEA.987394.zip",
]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(output, stamp=None):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    stamp = stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = output / stamp
    run_dir.mkdir(parents=False)
    manifest = {"created_at": stamp, "files": []}
    for source in SOURCES:
        if not source.is_file():
            manifest["files"].append({"path": str(source.relative_to(ROOT)), "status": "missing"})
            continue
        target = run_dir / source.name
        shutil.copy2(source, target)
        manifest["files"].append(
            {
                "path": str(source.relative_to(ROOT)),
                "sha256": sha256(target),
                "status": "backed_up",
            }
        )
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return run_dir


def upload_backup_to_s3(run_dir, stamp):
    bucket = os.environ["UZPAC_BACKUP_S3_BUCKET"].strip()
    if not bucket:
        raise RuntimeError("UZPAC_BACKUP_S3_BUCKET must name a durable backup bucket.")
    try:
        import boto3
    except ImportError as exc:
        raise RuntimeError("S3 backup support requires boto3.") from exc

    region = os.environ.get("AWS_DEFAULT_REGION") or None
    endpoint = os.environ.get("AWS_ENDPOINT_URL_S3") or None
    client = boto3.client("s3", region_name=region, endpoint_url=endpoint)
    prefix = os.environ.get("UZPAC_BACKUP_S3_PREFIX", "").strip("/")
    filename = f"uzpac-scientific-backup-{stamp}.zip"
    key = "/".join(part for part in (prefix, filename) if part)
    with tempfile.TemporaryDirectory() as temporary_directory:
        archive = Path(temporary_directory) / filename
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(run_dir.iterdir()):
                bundle.write(path, arcname=path.name)
        client.upload_file(str(archive), bucket, key)
    return f"s3://{bucket}/{key}"


def main():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bucket = os.environ.get("UZPAC_BACKUP_S3_BUCKET", "").strip()
    if bucket:
        with tempfile.TemporaryDirectory() as temporary_directory:
            run_dir = create_backup(temporary_directory, stamp)
            print(upload_backup_to_s3(run_dir, stamp))
        return
    if os.environ.get("UZPAC_BACKUP_REQUIRE_REMOTE", "").casefold() in {"1", "true", "yes"}:
        raise RuntimeError(
            "Remote backup is required, but UZPAC_BACKUP_S3_BUCKET is not configured."
        )
    print(create_backup(OUTPUT, stamp))


if __name__ == "__main__":
    main()
