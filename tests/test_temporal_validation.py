import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from uzpac.science.temporal_validation import is_daily_time_axis
import paleo_master_cli


class DailyTimeAxisTests(unittest.TestCase):
    def test_master_annual_loader_exports_daily_axis_validator(self):
        self.assertIs(paleo_master_cli.is_daily_time_axis, is_daily_time_axis)

    def test_accepts_consecutive_daily_dates(self):
        self.assertTrue(is_daily_time_axis(["2020-01-01", "2020-01-02", "2020-01-03"]))

    def test_rejects_monthly_midmonth_dates(self):
        self.assertFalse(is_daily_time_axis(["2020-01-15", "2020-02-15", "2020-03-15"]))

    def test_rejects_duplicate_or_gapped_dates(self):
        self.assertFalse(is_daily_time_axis(["2020-01-01", "2020-01-01", "2020-01-02"]))
        self.assertFalse(is_daily_time_axis(["2020-01-01", "2020-01-03"]))

    def test_rejects_missing_or_malformed_axis(self):
        self.assertFalse(is_daily_time_axis([]))
        self.assertFalse(is_daily_time_axis(["not-a-date", "2020-01-02"]))


class MLAnnualCacheGateTests(unittest.TestCase):
    def test_existing_annual_cache_still_passes_through_provenance_gate(self):
        import ml_paleo_ensemble

        with tempfile.TemporaryDirectory() as temp_dir:
            previous_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                data_dir = Path("data")
                data_dir.mkdir()
                cache = data_dir / "era5_master_40.75_72.72.csv"
                cache.write_text(
                    "year,temp_C,feels_C,precip_mm,et0_mm\n2000,12.0,11.0,500,700\n",
                    encoding="utf-8",
                )
                with patch.object(ml_paleo_ensemble, "get_era5_full") as gate:
                    result = ml_paleo_ensemble.load_yearly_era5(40.75, 72.72)
                gate.assert_called_once_with(40.75, 72.72)
                self.assertEqual(result[2000]["t"], 12.0)
            finally:
                os.chdir(previous_cwd)


if __name__ == "__main__":
    unittest.main()
