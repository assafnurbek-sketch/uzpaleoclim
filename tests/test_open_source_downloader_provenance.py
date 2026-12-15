import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_legacy_downloader_uses_real_https_with_default_tls_verification():
    source = (ROOT / "download_open_sources.py").read_text(encoding="utf-8")
    assert "urllib.request.urlopen(req, timeout=timeout)" in source
    assert "_create_unverified_context" not in source
    assert "_uzpaleo_offline_urlopen" not in source
    assert "temperature_2m_mean" not in source


def test_crop_reference_table_is_registered_as_unavailable_provenance():
    registry = json.loads((ROOT / "data/dataset_registry.json").read_text(encoding="utf-8"))
    dataset = next(
        row for row in registry["datasets"]
        if row["dataset_id"] == "UZPAC-CROP-REFERENCE-PARAMETERS"
    )
    assert dataset["provenance_class"] == "UNAVAILABLE"
    assert dataset["status"] == "PROVISIONAL_HAND_CURATED_NOT_OFFICIAL_FAO_ECOCROP_EXPORT"
    assert dataset["path"] == "data/external_sources/fao_ecocrop_central_asia.csv"
