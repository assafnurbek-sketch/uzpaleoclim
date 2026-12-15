"""Tests for Case 17–19 evidence and scientific-release reporting."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_speleothem_proxy_evidence import build_proxy_records
from scripts.run_case17_19_evidence_closure import (
    ROOT,
    build_case18,
    build_reports,
    write_reports,
)


class Case1719Tests(unittest.TestCase):
    def test_real_registries_validate_and_fail_closed(self) -> None:
        case17, case18, case19 = build_reports(
            ROOT,
            phase6_summary={"total_observations": 18964, "observations_with_reported_2sigma_interval": 268},
            copra2_report={
                "reproduction_status": "EXPLORATORY_COPRA2_REPRODUCTION_WITH_EXPLICIT_ERROR_SCENARIOS",
                "published_posterior_imported": False,
                "scientific_release_status": "BLOCKED",
                "copra2_package": {
                    "name": "copra2",
                    "version": "2.0.0rc11",
                    "license": "GPL-3.0",
                    "release_status": "PRE_RELEASE",
                },
                "input_files": {"source_manifest": "test-sha256"},
                "counts": {
                    "active_u_th_horizons": 33,
                    "in_range_d18o_samples": 1926,
                    "out_of_range_d18o_samples_excluded_from_run": 75,
                },
                "scenarios": [
                    {
                        "scenario": "gaussian_2sigma_to_1sigma_baseline",
                        "status": "EXPLORATORY_REPRODUCTION_NOT_PUBLISHED_POSTERIOR",
                        "monte_carlo_realizations": 5000,
                        "interpolation": "pchip",
                        "between_dating_growth_variability": "OFF",
                        "interp_uncertainty_factor": None,
                        "sigma_divisor": 2.0,
                        "error_interpretation": "Gaussian approximation",
                        "age_depth_covariance_dimension": 33,
                        "mean_95pct_age_interval_width_years": 20.0,
                        "proxy_ensemble_rows": 1940,
                        "proxy_ensemble_missing_value_count": 100,
                        "proxy_ensemble_finite_fraction": 0.99,
                        "proxy_ensemble_dt_years": 4,
                    }
                ],
                "interpretation_limits": ["Not the published posterior."],
            },
            copra2_report_sha256="copra2-report-sha256",
        )
        self.assertFalse(case17["numeric_comparison_performed"])
        self.assertEqual(case17["comparator_count"], 4)
        self.assertIsNone(
            case18["axsikent_qanqa_repository_gaps"]["uzpac_site_001"][
                "sample_record_count"
            ]
        )
        self.assertEqual(case18["regional_archaeobotanical_site_count"], 3)
        self.assertEqual(case19["scientific_release_status"], "BLOCKED")
        self.assertEqual(case19["scientifically_calibrated_model_count"], 0)
        self.assertEqual(case19["case_status_count"], 19)
        chronology = case19["chronology_evidence"]
        proxy_records, _proxy_manifest = build_proxy_records(ROOT)
        counts = {
            proxy_id: sum(1 for row in proxy_records if row["proxy_id"] == proxy_id)
            for proxy_id in {
                "SPELEOTHEM_DELTA18O",
                "SPELEOTHEM_DELTA13C",
                "SPELEOTHEM_SR_CA",
            }
        }
        self.assertEqual(
            chronology["d18o_total_observations"],
            counts["SPELEOTHEM_DELTA18O"],
        )
        self.assertEqual(
            chronology["d13c_total_observations"],
            counts["SPELEOTHEM_DELTA13C"],
        )
        self.assertEqual(
            chronology["sr_ca_total_observations"],
            counts["SPELEOTHEM_SR_CA"],
        )
        self.assertEqual(
            chronology["sr_ca_unique_exact_depth_2sigma_links"],
            sum(
                row.get("age_uncertainty_2sigma_years") is not None
                for row in proxy_records
                if row["proxy_id"] == "SPELEOTHEM_SR_CA"
            ),
        )
        self.assertEqual(chronology["total_proxy_observations"], len(proxy_records))
        self.assertEqual(chronology["observations_with_reported_2sigma_interval"], 269)
        reconciliation = case19["chronology_reconciliation"]
        self.assertEqual(reconciliation["raw_source_proxy_links"], 269)
        self.assertEqual(reconciliation["clean_derivative_audit_links"], 268)
        self.assertEqual(reconciliation["difference_raw_minus_clean"], 1)
        self.assertIn("58,965 cal yr BP", reconciliation["note"])
        reproduction = case19["chronology_reproduction"]
        self.assertEqual(
            reproduction["status"],
            "EXPLORATORY_COPRA2_REPRODUCTION_WITH_EXPLICIT_ERROR_SCENARIOS",
        )
        self.assertFalse(reproduction["published_posterior_imported"])
        self.assertEqual(reproduction["counts"]["active_u_th_horizons"], 33)
        self.assertEqual(reproduction["report_sha256"], "copra2-report-sha256")
        self.assertEqual(reproduction["copra2_package"]["version"], "2.0.0rc11")
        self.assertEqual(reproduction["scenarios"][0]["proxy_ensemble_missing_value_count"], 100)
        self.assertEqual(
            chronology["observations_with_reported_2sigma_interval"],
            sum(
                row.get("age_uncertainty_2sigma_years") is not None
                for row in proxy_records
            ),
        )
        self.assertEqual(chronology["talisman_f11"]["delta18o"]["bracketed_only"], 1893)
        self.assertEqual(chronology["talisman_f11"]["delta18o"]["outside_range"], 75)
        self.assertEqual(chronology["talisman_f11"]["derived_drought_index"]["observation_count"], 1762)
        self.assertEqual(
            chronology["d18o_unique_exact_depth_2sigma_links"],
            sum(
                row.get("age_uncertainty_2sigma_years") is not None
                for row in proxy_records
                if row["proxy_id"] == "SPELEOTHEM_DELTA18O"
            ),
        )
        self.assertEqual(
            chronology["d13c_unique_exact_depth_2sigma_links"],
            sum(
                row.get("age_uncertainty_2sigma_years") is not None
                for row in proxy_records
                if row["proxy_id"] == "SPELEOTHEM_DELTA13C"
            ),
        )



    def test_talisman_f11_archive_is_registered_but_not_numerically_compared(self) -> None:
        registry = json.loads(
            (ROOT / "data/independent_reconstruction_registry.json").read_text(
                encoding="utf-8"
            )
        )
        f11 = next(row for row in registry["records"] if row["id"] == "TALISMAN_F11_TAN_2024")
        self.assertEqual(
            f11["comparability"]["numeric_status"],
            "RAW_SERIES_ARCHIVED_NUMERIC_COMPARISON_NOT_RUN",
        )
        self.assertIn("ARCHIVED_HASH_VERIFIED", f11["source_status"])

        datasets = json.loads((ROOT / "data/dataset_registry.json").read_text(encoding="utf-8"))
        ids = {row["dataset_id"] for row in datasets["datasets"]}
        self.assertTrue({
            "UZPAC-TALISMAN-F11-ISOTOPES-TAN2024",
            "UZPAC-TALISMAN-F11-TRACE-TAN2024",
            "UZPAC-TALISMAN-F11-PUBLISHED-DROUGHT-INDEX-TAN2024",
        }.issubset(ids))
        derived = next(
            row for row in datasets["datasets"]
            if row["dataset_id"] == "UZPAC-TALISMAN-F11-PUBLISHED-DROUGHT-INDEX-TAN2024"
        )
        self.assertEqual(derived["provenance_class"], "RECONSTRUCTED")
        self.assertIn("not an independent fourth proxy", " ".join(derived["known_issues"]))

    def test_talisman_f11_f2_files_are_separated(self) -> None:
        registry = json.loads(
            (ROOT / "data/independent_reconstruction_registry.json").read_text(
                encoding="utf-8"
            )
        )
        records = {row["id"]: row for row in registry["records"]}
        f11 = records["TALISMAN_F11_TAN_2024"]
        f2 = records["TALISMAN_F2_TAN_2024"]
        f11_trace = (
            "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/"
            "kyrgyzstan/tan2024/tan2024-f11_trace.txt"
        )
        f2_iso = (
            "https://www.ncei.noaa.gov/pub/data/paleo/speleothem/asia/"
            "kyrgyzstan/tan2024/tan2024-f2_iso.txt"
        )
        self.assertIn(f11_trace, f11["data_urls"])
        self.assertNotIn(f2_iso, f11["data_urls"])
        self.assertEqual(f2["data_urls"], [f2_iso])
        self.assertEqual(
            f2["comparability"]["comparison_class"],
            "WITHIN_CAVE_REPLICATION_NOT_INDEPENDENT_SITE",
        )
        self.assertEqual(f11["location"]["latitude"], f2["location"]["latitude"])
        self.assertEqual(f11["location"]["longitude"], f2["location"]["longitude"])

    def test_sample_count_conflicts_are_preserved(self) -> None:
        report = build_case18(ROOT)
        self.assertEqual(len(report["sample_count_discrepancies"]), 2)
        names = {row["site"] for row in report["sample_count_discrepancies"]}
        self.assertEqual(names, {"Obishir V", "Surungur Rockshelter"})
        by_site = {row["site"]: row for row in report["sample_count_discrepancies"]}
        self.assertEqual(
            by_site["Obishir V"]["reported_sample_counts"],
            {"Table 1": 14, "Results text": 13},
        )
        self.assertIsNone(by_site["Obishir V"]["reported_sample_count"])

    def test_no_regional_finds_are_reassigned_to_target_sites(self) -> None:
        report = build_case18(ROOT)
        target_ids = {"uzpac_site_001", "uzpac_site_002"}
        regional_ids = {
            row["site_id"] for row in report["regional_archaeobotanical_sites"]
        }
        self.assertTrue(target_ids.isdisjoint(regional_ids))

    def test_output_bundle_has_hash_manifest(self) -> None:
        reports = build_reports(ROOT)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            write_reports(ROOT, output, *reports)
            manifest = json.loads(
                (output / "sha256_manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(len(manifest["source_sha256"]), 20)
            self.assertEqual(len(manifest["output_sha256"]), 6)
            self.assertTrue(
                (output / "case19_final_scientific_status.md").is_file()
            )

    def test_missing_input_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(FileNotFoundError, "Required Case 17–19"):
                build_reports(Path(directory))


if __name__ == "__main__":
    unittest.main()
