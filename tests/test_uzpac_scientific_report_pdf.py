from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.build_uzpac_scientific_report_pdf import build_pdf, build_release_gate


def fixtures():
    case11 = {
        "report_id": "UZPAC-REPORT-TEST",
        "created_at_utc": "2026-12-14T00:00:00+00:00",
        "code_version": "test-sha",
        "requested_period_ce": {"start": 900, "end": 1200},
        "parameters": {"site_ids": ["uzpac_site_001", "uzpac_site_002"]},
        "limitations": ["Sample-level archaeobotanical data are unavailable."],
        "analyses": {
            "archaeological_site_integration": {
                "sites": [{
                    "site_id": "uzpac_site_001",
                    "name": "Axsikent",
                    "regional_attribution": {"membership_status": "UNRESOLVED"},
                    "archaeobotany": {
                        "status": "NOT_PRESENT_IN_REPOSITORY_INVENTORY",
                        "sample_record_count": None,
                    },
                    "climate_context": {"status": "PRESENT_PROVENANCE_REVIEW_REQUIRED"},
                }]
            },
            "cross_oasis_comparison": {
                "status": "BLOCKED",
                "scientific_reconstruction": False,
                "result": {"comparison_allowed": False},
            },
        },
    }
    case14 = {
        "audit_id": "CASE14-16",
        "scientific_release_status": "BLOCKED",
        "scientifically_validated_model_count": 0,
        "case14_instrumental_calibration": {},
        "case15_independent_validation": {},
        "case16_uncertainty_and_pseudoproxy": {
            "chronology_summary": {
                "dataset_count": 13,
                "total_observations": 18964,
                "observations_with_reported_2sigma_interval": 268,
                "coverage_fraction": 268 / 18964,
            },
            "bayesian_readiness": {
                "SPELEOTHEM_D18O": "BLOCKED",
                "SPELEOTHEM_D13C": "BLOCKED",
                "SPELEOTHEM_SR_CA": "BLOCKED",
            },
            "pseudoproxy_scenario_count": 54,
            "pseudoproxy_interval_coverage_90_range": [0.0578, 0.5718],
        },
        "release_blockers": ["No validated model."],
    }
    case17 = {
        "status": "QUALITATIVE_CONTEXT_ONLY",
        "comparator_count": 1,
        "numeric_comparison_performed": False,
        "comparators": [{
            "id": "TALISMAN_F11",
            "site": "Talisman Cave",
            "numeric_status": "NOT_RUN",
            "proxy_variables": ["d18O", "d13C"],
            "source_urls": ["https://example.org/source"],
            "data_urls": [],
            "publication_doi": "10.0000/example",
            "dataset_doi": "10.0000/data",
        }],
    }
    case18 = {
        "status": "GAPS_REMAIN",
        "axsikent_qanqa_repository_gaps": {
            "uzpac_site_001": {
                "site_name": "Axsikent",
                "repository_status": "NOT_PRESENT",
                "sample_record_count": None,
            }
        },
    }
    case19 = {
        "scientific_release_status": "BLOCKED",
        "scientifically_calibrated_model_count": 0,
        "chronology_reproduction": {
            "status": "EXPLORATORY_COPRA2_REPRODUCTION_WITH_EXPLICIT_ERROR_SCENARIOS",
            "published_posterior_imported": False,
            "copra2_package": {
                "name": "copra2",
                "version": "2.0.0rc11",
                "license": "GPL-3.0",
                "release_status": "PRE_RELEASE",
            },
            "counts": {
                "active_u_th_horizons": 33,
                "in_range_d18o_samples": 1926,
                "out_of_range_d18o_samples_excluded_from_run": 75,
            },
            "scenarios": [
                {"scenario": "gaussian_2sigma_to_1sigma_baseline", "monte_carlo_realizations": 5000, "mean_95pct_age_interval_width_years": 20.0, "between_dating_growth_variability": "OFF", "proxy_ensemble_finite_fraction": 0.99},
            ],
            "report_sha256": "copra2-report-sha256",
        },
        "chronology_reconciliation": {
            "status": "EXPLAINED_ONE_AMBIGUOUS_CLEAN_DERIVATIVE_LINK",
            "raw_source_proxy_links": 269,
            "raw_source_proxy_total": 18964,
            "clean_derivative_audit_links": 268,
            "clean_derivative_audit_total": 18964,
            "difference_raw_minus_clean": 1,
            "note": "The raw TON-1 δ13C source retains depth where the clean derivative has duplicate exact age/value matches at 58,965 cal yr BP.",
        },
        "release_blockers": ["Scientific approval is absent."],
    }
    f11 = {
        "status": "SOURCE_VERIFIED_RAW_FILES_ARCHIVED_COMPARISON_PENDING",
        "archive": {
            "archive_id": "UZPAC-ARCHIVE-TALISMAN-F11",
            "spatial_role": "REGIONAL_PROXY_ARCHIVE_NOT_ARCHAEOLOGICAL_SITE",
        },
        "source": {
            "landing_page": "https://www.ncei.noaa.gov/access/paleo-search/study/39720",
            "dataset_doi": "10.25921/wasd-k028",
            "publication_doi": "10.1073/pnas.2321645121",
        },
        "series": [{
            "series_id": "F11_iso",
            "first_year_bp": 7774,
            "last_year_bp": 656,
            "evidence_class": "PROXY",
            "native_units": "δ18O and δ13C: per mil VPDB",
            "observation_count": 2001,
            "age_range_cal_yr_BP": "656–7774",
            "exact_depth_matches_to_reported_u_th_horizons": 33,
        }],
    }
    return case11, case14, case17, case18, case19, f11


class ScientificReportPdfTests(unittest.TestCase):
    def test_release_gate_never_promotes_missing_evidence(self) -> None:
        gate = build_release_gate(*fixtures())
        self.assertEqual(gate["scientific_release_status"], "BLOCKED")
        self.assertEqual(gate["model_acceptance_status"], "NO_MODEL_ACCEPTED")
        self.assertEqual(gate["scientifically_validated_model_count"], 0)
        self.assertTrue(any("Axsikent" in item for item in gate["release_blockers"]))
        self.assertEqual(gate["chronology_reconciliation"]["difference_raw_minus_clean"], 1)
        self.assertFalse(gate["chronology_reproduction"]["published_posterior_imported"])
        self.assertEqual(gate["chronology_reproduction"]["counts"]["active_u_th_horizons"], 33)
        self.assertEqual(gate["chronology_reproduction"]["copra2_package"]["version"], "2.0.0rc11")

    def test_pdf_is_created_with_release_gate_sidecar(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "uzpac_report.pdf"
            gate = build_pdf(*fixtures(), output)
            self.assertEqual(gate["scientific_release_status"], "BLOCKED")
            self.assertTrue(output.is_file())
            self.assertTrue(output.read_bytes().startswith(b"%PDF"))
            self.assertGreater(output.stat().st_size, 1000)
            self.assertEqual(gate["chronology_reconciliation"]["raw_source_proxy_links"], 269)


if __name__ == "__main__":
    unittest.main()
