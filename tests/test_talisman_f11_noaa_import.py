from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.ingest_talisman_f11_noaa import (
    SOURCES,
    SourceValidationError,
    ingest,
    inspect_noaa_text,
    validate_source,
)


def noaa_fixture(filename: str, chronology_rows: int = 33) -> bytes:
    source = SOURCES[filename]
    lines = [
        "# NOAA/WDS Paleoclimatology",
        "# Dataset_DOI: 10.25921/wasd-k028",
        f"# Collection_Name: {source['collection']}",
        f"# First_Year: {source['first_year']}",
        f"# Last_Year: {source['last_year']}",
        "# Time_Unit: calendar year before present",
    ]
    if source["requires_chronology_table"]:
        lines.append("# Chronology_Table:")
        lines.append("# samp_id depth_top_mm age_corr_BP1950 age_corr_2s_yr")
        for index in range(chronology_rows):
            lines.append(f"# F11-{index + 1} {index + 1}.0 {755 + index} 9")
    lines.extend(["## age", "## proxy value"])
    return ("\n".join(lines) + "\n").encode("utf-8")


class TalismanF11ImportTests(unittest.TestCase):
    def test_registered_source_metadata_and_chronology_count(self) -> None:
        for filename in SOURCES:
            with self.subTest(filename=filename):
                metadata = validate_source(
                    filename, noaa_fixture(filename).decode("utf-8")
                )
                self.assertEqual(metadata["collection_name"], SOURCES[filename]["collection"])
                if SOURCES[filename]["requires_chronology_table"]:
                    self.assertEqual(metadata["chronology_row_count"], 33)

    def test_wrong_coverage_fails_closed(self) -> None:
        filename = "tan2024-f11_iso.txt"
        text = noaa_fixture(filename).decode("utf-8").replace(
            "# First_Year: 7774", "# First_Year: 7775"
        )
        with self.assertRaises(SourceValidationError):
            validate_source(filename, text)

    def test_missing_dated_horizons_fails_closed(self) -> None:
        filename = "tan2024-f11_trace.txt"
        with self.assertRaises(SourceValidationError):
            validate_source(filename, noaa_fixture(filename, chronology_rows=32).decode("utf-8"))

    def test_all_files_validate_before_any_write(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            calls = iter([
                noaa_fixture("tan2024-f11_iso.txt"),
                noaa_fixture("tan2024-f11_trace.txt", chronology_rows=32),
                noaa_fixture("tan2024-f11_drought.txt"),
            ])

            def downloader(_url: str) -> bytes:
                return next(calls)

            with self.assertRaises(SourceValidationError):
                ingest(Path(directory), downloader=downloader)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_import_preserves_exact_source_bytes_and_manifest_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixtures = {
                name: noaa_fixture(name) for name in SOURCES
            }

            def downloader(url: str) -> bytes:
                return next(
                    fixtures[name] for name, source in SOURCES.items()
                    if source["url"] == url
                )

            manifest = ingest(Path(directory), downloader=downloader)
            self.assertEqual(len(manifest["files"]), 3)
            for record in manifest["files"]:
                self.assertEqual(
                    (Path(directory) / record["filename"]).read_bytes(),
                    fixtures[record["filename"]],
                )
                self.assertEqual(len(record["sha256"]), 64)
            self.assertTrue((Path(directory) / "manifest.json").is_file())


if __name__ == "__main__":
    unittest.main()
