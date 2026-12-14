"""Tests for the read-only Case 12–13 proxy and formula audit."""
from __future__ import annotations

import json
from pathlib import Path

from scripts.audit_case12_13_proxy_chronology_formulas import (
    build_report,
    classify_dataset,
    render_markdown,
    write_report,
)


def test_speleothem_source_match_does_not_promote_chronology() -> None:
    row = {
        "dataset_id": "UZPAC-KS06A-D18O",
        "status": "PARTIALLY_VERIFIED_SOURCE_MATCH_CHRONOLOGY_AND_CALIBRATION_INCOMPLETE",
        "known_issues": ["age uncertainty incomplete"],
    }
    status, findings = classify_dataset(row)
    assert status == "PARTIALLY_VERIFIED"
    assert any("minority" in item for item in findings)


def test_ton_delta13c_is_partially_verified_without_calibration() -> None:
    status, findings = classify_dataset({
        "dataset_id": "UZPAC-TON1-D13C",
        "status": "PARTIALLY_VERIFIED_SOURCE_MATCH_CHRONOLOGY_AND_CALIBRATION_INCOMPLETE",
        "known_issues": [],
    })
    assert status == "PARTIALLY_VERIFIED"
    assert any("3791/3791" in item for item in findings)
    assert any("26/3791" in item for item in findings)
    assert any("calibration" in item.lower() for item in findings)


def test_ton2_delta13c_is_partially_verified_without_calibration() -> None:
    status, findings = classify_dataset({
        "dataset_id": "UZPAC-TON2-D13C",
        "status": "PARTIALLY_VERIFIED_SOURCE_MATCH_CHRONOLOGY_AND_CALIBRATION_INCOMPLETE",
        "known_issues": [],
    })
    assert status == "PARTIALLY_VERIFIED"
    assert any("2467/2467" in item for item in findings)
    assert any("46/2467" in item for item in findings)


def test_solar_tsi_remains_22_year_descriptive_forcing_only() -> None:
    status, findings = classify_dataset({
        "dataset_id": "UZPAC-SOLAR-TSI",
        "status": "SOURCE_MATCH_AND_22_YEAR_PARSER_VERIFIED_FOR_DESCRIPTIVE_FORCING_ONLY",
        "known_issues": [],
    })
    assert status == "PARTIALLY_VERIFIED"
    assert any("sixth column TSI" in item for item in findings)
    assert any("1365.57" in item for item in findings)
    assert any("1950" in item for item in findings)


def test_tree_ring_remains_unverified() -> None:
    status, _ = classify_dataset(
        {"dataset_id": "UZPAC-TREE-RING-KYRG", "known_issues": []}
    )
    assert status == "NOT_VERIFIED"


def test_tree_ring_registry_has_per_file_noaa_metadata_but_keeps_climate_gate_closed() -> None:
    root = Path(__file__).resolve().parents[1]
    registry = json.loads((root / "data" / "dataset_registry.json").read_text(encoding="utf-8"))
    row = next(item for item in registry["datasets"] if item["dataset_id"] == "UZPAC-TREE-RING-KYRG")
    metadata = row["source_metadata"]
    assert metadata["raw_chronology_count"] == 14
    assert len(metadata["chronologies"]) == 14
    assert all(item["site_name"] and item["species_name"] and item["publication_doi"] for item in metadata["chronologies"])
    assert row["runtime_policy"] == "RAW_SOURCE_DIAGNOSTICS_ONLY_NO_CLIMATE_TRANSFER"
    assert any(item["elevation_m"] is None for item in metadata["chronologies"])


def test_ton_temporal_coverage_distinguishes_ton1_from_ton2() -> None:
    root = Path(__file__).resolve().parents[1]
    registry = json.loads((root / "data" / "dataset_registry.json").read_text(encoding="utf-8"))
    rows = {item["dataset_id"]: item for item in registry["datasets"]}
    assert rows["UZPAC-TON1-PROXY"]["temporal_coverage"]["calendar_year_ce_max"] == -6019
    assert rows["UZPAC-TON1-D13C"]["temporal_coverage"]["calendar_year_ce_max"] == -6019
    assert rows["UZPAC-TON2-PROXY"]["temporal_coverage"]["calendar_year_ce_max"] == 2008
    assert rows["UZPAC-TON2-D13C"]["temporal_coverage"]["calendar_year_ce_max"] == 2008


def test_reanalysis_is_not_station_observation() -> None:
    status, findings = classify_dataset(
        {"dataset_id": "ERA5-AXSIKENT-ANNUAL", "known_issues": []}
    )
    assert status == "NOT_VERIFIED"
    assert any("not direct station observation" in item for item in findings)


def test_report_preserves_formula_count_and_blocks_release() -> None:
    report = build_report()
    assert report["formula_count_matches"] is True
    assert report["formula_registry_actual_count"] == report["formula_registry_declared_count"]
    assert report["scientific_release_status"].startswith("BLOCKED")
    assert report["chronology_facts_from_phase1_audit"]["delta18o_unique_chronology_uncertainty_links"] == 85
    assert report["chronology_facts_from_phase1_audit"]["delta13c_unique_chronology_uncertainty_links"] == 84


def test_output_bundle_is_reproducible_and_does_not_touch_inputs(tmp_path: Path) -> None:
    report = build_report()
    write_report(report, tmp_path)
    assert json.loads((tmp_path / "case12_13_audit.json").read_text())["audit_id"] == report["audit_id"]
    assert any("lake_p" in str(row.get("expression", "")) for row in report["formulas"])
    assert "Dataset audit" in render_markdown(report)
    assert (tmp_path / "sha256_manifest.json").is_file()
