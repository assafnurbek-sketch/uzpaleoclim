import unittest
from datetime import date

from uzpac.science.crop_water_balance import daily_crop_water_balance_step


class CropWaterBalanceTests(unittest.TestCase):
    def setUp(self):
        self.base = dict(
            day=date(2020, 7, 1),
            et0_mm_day=5.0,
            crop_coefficient_kc=1.0,
            precipitation_mm_day=0.0,
            runoff_mm_day=0.0,
            irrigation_mm_day=0.0,
            capillary_rise_mm_day=0.0,
            theta_field_capacity_m3_m3=0.30,
            theta_wilting_point_m3_m3=0.10,
            root_depth_m=0.60,
            depletion_fraction_p=0.50,
            previous_depletion_mm=30.0,
        )

    def test_taw_raw_and_unstressed_crop_et(self):
        result = daily_crop_water_balance_step(**self.base)
        self.assertAlmostEqual(result.total_available_water_mm, 120.0)
        self.assertAlmostEqual(result.readily_available_water_mm, 60.0)
        self.assertAlmostEqual(result.crop_et_potential_mm, 5.0)
        self.assertAlmostEqual(result.crop_et_actual_mm, 5.0)
        self.assertAlmostEqual(result.end_depletion_mm, 35.0)

    def test_excess_rain_is_deep_percolation(self):
        result = daily_crop_water_balance_step(**{
            **self.base,
            "precipitation_mm_day": 50.0,
            "previous_depletion_mm": 10.0,
            "et0_mm_day": 0.0,
        })
        self.assertAlmostEqual(result.deep_percolation_mm, 40.0)
        self.assertAlmostEqual(result.depletion_before_et_mm, 0.0)

    def test_water_stress_reduces_actual_et(self):
        result = daily_crop_water_balance_step(**{
            **self.base,
            "previous_depletion_mm": 100.0,
            "et0_mm_day": 10.0,
        })
        self.assertLess(result.stress_coefficient_ks, 1.0)
        self.assertLess(result.crop_et_actual_mm, result.crop_et_potential_mm)
        self.assertGreater(result.unmet_crop_et_mm, 0.0)

    def test_missing_or_invalid_soil_parameters_fail_closed(self):
        with self.assertRaises(ValueError):
            daily_crop_water_balance_step(**{**self.base, "root_depth_m": 0.0})
        with self.assertRaises(ValueError):
            daily_crop_water_balance_step(**{**self.base, "theta_field_capacity_m3_m3": 0.05})
        with self.assertRaises(ValueError):
            daily_crop_water_balance_step(**{**self.base, "runoff_mm_day": 1.0})


if __name__ == "__main__":
    unittest.main()
