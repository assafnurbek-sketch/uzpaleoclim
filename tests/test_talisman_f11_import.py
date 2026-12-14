import gzip
import hashlib
import json
import unittest
from pathlib import Path

from scripts.import_talisman_f11_sources import (
    compare_legacy_rows,
    exact_horizon_depth_count,
    parse_chronology_horizons,
    parse_noaa_text,
)


class TalismanF11ImportTests(unittest.TestCase):
    def test_parses_noaa_multiline_variables_and_rows(self):
        raw = (
            b"# Talisman F11\n"
            b"# F11-1 4 637.9 0.8 304 7 421 10 605.3 1.9 0.0122 0.0001 830 6 821 9 607 2 755 9 yes\n"
            b"## depth\tdepth,,,millimeter,,speleothems,,,N,\n"
            b"## age\tage,,,calendar year before present,,speleothems,,,N,\n"
            b"## d18O\tdelta 18O,calcite,,per mil VPDB,,speleothems,,,N,\n"
            b"depth\tage\td18O\n"
            b"4\t755\t-10.2\n"
            b"5\t800\t-10.3\n"
        )
        columns, rows, horizons = parse_noaa_text(raw)
        self.assertEqual(columns, ["depth", "age", "d18O"])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["depth"], 4.0)
        self.assertEqual(rows[1]["age"], 800.0)
        self.assertEqual(len(horizons), 1)
        self.assertEqual(horizons[0]["age_corr_BP1950"], 755.0)
        self.assertEqual(horizons[0]["age_corr_2s_yr"], 9.0)
        self.assertTrue(horizons[0]["date_used"])


    def test_parses_legacy_2021_chronology_layout_without_date_used(self):
        raw = (
            b"# Talisman F11 legacy\n"
            b"# F11-1\t4\t637.9\t0.8\t304\t7\t421\t10\t605.3\t1.9\t0.0122\t0.0001\t2016\t830\t6\t821\t9\t607\t2\t755\t9\n"
            b"## Age\tage,,,calendar year before present,,speleothems,,,N,\n"
            b"## d18O\tdelta 18O,calcite,,per mil VPDB,,speleothems,,,N,\n"
            b"## d13C\tdelta 13C,calcite,,per mil VPDB,,speleothems,,,N,\n"
            b"## GrowthRate\tgrowth rate,,,millimeter per year,,speleothems,,,N,\n"
            b"Age\td18O\td13C\tGrowthRate\n"
            b"3003\t-10.0\t-5.0\t0.035\n"
        )
        columns, rows, horizons = parse_noaa_text(raw)
        self.assertEqual(len(rows), 1)
        self.assertEqual(horizons[0]["age_corr_BP1950"], 755.0)
        self.assertEqual(horizons[0]["age_corr_2s_yr"], 9.0)
        self.assertIsNone(horizons[0]["date_used"])


    def test_archived_noaa_sources_match_manifest_and_registry(self):
        root = Path(__file__).resolve().parents[1]
        base = root / "data/external_sources/talisman2024"
        manifest = json.loads((base / "source_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "RAW_SOURCE_FILES_VERIFIED_AND_ARCHIVED")
        self.assertEqual(manifest["chronology"]["u_th_horizon_count"], 33)
        self.assertEqual(manifest["chronology"]["isotope_observations_with_exact_horizon_depth"], 33)
        self.assertEqual(manifest["chronology"]["isotope_observations_without_exact_horizon_depth"], 1968)
        for source in manifest["source_files"]:
            archive_path = root / source["repository_path"]
            compressed = archive_path.read_bytes()
            self.assertEqual(hashlib.sha256(compressed).hexdigest(), source["repository_sha256"])
            raw = gzip.decompress(compressed)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), source["raw_sha256"])
            columns, rows, _ = parse_noaa_text(raw)
            self.assertEqual(columns, source["columns"])
            self.assertEqual(len(rows), source["observation_count"])
        horizon_lines = (base / "talisman_f11_u_th_horizons.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(horizon_lines) - 1, 33)

        registry = json.loads((root / "data/dataset_registry.json").read_text(encoding="utf-8"))
        registered = {row["dataset_id"]: row for row in registry["datasets"]}
        self.assertIn("UZPAC-TALISMAN-F11-ISOTOPES-TAN2024", registered)
        self.assertIn("UZPAC-TALISMAN-F11-TRACE-TAN2024", registered)
        self.assertIn("UZPAC-TALISMAN-F11-PUBLISHED-DROUGHT-INDEX-TAN2024", registered)

    def test_gzip_round_trip_preserves_exact_source_bytes(self):
        source = b"# source\n## age\tage,,,calendar year before present\nage\n1000\n"
        packed = gzip.compress(source, compresslevel=9, mtime=0)
        self.assertEqual(gzip.decompress(packed), source)
        self.assertEqual(
            hashlib.sha256(gzip.decompress(packed)).hexdigest(),
            hashlib.sha256(source).hexdigest(),
        )

    def test_exact_horizon_link_requires_exact_depth(self):
        rows = [{"depth": 4.0}, {"depth": 5.0}, {"depth": 6.0}]
        horizons = [
            {"depth_top_mm": 4.0},
            {"depth_top_mm": 5.5},
        ]
        self.assertEqual(exact_horizon_depth_count(rows, horizons), 1)

    def test_legacy_versions_are_compared_but_not_merged(self):
        current = [
            {"age": 1000.0, "d18O": -10.0, "d13C": -5.0},
            {"age": 1100.0, "d18O": -11.0, "d13C": -6.0},
        ]
        legacy = [
            {"Age": 1000.0, "d18O": -10.0, "d13C": -5.0},
            {"Age": 1100.0, "d18O": -11.2, "d13C": -6.0},
        ]
        result = compare_legacy_rows(current, legacy)
        self.assertEqual(result["matching_age_points"], 2)
        self.assertEqual(result["both_isotopes_exact_matches"], 1)
        self.assertEqual(result["at_least_one_isotope_value_differs"], 1)
        self.assertEqual(result["policy"], "VERSIONS_RETAINED_SEPARATELY_NO_VALUE_MERGING")


if __name__ == "__main__":
    unittest.main()
