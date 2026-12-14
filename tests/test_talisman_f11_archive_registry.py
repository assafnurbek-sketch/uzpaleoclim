from __future__ import annotations

import json
import unittest
from pathlib import Path


class TalismanF11RegistryTests(unittest.TestCase):
    def test_archive_registry_keeps_regional_proxy_separate_from_archaeological_sites(self) -> None:
        path = Path("data/talisman_f11_archive_registry.json")
        registry = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(registry["archive"]["spatial_role"],
                         "REGIONAL_PROXY_ARCHIVE_NOT_ARCHAEOLOGICAL_SITE")
        self.assertEqual(registry["archive"]["archaeological_association"]["linked_site_ids"], [])
        self.assertEqual(len(registry["series"]), 3)

    def test_series_coverage_and_provenance_are_separate(self) -> None:
        path = Path("data/talisman_f11_archive_registry.json")
        registry = json.loads(path.read_text(encoding="utf-8"))
        series = {item["series_id"]: item for item in registry["series"]}
        self.assertEqual(
            (series["F11_iso"]["first_year_bp"], series["F11_iso"]["last_year_bp"]),
            (7774, 656),
        )
        self.assertEqual(
            (series["F11_trace"]["first_year_bp"], series["F11_trace"]["last_year_bp"]),
            (7763, 717),
        )
        self.assertEqual(
            (series["F11_drought"]["first_year_bp"], series["F11_drought"]["last_year_bp"]),
            (7760, 716),
        )
        self.assertEqual(series["F11_drought"]["evidence_class"], "DERIVED")
        self.assertIn("per mil VPDB", series["F11_iso"]["native_units"])
        self.assertEqual(registry["source"]["retrieval_status"], "RAW_FILES_RETRIEVED_HASH_VERIFIED_AND_ARCHIVED")
        self.assertEqual(registry["source"]["source_manifest_path"], "data/external_sources/talisman2024/source_manifest.json")
        self.assertEqual(series["F11_iso"]["observation_count"], 2001)
        self.assertEqual(series["F11_trace"]["observation_count"], 1984)
        self.assertEqual(series["F11_drought"]["observation_count"], 1762)

    def test_dataset_registry_points_to_archive_registry(self) -> None:
        path = Path("data/dataset_registry.json")
        registry = json.loads(path.read_text(encoding="utf-8"))
        entry = next(item for item in registry["datasets"]
                     if item["dataset_id"] == "UZPAC-TALISMAN-F11-2024")
        self.assertEqual(entry["path"], "data/talisman_f11_archive_registry.json")
        self.assertTrue(any("no direct archaeological-site association is established" in issue for issue in entry["known_issues"]))


if __name__ == "__main__":
    unittest.main()
