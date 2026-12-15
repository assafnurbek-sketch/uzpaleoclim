import tempfile
import unittest
from pathlib import Path

from uzpac.science.d18o_ingestion import D13C_SOURCES, SOURCES, _uncertainty_by_depth, audit_all, audit_d13c_all, ingest_source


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

    def test_unused_and_hiatus_dates_do_not_transfer_uncertainty(self):
        chronology = [
            {"depth_top_mm": "10.0", "age_corr_2s_ka": "0.02", "date_used": "yes", "date_type": "U-Th"},
            {"depth_top_mm": "11.0", "age_corr_2s_ka": "0.03", "date_used": "no", "date_type": "U-Th"},
            {"depth_top_mm": "12.0", "age_corr_2s_ka": "0.04", "date_used": "yes", "date_type": "Hiatus"},
        ]
        links, has_column = _uncertainty_by_depth(chronology, self.spec)
        self.assertTrue(has_column)
        self.assertEqual(links, {10.0: 0.02})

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
                self.assertGreater(dataset['observation_count'], 0)
                if dataset['source']['clean_path']:
                    self.assertEqual(statuses['clean_to_noaa_match'], 'PASS')
                else:
                    self.assertEqual(statuses['raw_observation_rows'], 'PASS')
                    self.assertEqual(statuses['age_units'], 'PASS')
                    self.assertEqual(statuses['age_uncertainty'], 'NOT VERIFIED')
                    self.assertEqual(statuses['source_copy_integrity'], 'NOT VERIFIED')

    def test_repository_clean_d13c_series_match_their_noaa_sources(self):
        repository_root = Path(__file__).resolve().parents[1]
        report = audit_d13c_all(repository_root)
        self.assertEqual(len(D13C_SOURCES), 5)
        self.assertEqual(len(report["datasets"]), 5)
        for dataset in report["datasets"]:
            statuses = {item["name"]: item["status"] for item in dataset["checks"]}
            with self.subTest(source=dataset["source"]["source_id"]):
                self.assertEqual(statuses["age_units"], "PASS")
                self.assertGreater(dataset["observation_count"], 0)
                if dataset["source"]["clean_path"]:
                    self.assertEqual(statuses["clean_to_noaa_match"], "PASS")
                else:
                    self.assertEqual(statuses["raw_observation_rows"], "PASS")
                    self.assertEqual(statuses["age_uncertainty"], "NOT VERIFIED")

    def test_ks08_6_raw_only_series_are_included_without_invented_uncertainty(self):
        repository_root = Path(__file__).resolve().parents[1]
        d18o = next(
            item for item in audit_all(repository_root)["datasets"]
            if item["source"]["source_id"] == "KESANG_KS08_6_D18O"
        )
        d13c = next(
            item for item in audit_d13c_all(repository_root)["datasets"]
            if item["source"]["source_id"] == "KESANG_KS08_6_D13C"
        )
        for dataset in (d18o, d13c):
            self.assertEqual(dataset["observation_count"], 46)
            self.assertEqual(dataset["source"]["reported_u_th_horizon_count"], 4)
            self.assertEqual(
                dataset["source"]["age_model_method_status"],
                "PUBLISHED_LINEAR_INTERPOLATION_BETWEEN_FOUR_230TH_HORIZONS",
            )
            self.assertEqual(dataset["source"]["age_uncertainty_status"], "NOT_AVAILABLE_PER_OBSERVATION")
            self.assertTrue(all(item["age_uncertainty"] is None for item in dataset["observations"]))
            self.assertTrue(all(
                item["source_match_status"] == "RAW_SOURCE_ONLY_NO_CLEAN_DERIVATIVE"
                for item in dataset["observations"]
            ))
            checks = {item["name"]: item["status"] for item in dataset["checks"]}
            self.assertEqual(checks["age_units"], "PASS")
            self.assertEqual(checks["source_copy_integrity"], "NOT VERIFIED")
            self.assertEqual(checks["age_order"], "PASS")
            self.assertEqual(checks["depth_completeness"], "PASS")
            self.assertEqual(checks["depth_order"], "PASS")
            self.assertEqual(checks["duplicate_ages"], "PASS")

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
