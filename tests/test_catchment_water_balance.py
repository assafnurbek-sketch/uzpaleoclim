import unittest

from uzpac.science.catchment_water_balance import (
    calculate_catchment_water_balance,
    runoff_depth_to_discharge_m3_s,
)


class CatchmentWaterBalanceTests(unittest.TestCase):
    def test_runoff_depth_to_discharge_units(self):
        # 1 mm/day over 1 km2 is 1000 m3/day.
        self.assertAlmostEqual(runoff_depth_to_discharge_m3_s(1.0, 1.0), 1000 / 86400)

    def test_water_balance_includes_snow_glacier_storage_and_abstractions(self):
        result = calculate_catchment_water_balance(
            precipitation_mm_day=4.0,
            snowmelt_mm_day=1.0,
            glacier_melt_mm_day=0.5,
            groundwater_inflow_mm_day=0.2,
            return_flow_mm_day=0.1,
            interbasin_import_mm_day=0.0,
            groundwater_outflow_mm_day=0.0,
            actual_et_mm_day=2.0,
            storage_change_mm_day=0.3,
            abstraction_mm_day=0.5,
            interbasin_export_mm_day=0.0,
            catchment_area_km2=1000.0,
        )
        self.assertAlmostEqual(result.runoff_depth_mm_day, 3.0)
        self.assertAlmostEqual(result.discharge_m3_s, 34.7222222222, places=6)

    def test_independent_runoff_must_close_balance(self):
        common = dict(
            precipitation_mm_day=10.0, snowmelt_mm_day=0.0,
            glacier_melt_mm_day=0.0, groundwater_inflow_mm_day=0.0,
            return_flow_mm_day=0.0, interbasin_import_mm_day=0.0,
            groundwater_outflow_mm_day=0.0,
            actual_et_mm_day=4.0, storage_change_mm_day=1.0,
            abstraction_mm_day=1.0, interbasin_export_mm_day=0.0,
            catchment_area_km2=100.0,
        )
        calculate_catchment_water_balance(**common, runoff_mm_day=4.0, closure_tolerance_mm_day=0.1)
        with self.assertRaisesRegex(ValueError, "closure tolerance"):
            calculate_catchment_water_balance(**common, runoff_mm_day=4.0)
        with self.assertRaisesRegex(ValueError, "does not close"):
            calculate_catchment_water_balance(**common, runoff_mm_day=5.0, closure_tolerance_mm_day=0.1)

    def test_negative_residual_and_invalid_area_fail_closed(self):
        common = dict(
            precipitation_mm_day=1.0, snowmelt_mm_day=0.0,
            glacier_melt_mm_day=0.0, groundwater_inflow_mm_day=0.0,
            return_flow_mm_day=0.0, interbasin_import_mm_day=0.0,
            groundwater_outflow_mm_day=0.0,
            actual_et_mm_day=2.0, storage_change_mm_day=0.0,
            abstraction_mm_day=0.0, interbasin_export_mm_day=0.0,
            catchment_area_km2=100.0,
        )
        with self.assertRaisesRegex(ValueError, "negative"):
            calculate_catchment_water_balance(**common)
        with self.assertRaises(ValueError):
            runoff_depth_to_discharge_m3_s(1.0, 0.0)


if __name__ == "__main__":
    unittest.main()
