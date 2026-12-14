import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import integrate_all_external_sources as external
import paleo_agro_system as agro
import paleo_master_cli as master
import ml_paleo_ensemble as ml


class FailClosedScientificInputTests(unittest.TestCase):
    def test_master_interpolation_rejects_empty_and_out_of_range(self):
        with self.assertRaises(ValueError):
            master.interp_val({}, [], 100)
        with self.assertRaisesRegex(ValueError, "extrapolation is disabled"):
            master.interp_val({100: 1.0, 200: 2.0}, [100, 200], 99)
        self.assertEqual(master.interp_val({100: 1.0, 200: 2.0}, [100, 200], 150), 1.5)

    def test_agro_interpolation_rejects_out_of_range(self):
        with self.assertRaisesRegex(ValueError, "extrapolation is disabled"):
            agro.interp_val({100: 1.0, 200: 2.0}, [100, 200], 201)

    def test_external_proxy_interpolation_rejects_missing_and_out_of_range(self):
        with self.assertRaises(ValueError):
            external.interp_series({}, 100)
        with self.assertRaisesRegex(ValueError, "extrapolation is disabled"):
            external.interp_series({100: 1.0, 200: 2.0}, 201)

    def test_natural_forcing_rejects_out_of_coverage(self):
        with self.assertRaisesRegex(RuntimeError, "Legacy NATURAL_FORCING is disabled"):
            master.interp_forcing(1951)

    def test_ml_training_does_not_create_synthetic_training_targets(self):
        with self.assertRaisesRegex(ValueError, "required"):
            ml.train_top3_models(40.0, 70.0, {}, {}, {}, {})

    def test_glofas_missing_verified_cache_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                with self.assertRaisesRegex(RuntimeError, "Verified GloFAS cache"):
                    external.get_glofas_baseline(40.88, 71.45)
            finally:
                os.chdir(previous)

    def test_legacy_soil_cache_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                Path("data").mkdir()
                Path("data/soilgrids_40.00_70.00.json").write_text(
                    json.dumps({"soc_g_kg": 13.5, "clay_pct": 21.0, "ph": 7.9}),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(RuntimeError, "SoilGrids model prediction unavailable"):
                    master.get_soil_profile(40.0, 70.0)
            finally:
                os.chdir(previous)

    def test_legacy_agro_soil_cache_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            try:
                os.chdir(tmp)
                Path("data").mkdir()
                Path("data/soilgrids_40.00_70.00.json").write_text(
                    json.dumps({
                        "soc_g_kg": 13.5, "clay_pct": 21.0, "sand_pct": 34.0,
                        "ph": 7.9, "cec_cmol_kg": 17.5,
                    }),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(RuntimeError, "Unverified legacy soil cache"):
                    agro.get_soil_fertility_profile(40.0, 70.0)
            finally:
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
