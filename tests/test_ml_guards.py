import json
import tempfile
import unittest
from unittest.mock import patch

import ml_paleo_ensemble as ml
from paleo_master_cli import interp_val, load_cave_group

from soil_self_healing import get_soilgrids_profile
from seasonal_paleo import _strict_series_value
from integrate_all_external_sources import read_discharge_cache, parse_noaa_guliya_decadal_text, parse_noaa_steinhilber_tsi_text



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

    def test_discharge_cache_requires_modelled_source_metadata(self):
        legacy = {"daily": {"river_discharge": [3.0, 4.0]}}
        verified = {
            "daily": {"river_discharge": [3.0, None, 4.0]},
            "_metadata": {
                "source": "open-meteo-flood-api",
                "provenance_class": "MODELLED",
                "synthetic": False,
                "variable": "river_discharge",
            },
        }
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as handle:
            json.dump(legacy, handle)
            handle.flush()
            self.assertEqual(read_discharge_cache(handle.name), [])
            handle.seek(0)
            handle.truncate()
            json.dump(verified, handle)
            handle.flush()
            self.assertEqual(read_discharge_cache(handle.name), [3.0, 4.0])

    def test_seasonal_proxy_interpolation_rejects_missing_period(self):
        with self.assertRaisesRegex(RuntimeError, "edge-value extrapolation is disabled"):
            _strict_series_value({100: 0.1, 200: 0.2}, 300, "seasonal proxy")

    def test_noaa_guliya_parser_uses_declared_period_and_primary_columns(self):
        fixture = (
            "PERIOD OF RECORD: 1990 - 1000 A.D.\\n"
            "Data:\\n"
            "1990  -12.35                         2000 1990 -16.91\\n"
            "1980  -13.75                         1990 1980 -17.20\\n"
            "999   -10.00\\n"
        )
        self.assertEqual(
            parse_noaa_guliya_decadal_text(fixture),
            [(1990, -12.35), (1980, -13.75)],
        )

    def test_noaa_guliya_parser_refuses_unknown_chronology(self):
        with self.assertRaisesRegex(ValueError, "PERIOD OF RECORD"):
            parse_noaa_guliya_decadal_text("Data:\\n1990 -12.35\\n")

    def test_noaa_solar_parser_uses_named_tsi_column_and_cal_bp(self):
        fixture = (
            "# NOAA_Landing_Page: https://www.ncei.noaa.gov/access/paleo-search/study/12894\\n"
            "#   First_Year: 9389\\n"
            "#   Last_Year: -27\\n"
            "#   Time_Unit: cal yr BP\\n"
            "age_calBP\\t1.PC\\t1.PCErr\\tPhi\\tPhiErr\\tTSI\\tTSIErr\\n"
            "-27\\t1.0\\t0.03\\t617\\t63\\t0.31\\t0.53\\n"
            "17\\t1.06\\t0.06\\t512\\t107\\t0.19\\t0.49\\n"
            "9389\\t0.2\\t0.01\\t50\\t10\\t-0.8\\t0.5\\n"
        )
        self.assertEqual(
            parse_noaa_steinhilber_tsi_text(fixture),
            [(1977, 0.31), (1933, 0.19), (-7439, -0.8)],
        )

    def test_noaa_solar_parser_refuses_unknown_time_unit(self):
        fixture = (
            "# NOAA_Landing_Page: https://www.ncei.noaa.gov/access/paleo-search/study/12894\\n"
            "#   First_Year: 9389\\n#   Last_Year: -27\\n#   Time_Unit: BP\\n"
            "age_calBP\\t1.PC\\t1.PCErr\\tPhi\\tPhiErr\\tTSI\\tTSIErr\\n"
            "-27\\t1\\t0.03\\t617\\t63\\t0.31\\t0.53\\n"
        )
        with self.assertRaisesRegex(ValueError, "cal yr BP"):
            parse_noaa_steinhilber_tsi_text(fixture)


if __name__ == "__main__":
    unittest.main()
