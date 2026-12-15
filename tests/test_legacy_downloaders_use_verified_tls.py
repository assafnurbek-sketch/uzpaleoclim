from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LEGACY_DOWNLOADERS = (
    "fetch_ca_treerings.py",
    "download_kyrg_taj_rwl.py",
    "fetch_uzb_archaeology.py",
    "calibrate_uzb_meteo.py",
    "paleo_query.py",
)


def test_legacy_downloaders_use_real_urllib_and_no_synthetic_offline_helper():
    for relative_path in LEGACY_DOWNLOADERS:
        source = (ROOT / relative_path).read_text(encoding="utf-8")
        assert "urllib.request.urlopen" in source, relative_path
        assert "_uzpaleo_offline_urlopen" not in source, relative_path
        assert "_create_unverified_context" not in source, relative_path
        assert "import ssl" not in source, relative_path
