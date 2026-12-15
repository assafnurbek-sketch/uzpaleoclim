from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from scripts.run_talisman_f11_copra2 import (
    ROOT,
    compress_proxy_ensemble,
    load_inputs,
    read_age_model_ensemble,
    write_input_files,
)


class TalismanF11Copra2InputTests(unittest.TestCase):
    def test_published_inputs_are_complete_and_in_range(self):
        horizons, proxy, out_of_range = load_inputs(ROOT)
        self.assertEqual(len(horizons), 33)
        self.assertEqual(len(proxy), 1926)
        self.assertEqual(out_of_range, 75)
        self.assertEqual(len({item.depth_mm for item in proxy}), len(proxy))
        self.assertEqual(
            sum(
                any(abs(item.depth_mm - horizon.depth_mm) <= 1e-8 for item in proxy)
                for horizon in horizons
            ),
            33,
        )

    def test_reported_2sigma_conversion_is_explicit(self):
        horizons, proxy, _ = load_inputs(ROOT)
        with tempfile.TemporaryDirectory() as temporary:
            normal_path, _ = write_input_files(
                Path(temporary) / "normal", horizons, proxy, sigma_divisor=2.0
            )
            conservative_path, _ = write_input_files(
                Path(temporary) / "wide", horizons, proxy, sigma_divisor=1.0
            )
            with normal_path.open(newline="", encoding="utf-8") as stream:
                normal_rows = list(csv.DictReader(stream))
            with conservative_path.open(newline="", encoding="utf-8") as stream:
                conservative_rows = list(csv.DictReader(stream))
        self.assertAlmostEqual(
            float(normal_rows[0]["age_error_1sigma_years"]) * 2.0,
            float(conservative_rows[0]["age_error_1sigma_years"]),
        )

    def test_proxy_ensemble_is_compressed_without_losing_realizations(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "proxy_ensemble.csv"
            path.write_text(
                "age_calBP,proxy_1,proxy_2,proxy_3\n"
                "100,1.0,1.1,nan\n"
                "104,1.2,nan,1.1\n",
                encoding="utf-8",
            )
            output_name, row_count, missing_count, finite_fraction = compress_proxy_ensemble(path, 3)
            output_path = Path(temporary) / output_name
            self.assertFalse(path.exists())
            self.assertEqual(row_count, 2)
            self.assertEqual(missing_count, 2)
            self.assertAlmostEqual(finite_fraction, 4 / 6)
            import numpy as np

            with np.load(output_path) as data:
                self.assertEqual(data["age_cal_bp"].tolist(), [100.0, 104.0])
                self.assertEqual(data["proxy_draws"].shape, (2, 3))
                self.assertTrue(np.isnan(data["proxy_draws"][0, 2]))
                self.assertTrue(np.isnan(data["proxy_draws"][1, 1]))

    def test_copra2_ensemble_reader_preserves_all_realizations(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "ensemble.csv"
            path.write_text(
                "depth_mm,proxy,age_1,age_2,age_3\n"
                "1,0.5,100,101,99\n"
                "2,0.6,110,111,109\n",
                encoding="utf-8",
            )
            depths, proxy, ages = read_age_model_ensemble(path, 3)
        self.assertEqual(depths.tolist(), [1.0, 2.0])
        self.assertEqual(proxy.tolist(), [0.5, 0.6])
        self.assertEqual(ages.shape, (2, 3))
        self.assertEqual(ages[0].tolist(), [100.0, 101.0, 99.0])


if __name__ == "__main__":
    unittest.main()
