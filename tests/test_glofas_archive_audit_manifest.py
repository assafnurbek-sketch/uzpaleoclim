import hashlib
import json
from datetime import date, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "data/external_sources/glofas_archive_audit_manifest.json"


def test_glofas_archive_manifest_matches_all_legacy_files():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    records = manifest["records"]

    assert len(records) == 16
    assert len({record["file_path"] for record in records}) == 16
    assert manifest["aggregate_validation"]["scientific_acceptance_status"].startswith(
        "NOT_ACCEPTED"
    )

    for record in records:
        path = ROOT / record["file_path"]
        raw = path.read_bytes()
        assert len(raw) == record["file_size_bytes"]
        assert hashlib.sha256(raw).hexdigest() == record["sha256"]

        payload = json.loads(raw)
        daily = payload["daily"]
        dates = [date.fromisoformat(value) for value in daily["time"]]
        values = daily["river_discharge"]

        assert len(dates) == 14976
        assert dates[0] == date(1984, 1, 1)
        assert dates[-1] == date(2024, 12, 31)
        assert len(set(dates)) == len(dates)
        assert all(
            current - previous == timedelta(days=1)
            for previous, current in zip(dates, dates[1:])
        )
        assert len(values) == len(dates)
        assert record["response_date_axis"]["continuous_daily"] is True
        assert record["returned_grid_cell"]["latitude"] == payload["latitude"]
        assert record["returned_grid_cell"]["longitude"] == payload["longitude"]
        assert record["daily_unit"] == payload["daily_units"]["river_discharge"]

        null_indexes = [index for index, value in enumerate(values) if value is None]
        non_null_indexes = [index for index, value in enumerate(values) if value is not None]
        assert len(null_indexes) == 4749
        assert len(non_null_indexes) == 10227
        assert null_indexes == list(range(4749))
        assert dates[null_indexes[0]] == date(1984, 1, 1)
        assert dates[null_indexes[-1]] == date(1996, 12, 31)
        assert dates[non_null_indexes[0]] == date(1997, 1, 1)
        assert record["value_quality"]["null_rows"] == len(null_indexes)
        assert record["value_quality"]["non_null_rows"] == len(non_null_indexes)
        assert record["modelled_data"] is True
        assert record["river_identity_status"] == "NOT_VALIDATED_TO_NAMED_CHANNEL_OR_BASIN"


def test_hydrology_registry_points_to_unaccepted_audit_manifest():
    registry = json.loads((ROOT / "data/dataset_registry.json").read_text(encoding="utf-8"))
    dataset = next(row for row in registry["datasets"] if row["dataset_id"] == "UZPAC-HYDROLOGY")
    assert dataset["audit_manifest_path"] == str(MANIFEST_PATH.relative_to(ROOT))
    assert dataset["provenance_audit_status"] == "PARTIALLY_AUDITED_NOT_ACCEPTED"
