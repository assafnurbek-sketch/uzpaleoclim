import tempfile
import unittest
from pathlib import Path

from uzpac.science.solar_tsi import load_solar_tsi_records


class SolarTSISourcePreservationTests(unittest.TestCase):
    def test_uses_named_sixth_tsi_column_and_preserves_22_year_rows(self):
        content = "age_calBP 1.PC 1.PCErr Phi PhiErr TSI TSIErr\n-27 1 0.03 617 63 0.31 0.53\n-5 1 0.03 611 56 0.30 0.52\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tsi.txt"
            path.write_text(content, encoding="utf-8")
            rows = load_solar_tsi_records(path)
        self.assertEqual(len(rows), 2)
        self.assertAlmostEqual(rows[0]["tsi_difference_from_pmod_1986_minimum_w_m2"], 0.31)
        self.assertEqual(rows[0]["bp_reference_year"], 1950)
        self.assertEqual(rows[0]["year_CE"], 1977)
        self.assertEqual(rows[0]["temporal_average_years"], 22)
        self.assertEqual(rows[0]["reference_tsi_w_m2"], 1365.57)
        self.assertNotIn("annual_mean", rows[0])
        self.assertNotIn("absolute_tsi_w_m2", rows[0])

    def test_repository_noaa_file_preserves_all_22_year_source_rows(self):
        repo_root = Path(__file__).resolve().parents[1]
        source = repo_root / "data" / "external_sources" / "solar_tsi_steinhilber2012-noaa.txt"
        rows = load_solar_tsi_records(source)
        self.assertGreater(len(rows), 100)
        self.assertEqual(rows[0]["age_calBP"], -27.0)
        self.assertEqual(rows[0]["year_CE"], 1977.0)
        self.assertEqual(rows[0]["temporal_average_years"], 22)
        self.assertTrue(all(row["bp_reference_year"] == 1950 for row in rows))
        self.assertTrue(all("tsi_difference_from_pmod_1986_minimum_w_m2" in row for row in rows))
        self.assertTrue(all("absolute_tsi_w_m2" not in row for row in rows))

    def test_rejects_wrong_column_order_that_would_select_pc(self):
        content = "age_calBP TSI 1.PC 1.PCErr Phi PhiErr TSIErr\n-27 0.31 1 0.03 617 63 0.53\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tsi.txt"
            path.write_text(content, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "sixth column TSI"):
                load_solar_tsi_records(path)


if __name__ == "__main__":
    unittest.main()
