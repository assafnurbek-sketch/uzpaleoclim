from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.inventory_talisman_f11_observations import (
    EXPECTED_FILES,
    InventoryError,
    build_inventory,
)


def write_sources(directory: Path, ragged: bool = False) -> None:
    records = []
    for index, filename in enumerate(EXPECTED_FILES):
        rows = ["100 1.2", "101 1.3", "102 1.4"]
        if ragged and index == 1:
            rows[-1] = "102"
        content = (
            "# NOAA fixture\n"
            "# Dataset_DOI: 10.25921/wasd-k028\n"
            "## age [calendar year before present]\n"
            "## proxy value [native units]\n"
            + "\n".join(rows)
            + "\n"
        ).encode("utf-8")
        (directory / filename).write_bytes(content)
        records.append({
            "filename": filename,
            "source_url": f"https://example.invalid/{filename}",
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        })
    manifest = {
        "manifest_id": "UZPAC-TALISMAN-F11-NOAA-RAW-001",
        "dataset_doi": "10.25921/wasd-k028",
        "publication_doi": "10.1073/pnas.2321645121",
        "retrieved_at_utc": "2026-12-14T00:00:00+00:00",
        "files": records,
    }
    (directory / "manifest.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )


class F11ObservationInventoryTests(unittest.TestCase):
    def test_inventory_checks_all_three_files_without_interpreting_values(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_sources(directory)
            result = build_inventory(directory)
            self.assertEqual(len(result["files"]), 3)
            self.assertEqual(result["files"][0]["observation_row_count"], 3)
            self.assertEqual(result["files"][0]["fields_per_row"], 2)
            self.assertEqual(result["files"][0]["interpretation_status"], "NOT_INTERPRETED")
            self.assertEqual(
                result["files"][0]["chronology_status"],
                "NOT_ASSIGNED_TO_OBSERVATIONS",
            )

    def test_hash_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_sources(directory)
            with (directory / EXPECTED_FILES[0]).open("ab") as handle:
                handle.write(b"103 1.5\n")
            with self.assertRaises(InventoryError):
                build_inventory(directory)

    def test_ragged_observation_rows_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_sources(directory, ragged=True)
            with self.assertRaises(InventoryError):
                build_inventory(directory)

    def test_missing_source_file_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            write_sources(directory)
            (directory / EXPECTED_FILES[2]).unlink()
            with self.assertRaises(InventoryError):
                build_inventory(directory)


if __name__ == "__main__":
    unittest.main()
