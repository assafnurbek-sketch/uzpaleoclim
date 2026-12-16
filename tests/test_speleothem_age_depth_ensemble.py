import unittest
from pathlib import Path

from scripts.build_speleothem_proxy_evidence import build_proxy_records

from uzpac.science.chronology_evidence import DatedHorizon
from uzpac.science.speleothem_age_depth_ensemble import (
    METHOD,
    build_age_depth_ensemble,
)


class SpeleothemAgeDepthEnsembleTests(unittest.TestCase):
    def setUp(self):
        self.horizons = [
            DatedHorizon(0.0, 100.0, 20.0, "A", 1),
            DatedHorizon(10.0, 200.0, 20.0, "B", 2),
            DatedHorizon(20.0, 300.0, 20.0, "C", 3),
        ]

    def test_returns_reproducible_median_and_95_percent_interval(self):
        first = build_age_depth_ensemble(
            self.horizons, [0.0, 5.0, 10.0, 15.0, 20.0], draws=1000, seed=7
        )
        second = build_age_depth_ensemble(
            self.horizons, [0.0, 5.0, 10.0, 15.0, 20.0], draws=1000, seed=7
        )
        self.assertEqual(first, second)
        middle = first[5.0]
        self.assertEqual(middle["status"], "ENSEMBLE_ESTIMATED")
        self.assertEqual(middle["method"], METHOD)
        self.assertEqual(middle["posterior_draw_count"], 1000)
        self.assertAlmostEqual(middle["age_median_calBP"], 150.0, delta=1.0)
        self.assertLess(middle["age_95ci_lower_calBP"], middle["age_median_calBP"])
        self.assertGreater(middle["age_95ci_upper_calBP"], middle["age_median_calBP"])

    def test_does_not_interpolate_across_hiatus_or_at_boundary(self):
        result = build_age_depth_ensemble(
            self.horizons, [5.0, 12.0, 15.0], [12.0], draws=100, seed=8
        )
        self.assertEqual(result[5.0]["status"], "ENSEMBLE_ESTIMATED")
        self.assertEqual(result[12.0]["status"], "AT_HIATUS_BOUNDARY")
        self.assertEqual(result[15.0]["status"], "OUTSIDE_DATED_RANGE_OR_HIATUS_GAP")

    def test_does_not_extrapolate_outside_dated_horizons(self):
        result = build_age_depth_ensemble(
            self.horizons, [-1.0, 21.0], draws=100, seed=9
        )
        self.assertEqual(result[-1.0]["status"], "OUTSIDE_DATED_RANGE_OR_HIATUS_GAP")
        self.assertEqual(result[21.0]["status"], "OUTSIDE_DATED_RANGE_OR_HIATUS_GAP")

    def test_rejects_non_monotonic_median_chronology(self):
        invalid = [
            DatedHorizon(0.0, 100.0, 10.0, "A", 1),
            DatedHorizon(10.0, 90.0, 10.0, "B", 2),
        ]
        with self.assertRaises(ValueError):
            build_age_depth_ensemble(invalid, [5.0], draws=100)

    def test_rejects_duplicate_horizon_depths(self):
        invalid = self.horizons + [DatedHorizon(10.0, 205.0, 10.0, "D", 4)]
        with self.assertRaises(ValueError):
            build_age_depth_ensemble(invalid, [5.0], draws=100)

    def test_ton_cores_receive_ensemble_intervals_in_proxy_product(self):
        root = Path(__file__).resolve().parents[1]
        records, manifest = build_proxy_records(root)
        for core_id in ("TON-1", "TON-2"):
            core_rows = [
                row for row in records
                if row["core_id"] == core_id
                and row["proxy_id"] == "SPELEOTHEM_DELTA18O"
            ]
            estimated = [
                row for row in core_rows
                if row["age_depth_ensemble_status"] == "ENSEMBLE_ESTIMATED"
            ]
            self.assertTrue(estimated, core_id)
            self.assertTrue(all(row["age_depth_ensemble_draw_count"] == 4000 for row in estimated))
            self.assertTrue(all(
                row["age_depth_ensemble_95ci_lower_calBP"]
                <= row["age_depth_ensemble_median_calBP"]
                <= row["age_depth_ensemble_95ci_upper_calBP"]
                for row in estimated
            ))
        self.assertIn("cross-depth analytical covariance", " ".join(manifest["limitations"]))


if __name__ == "__main__":
    unittest.main()
