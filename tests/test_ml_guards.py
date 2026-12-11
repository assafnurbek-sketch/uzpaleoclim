import unittest
from unittest.mock import patch

import ml_paleo_ensemble as ml
from paleo_master_cli import interp_val, load_cave_group

from soil_self_healing import get_soilgrids_profile



class MLGuardTests(unittest.TestCase):
    def test_scaler_rejects_feature_dimension_mismatch(self):
        with self.assertRaisesRegex(ValueError, "Feature dimension mismatch"):
            ml.standardize_transform([[1.0, 2.0, 3.0]], [0.0, 0.0], [1.0, 1.0])

    def test_scaler_rejects_mismatched_scaler_dimensions(self):
        with self.assertRaisesRegex(ValueError, "Scaler means/stds dimension mismatch"):
            ml.standardize_transform([[1.0]], [0.0], [])

    @patch.object(ml, "load_yearly_era5", return_value={})
    def test_model_training_refuses_synthetic_calibration(self, _mock_loader):
        with self.assertRaisesRegex(RuntimeError, "Synthetic training fallback is disabled"):
            ml.train_top3_models(40.88, 71.45, {}, {}, {}, {})

    def test_empty_proxy_group_does_not_divide_by_zero(self):
        self.assertEqual(load_cave_group([("missing-file-for-test.csv", 1.0)], 10), {})

    def test_interpolation_handles_empty_proxy(self):
        self.assertEqual(interp_val({}, [], 500), 0.0)
 
    @patch("soil_self_healing._load_cache")
    @patch("soil_self_healing._fetch_isric_soilgrids", return_value=None)
    @patch("soil_self_healing._fetch_openmeteo_fallback")
    @patch("soil_self_healing._save_cache")
    @patch("soil_self_healing.threading.Thread")
    def test_unverified_legacy_soil_cache_is_not_trusted(
        self, _thread, _save, fallback, _isric, load_cache
    ):
        load_cache.return_value = {
            "1.000_2.000": {
                "score": 99.0, "source": "OldCache", "is_fallback": False,
                "updated_at": 9999999999,
            }
        }
        fallback.return_value = {
            "score": None, "source": "Unavailable",
            "provenance_class": "UNAVAILABLE", "is_fallback": True,
        }
        result = get_soilgrids_profile(1.0, 2.0, include_metadata=True)
        self.assertIsNone(result["score"])
        self.assertEqual(result["source"], "Unavailable")
        fallback.assert_called_once()

    def test_strict_proxy_interpolation_rejects_edge_extrapolation(self):
        with self.assertRaisesRegex(RuntimeError, "edge-value extrapolation is disabled"):
            ml._strict_proxy_value({100: 1.0, 200: 2.0}, [100, 200], 50, "test proxy")

    def test_feature_coverage_guard_reports_missing_series(self):
        empty = {}
        proxies = {
            "ks_o": empty, "ton_o": empty,
            "ks_c": empty, "ton_c": empty,
        }
        with self.assertRaisesRegex(RuntimeError, "ML calibration blocked"):
            ml.validate_feature_coverage(proxies, empty, empty, empty, 1950, 2006)


if __name__ == "__main__":
    unittest.main()
