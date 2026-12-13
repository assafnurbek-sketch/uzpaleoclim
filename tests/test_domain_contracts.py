import unittest

from uzpac.domain import DatasetEvidence, EvidenceClass, MethodCard, RunManifest
from uzpac.domain.evidence import ScientificEvidenceError
from uzpac.api.errors import (
    RequestValidationError, ScientificInputUnavailable, UpstreamDataUnavailable,
)


VALID_HASH = "a" * 64


def method_card():
    return MethodCard(
        method_id="test-method-v1",
        module_id="M03",
        version="1.0.0",
        rationale="Test fixture only",
        references=("https://example.org/reference",),
        equations_and_parameters={"equation": "fixture"},
        calibration_period="2000-2010",
        validation_design="unit test",
        outputs_and_units={"proxy": "permil"},
        uncertainty_method="not assessed in test fixture",
        failure_modes=("missing input",),
        acceptance_tests=("valid manifest",),
        implementation_status="test_only",
    )


class EvidenceContractTests(unittest.TestCase):
    def test_external_data_is_a_supported_evidence_class(self):
        item = DatasetEvidence(
            "ERA5-test", EvidenceClass.EXTERNAL_DATA, "degC",
            "https://example.org/data", VALID_HASH, "VERIFIED",
        )
        self.assertTrue(item.calibration_eligible)

    def test_synthetic_test_data_is_never_calibration_eligible(self):
        item = DatasetEvidence(
            "synthetic-fixture", EvidenceClass.SYNTHETIC_TEST, "degC",
            "test-fixture", VALID_HASH, "VERIFIED",
        )
        self.assertFalse(item.calibration_eligible)
        with self.assertRaises(ScientificEvidenceError):
            item.require_calibration_eligible()

    def test_unreviewed_proxy_is_blocked(self):
        item = DatasetEvidence(
            "proxy-x", EvidenceClass.PROXY, "permil",
            "doi:unverified", VALID_HASH, "PENDING",
        )
        with self.assertRaises(ScientificEvidenceError):
            item.require_calibration_eligible()

    def test_hash_must_be_sha256(self):
        with self.assertRaises(ScientificEvidenceError):
            DatasetEvidence("x", EvidenceClass.PROXY, "permil", "ref", "bad", "VERIFIED")

    def test_run_manifest_records_method_and_input_evidence(self):
        method = method_card()
        manifest = RunManifest(
            site_id="uzpac_site_001", site_name="Axsikent",
            latitude=40.88, longitude=71.45, start_year=300, end_year=400,
            code_version="test-sha", method=method,
            inputs=[DatasetEvidence(
                "proxy-a", EvidenceClass.PROXY, "permil", "doi:test", VALID_HASH, "VERIFIED"
            )],
        )
        payload = manifest.to_dict()
        self.assertEqual(payload["site"]["site_id"], "uzpac_site_001")
        self.assertEqual(payload["inputs"][0]["evidence_class"], "PROXY")
        self.assertTrue(payload["inputs"][0]["calibration_eligible"])

    def test_invalid_period_is_rejected(self):
        manifest = RunManifest(
            site_id="site", site_name="Site", latitude=0, longitude=0,
            start_year=2020, end_year=1900, code_version="sha", method=method_card(),
        )
        with self.assertRaises(ValueError):
            manifest.to_dict()

    def test_run_manifest_records_confirmed_regional_context(self):
        context = {
            "region_id": "fergana_valley",
            "membership_status": "confirmed_with_citation",
            "membership_evidence_id": "SRC-001",
            "period": {"start": 300, "end": 400, "date_convention": "CE"},
            "feature_values": {"elevation_mean_m": 500},
            "source_ids": {"elevation_mean_m": ["DEM-001"]},
            "evidence_classes": {"elevation_mean_m": "DEM_DERIVED"},
            "uncertainty": {"elevation_mean_m": {"std_m": 12}},
            "model_role": "contextual_covariates_and_stratification",
            "proxy_adjustment_applied": False,
            "regional_correction_coefficients": None,
        }
        manifest = RunManifest(
            site_id="uzpac_site_001", site_name="Axsikent",
            latitude=40.88, longitude=71.45, start_year=300, end_year=400,
            code_version="test-sha", method=method_card(), regional_context=context,
        )
        self.assertEqual(manifest.to_dict()["regional_context"]["region_id"], "fergana_valley")

    def test_run_manifest_rejects_candidate_context_injection(self):
        context = {
            "region_id": "fergana_valley",
            "membership_status": "candidate",
            "period": {"start": 300, "end": 400, "date_convention": "CE"},
            "feature_values": {"elevation_mean_m": 500},
            "model_role": "candidate_context_only_not_injected",
            "proxy_adjustment_applied": False,
            "regional_correction_coefficients": None,
        }
        manifest = RunManifest(
            site_id="uzpac_site_001", site_name="Axsikent",
            latitude=40.88, longitude=71.45, start_year=300, end_year=400,
            code_version="test-sha", method=method_card(), regional_context=context,
        )
        with self.assertRaises(ValueError):
            manifest.to_dict()


class APIErrorTaxonomyTests(unittest.TestCase):
    def test_error_classes_do_not_conflate_request_and_science_failures(self):
        self.assertEqual(RequestValidationError("bad").status, 400)
        self.assertEqual(ScientificInputUnavailable("missing proxy").status, 422)
        self.assertEqual(UpstreamDataUnavailable("ERA5 down").status, 503)


if __name__ == "__main__":
    unittest.main()
