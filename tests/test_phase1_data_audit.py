import json
import tempfile
import unittest
from pathlib import Path

from scripts.audit_phase1_data import _era5_findings, _summarize_d18o, _summarize_d13c, build_report, inspect_csv, inspect_file, inspect_json, render_markdown


class PhaseOneDataAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.data.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def test_header_only_csv_is_detected(self):
        path = self.data / "era5_master_test.csv"
        path.write_text("year,temp\n", encoding="utf-8")
        result = inspect_csv(path)
        self.assertEqual(result["parse_status"], "HEADER_ONLY")
        self.assertEqual(result["row_count"], 0)

    def test_low_cardinality_long_numeric_array_is_flagged(self):
        path = self.data / "era5_safe_daily_test.json"
        path.write_text(
            json.dumps({"time": ["1950-01-15"] * 30, "temperature": [1, 2, 3, 4] * 8}),
            encoding="utf-8",
        )
        result = inspect_json(path)
        self.assertTrue(result["low_cardinality_numeric_arrays"])
        self.assertEqual(result["array_summaries"]["temperature"]["unique_non_null"], 4)

    def test_audit_is_read_only_and_hashes_files(self):
        path = self.data / "sample.csv"
        original = "year,value\n1,10\n2,11\n"
        path.write_text(original, encoding="utf-8")
        before = path.read_bytes()
        report = build_report(self.root)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(report["data_file_count"], 1)
        self.assertEqual(len(report["files"][0]["sha256"]), 64)
        self.assertFalse(report["scientific_verification_claimed"])
        self.assertEqual(report["files"][0]["audit_status"], "PARTIALLY_VERIFIED")

    def test_monthly_time_axis_is_not_mislabelled_as_daily(self):
        path = self.data / "era5_safe_daily_monthly.json"
        path.write_text(
            json.dumps({
                "time": ["2020-01-15", "2020-02-15", "2020-03-15"],
                "temperature": [1.0, 2.0, 3.0],
            }),
            encoding="utf-8",
        )
        result = inspect_json(path)
        self.assertGreater(result["time_axes"]["time"]["median_step_days"], 1.5)

    def test_local_seasonal_monthly_axis_is_flagged_not_daily(self):
        path = self.data / "era5_local_seasonal_test.json"
        path.write_text(
            json.dumps({
                "daily": {
                    "time": ["1951-01-15", "1951-02-15", "1951-03-15"],
                    "temperature_2m_mean": [1.0, 1.0, 1.0],
                }
            }),
            encoding="utf-8",
        )
        result = inspect_file(path, self.data)
        self.assertIn("temporal_axis_not_daily", result["flags"])
        self.assertEqual(result["audit_status"], "NOT_VERIFIED")

    def test_local_master_monthly_axis_is_not_verified(self):
        path = self.data / "era5_local_master_test.json"
        path.write_text(
            json.dumps({
                "time": ["1950-01-15", "1950-02-15", "1950-03-15"],
                "temperature_2m_mean": [1.0, 1.0, 1.0],
            }),
            encoding="utf-8",
        )
        result = inspect_file(path, self.data)
        self.assertIn("temporal_axis_not_daily", result["flags"])
        self.assertEqual(result["audit_status"], "NOT_VERIFIED")

    def test_malformed_json_is_not_verified(self):
        path = self.data / "broken.json"
        path.write_text("{bad", encoding="utf-8")
        report = build_report(self.root)
        self.assertEqual(report["parse_failure_count"], 1)
        self.assertEqual(report["files"][0]["audit_status"], "NOT_VERIFIED")

    def test_text_metadata_is_extracted(self):
        path = self.data / "tree_source.txt"
        path.write_text("# Site_Name: Test Ridge\n# DOI: 10.0000/example\n", encoding="utf-8")
        from scripts.audit_phase1_data import inspect_text
        result = inspect_text(path)
        self.assertEqual(result["metadata"]["Site_Name"], "Test Ridge")
        self.assertEqual(result["metadata"]["DOI"], "10.0000/example")

    def test_era5_cadence_counts_are_separated_by_cache_group(self):
        files = [
            {"path": "data/era5_safe_daily_a.json", "flags": ["temporal_axis_not_daily"], "low_cardinality_numeric_arrays": [], "time_axes": {}},
            {"path": "data/era5_local_seasonal_b.json", "flags": ["temporal_axis_not_daily"], "low_cardinality_numeric_arrays": [], "time_axes": {}},
        ]
        findings = {item["dataset_group"]: item for item in _era5_findings(files)}
        self.assertEqual(findings["era5_safe_daily_json"]["non_daily_time_axis_files"], 1)
        self.assertEqual(findings["era5_local_seasonal_json"]["non_daily_time_axis_files"], 1)

    def test_repository_source_audits_include_ks08_6_without_uncertainty_imputation(self):
        repository_root = Path(__file__).resolve().parents[1]
        for report in (_summarize_d18o(repository_root), _summarize_d13c(repository_root)):
            self.assertEqual(len(report["datasets"]), 5)
            item = next(row for row in report["datasets"] if "KS08_6" in row["source_id"])
            self.assertEqual(item["observations"], 46)
            self.assertEqual(item["checks"]["age_uncertainty"], "NOT VERIFIED")
            self.assertEqual(item["checks"]["age_units"], "PARTIALLY VERIFIED")
            self.assertEqual(item["checks"]["source_copy_integrity"], "NOT VERIFIED")
            self.assertEqual(item["checks"]["raw_observation_rows"], "PASS")

    def test_report_contains_file_inventory(self):
        (self.data / "sample.csv").write_text("year,value\n1,10\n", encoding="utf-8")
        report = build_report(self.root)
        markdown = render_markdown(report)
        self.assertIn("ma’lumotlar va xronologiya auditi", markdown)
        self.assertIn("sample.csv", markdown)
        self.assertIn("SHA-256", markdown)


if __name__ == "__main__":
    unittest.main()
