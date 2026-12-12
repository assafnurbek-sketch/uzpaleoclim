import math
import unittest
from datetime import date

from uzpac.science.fao56 import (
    atmospheric_pressure_kpa,
    calculate_fao56_eto,
    extraterrestrial_radiation_mj_m2_day,
    saturation_vapour_pressure_kpa,
    wind_speed_at_2m,
)


class FAO56Tests(unittest.TestCase):
    def test_saturation_vapour_pressure_reference_value(self):
        self.assertAlmostEqual(saturation_vapour_pressure_kpa(20.0), 2.338, places=2)

    def test_pressure_decreases_with_elevation(self):
        self.assertGreater(atmospheric_pressure_kpa(0), atmospheric_pressure_kpa(2000))

    def test_wind_height_conversion(self):
        self.assertAlmostEqual(wind_speed_at_2m(2.0, 2.0), 2.0)
        self.assertLess(wind_speed_at_2m(2.0, 10.0), 2.0)

    def test_extraterrestrial_radiation_is_nonnegative(self):
        self.assertGreaterEqual(extraterrestrial_radiation_mj_m2_day(40.0, 172), 0.0)

    def test_daily_eto_is_finite_and_nonnegative(self):
        result = calculate_fao56_eto(
            day=date(2020, 7, 15),
            latitude_deg=40.88,
            elevation_m=500,
            tmin_c=20,
            tmax_c=35,
            relative_humidity_mean_pct=45,
            wind_speed_m_s=2.5,
            wind_measurement_height_m=10,
            solar_radiation_mj_m2_day=24,
        )
        self.assertTrue(math.isfinite(result.eto_mm_day))
        self.assertGreaterEqual(result.eto_mm_day, 0)
        self.assertAlmostEqual(result.wind_speed_2m_m_s, wind_speed_at_2m(2.5, 10))

    def test_missing_or_dimensionally_invalid_inputs_fail_closed(self):
        common = dict(
            day=date(2020, 7, 15), latitude_deg=40, elevation_m=500,
            tmin_c=20, tmax_c=35, relative_humidity_mean_pct=45,
            wind_speed_m_s=2.5, wind_measurement_height_m=10,
            solar_radiation_mj_m2_day=24,
        )
        with self.assertRaises(ValueError):
            calculate_fao56_eto(**{**common, "tmax_c": 10})
        with self.assertRaises(ValueError):
            calculate_fao56_eto(**{**common, "solar_radiation_mj_m2_day": -1})
        with self.assertRaises(ValueError):
            calculate_fao56_eto(**{**common, "relative_humidity_mean_pct": 120})


if __name__ == "__main__":
    unittest.main()
