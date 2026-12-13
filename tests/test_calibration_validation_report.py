import unittest

from uzpac.api.calibration_validation import build_calibration_validation_report


class CalibrationValidationReportTests(unittest.TestCase):
    def test_report_preserves_archive_specific_scientific_gates(self):
        report = build_calibration_validation_report()
        self.assertEqual(report["scientifically_calibrated_models"], 0)
        self.assertEqual(
            report["archive_specific_calibration"]["tree_ring"]["calibration_period_ce"],
            [1959, 1980],
        )
        self.assertEqual(
            report["archive_specific_calibration"]["speleothem_delta18o_delta13c"]["status"],
            "PROXY_USE_ALLOWED_TRANSFER_CALIBRATION_PENDING",
        )
        self.assertFalse(report["release_gate"]["scientific_approval"])

    def test_speleothem_proxy_use_is_allowed_without_claiming_transfer_calibration(self):
        report = build_calibration_validation_report()
        speleo = report["archive_specific_calibration"]["speleothem_delta18o_delta13c"]
        self.assertTrue(speleo["proxy_based_paleo_interpretation_allowed"])
        self.assertEqual(
            speleo["instrumental_transfer_calibration"],
            "PENDING_TARGET_SITE_MODERN_MONITORING_AND_INDEPENDENT_VALIDATION",
        )
        self.assertEqual(
            report["proxy_based_paleo_interpretation"]["source_observation_count"],
            12978,
        )
        self.assertEqual(
            report["proxy_based_paleo_interpretation"]["core_isotope_series_count"],
            10,
        )
        self.assertTrue(report["release_gate"]["proxy_evidence_use_allowed"])
        self.assertFalse(report["release_gate"]["quantitative_climate_reconstruction_allowed"])

    def test_report_exposes_validation_protocols_and_uncertainty_gaps(self):
        report = build_calibration_validation_report()
        methods = report["independent_validation"]["methods"]
        self.assertIn("leave_one_site_out_raw_tree_ring_transfer", methods)
        self.assertIn("leave_one_proxy_out_pages2k_transfer", methods)
        self.assertIn("expanding_window_rolling_origin_blocked_validation", methods)
        self.assertEqual(
            report["uncertainty"]["bayesian_hierarchical_readiness"]["status"],
            "BLOCKED",
        )
        self.assertEqual(
            report["uncertainty"]["monte_carlo_residual_bootstrap"]["age_depth_uncertainty_propagation"],
            "BLOCKED_CROSS_DEPTH_COVARIANCE_NOT_PROVIDED",
        )
        self.assertEqual(report["pseudoproxy"]["scenario_count"], 54)
        self.assertFalse(report["pseudoproxy"]["real_proxy_validation"])


if __name__ == "__main__":
    unittest.main()
