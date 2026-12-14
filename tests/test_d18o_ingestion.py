import tempfile
import unittest
from pathlib import Path

from uzpac.science.d18o_ingestion import D13C_SOURCES, SOURCES, audit_all, audit_d13c_all, ingest_source


NOAA_FIXTURE = """# NOAA test fixture
# Time_Unit: cal yr BP
# Chronology_Table:
# samp_id\tdepth_top_mm\tage_corr_2s_ka
# KS06A-1\t10.0\t0.02
# Variables
## age_calkaBP\tage,,,calendar kiloyear before present,,speleothems,,,N,
depth_mm\tage_calkaBP\td18OcarbVPDB\td13CcarbVPDB
10.0\t9.89\t-11.62\t-5.46
11.0\t9.84\t-11.68\t-5.09
12.0\t9.80\tNA\t-5.00
"""


class D18OIngestionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        self.spec = SOURCES[0]
        (self.root / self.spec.noaa_path).write_text(NOAA_FIXTURE, encoding="utf-8")
        (self.root / self.spec.clean_path).write_text(
            "age_bp,proxy_val\n9.89,-11.62\n9.84,-11.68\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_preserves_values_and_converts_ka_to_years_bp(self):
        observations, checks = ingest_source(self.root, self.spec)
        self.assertEqual(len(observations), 2)
        self.assertEqual(observations[0].isotope_value, -11.62)
        self.assertEqual(observations[0].age_value, 9.89)
        self.assertEqual(observations[0].age_unit, "cal ka BP")
        self.assertEqual(observations[0].age_years_bp, 9890.0)
        self.assertEqual(observations[0].bp_reference_year, 1950)
        self.assertEqual(observations[0].value_kind, "measured")
        self.assertEqual(len(observations[0].source_file_sha256), 64)
        self.assertEqual(len(observations[0].clean_file_sha256), 64)
        self.assertEqual(observations[0].clean_row, 2)
        self.assertEqual(observations[0].age_uncertainty, 0.02)
        self.assertEqual(observations[0].age_uncertainty_unit, "ka (2σ)")
        self.assertIn("PASS", [check.status for check in checks if check.name == "age_units"])

    def test_unmatched_clean_value_fails_without_substitution(self):
        (self.root / self.spec.clean_path).write_text(
            "age_bp,proxy_val\n9.89,-11.60\n", encoding="utf-8"
        )
        observations, checks = ingest_source(self.root, self.spec)
        self.assertEqual(observations, [])
        match_check = next(check for check in checks if check.name == "clean_to_noaa_match")
        self.assertEqual(match_check.status, "FAIL")

    def test_duplicate_clean_age_is_reported_as_not_verified(self):
        (self.root / self.spec.clean_path).write_text(
            "age_bp,proxy_val\n9.89,-11.62\n9.89,-11.62\n",
            encoding="utf-8",
        )
        _, checks = ingest_source(self.root, self.spec)
        duplicate_check = next(check for check in checks if check.name == "duplicate_clean_ages")
        self.assertEqual(duplicate_check.status, "NOT VERIFIED")

    def test_repository_clean_series_match_their_noaa_sources(self):
        repository_root = Path(__file__).resolve().parents[1]
        report = audit_all(repository_root)
        self.assertEqual(len(report['datasets']), 5)
        for dataset in report['datasets']:
            statuses = {item['name']: item['status'] for item in dataset['checks']}
            with self.subTest(source=dataset['source']['source_id']):
                self.assertEqual(statuses['age_units'], 'PASS')
                self.assertEqual(statuses['clean_to_noaa_match'], 'PASS')
                self.assertGreater(dataset['observation_count'], 0)
        ks08_6 = next(item for item in report["datasets"] if item["source"]["source_id"] == "KESANG_KS08_6_D18O")
        self.assertEqual(ks08_6["observation_count"], 46)
        self.assertEqual(ks08_6["source"]["source_representation"], "TRANSCRIBED_FROM_NOAA_ARCHIVE")
        self.assertTrue(all(row["age_uncertainty"] is None for row in ks08_6["observations"]))
        self.assertTrue(all(row["source_file_representation"] == "TRANSCRIBED_FROM_NOAA_ARCHIVE" for row in ks08_6["observations"]))

    def test_repository_clean_d13c_series_match_their_noaa_sources(self):
        repository_root = Path(__file__).resolve().parents[1]
        report = audit_d13c_all(repository_root)
        self.assertEqual(len(D13C_SOURCES), 5)
        self.assertEqual(len(report["datasets"]), 5)
        for dataset in report["datasets"]:
            statuses = {item["name"]: item["status"] for item in dataset["checks"]}
            with self.subTest(source=dataset["source"]["source_id"]):
                self.assertEqual(statuses["age_units"], "PASS")
                self.assertEqual(statuses["clean_to_noaa_match"], "PASS")
                self.assertGreater(dataset["observation_count"], 0)
        ks08_6 = next(item for item in report["datasets"] if item["source"]["source_id"] == "KESANG_KS08_6_D13C")
        self.assertEqual(ks08_6["observation_count"], 46)
        self.assertEqual(ks08_6["source"]["source_representation"], "TRANSCRIBED_FROM_NOAA_ARCHIVE")
        self.assertTrue(all(row["age_uncertainty"] is None for row in ks08_6["observations"]))

    def test_audit_command_renders_a_report_from_real_repository_data(self):
        import importlib.util
        repository_root = Path(__file__).resolve().parents[1]
        report = audit_all(repository_root)
        script_path = repository_root / 'scripts' / 'audit_d18o_sources.py'
        spec = importlib.util.spec_from_file_location('audit_d18o_sources', script_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        markdown = module.render_markdown(report)
        self.assertIn('UzPaC δ18O source-ingestion audit', markdown)
        self.assertIn('ambiguous_noaa_matches', markdown)
        self.assertNotEqual(report['overall_status'], 'FAIL')

    def test_missing_isotope_is_not_replaced_with_zero(self):
        observations, checks = ingest_source(self.root, self.spec)
        self.assertEqual(len(observations), 2)
        invalid_check = next(check for check in checks if check.name == "invalid_noaa_rows")
        self.assertEqual(invalid_check.status, "NOT VERIFIED")
        self.assertIn("1 NOAA rows", invalid_check.detail)


if __name__ == "__main__":
    unittest.main()
