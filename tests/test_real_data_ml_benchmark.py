import csv
import tempfile
import unittest
from pathlib import Path

from scripts.run_real_data_ml_benchmark import (
    contiguous_pairs,
    load_site_target_series,
)


class RealDataMLBenchmarkInputTests(unittest.TestCase):
    def write_csv(self, rows):
        handle = tempfile.NamedTemporaryFile("w", newline="", encoding="utf-8", delete=False)
        self.addCleanup(Path(handle.name).unlink, missing_ok=True)
        columns = [
            "proxy_id", "year_CE", "proxy_value", "climate_grid_latitude",
            "climate_grid_longitude", "era5_temperature_jja_c",
            "era5_temperature_may_sep_c", "era5_precipitation_jja_mm",
            "era5_precipitation_may_sep_mm",
        ]
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
        handle.close()
        return Path(handle.name)

    def row(self, year, value="1.0", target="10.0"):
        return {
            "proxy_id": "KYRG_TEST",
            "year_CE": str(year),
            "proxy_value": value,
            "climate_grid_latitude": "40.25",
            "climate_grid_longitude": "72.5",
            "era5_temperature_jja_c": target,
            "era5_temperature_may_sep_c": "",
            "era5_precipitation_jja_mm": "",
            "era5_precipitation_may_sep_mm": "",
        }

    def test_exact_annual_pairs_are_loaded_without_filling_missing_years(self):
        path = self.write_csv([self.row(year) for year in range(1959, 1995)])
        groups = load_site_target_series(path)
        pairs = contiguous_pairs(groups[("KYRG_TEST", "era5_temperature_jja_c")])
        self.assertIsNotNone(pairs)
        self.assertEqual(pairs[0][0][0], 1959)
        self.assertEqual(pairs[0][-1], 1994)

    def test_year_gap_blocks_series_instead_of_imputation(self):
        path = self.write_csv([self.row(year) for year in list(range(1959, 1975)) + list(range(1976, 1996))])
        groups = load_site_target_series(path)
        self.assertIsNone(contiguous_pairs(groups[("KYRG_TEST", "era5_temperature_jja_c")]))

    def test_missing_target_cell_is_not_replaced(self):
        path = self.write_csv([self.row(year, target="" if year == 1970 else "10.0") for year in range(1959, 1994)])
        groups = load_site_target_series(path)
        years = sorted(groups[("KYRG_TEST", "era5_temperature_jja_c")])
        self.assertNotIn(1970, years)

    def test_duplicate_site_year_target_is_rejected(self):
        path = self.write_csv([self.row(year) for year in range(1959, 1994)] + [self.row(1960)])
        with self.assertRaisesRegex(ValueError, "Duplicate year"):
            load_site_target_series(path)


if __name__ == "__main__":
    unittest.main()
