import unittest

from scripts.georeference_historical_map import validate_control_points


class HistoricalMapGeoreferencingTests(unittest.TestCase):
    def setUp(self):
        self.metadata = {
            "source_map_id": "MAP-TEST",
            "map_date": "1914",
            "map_scale": "1:500000",
            "target_crs": "EPSG:32642",
            "target_crs_units": "metre",
            "licence": "research-use-pending",
            "map_sheet_or_plate": "sheet 1",
            "gcps": [
                {"pixel": 0, "line": 0, "x": 500000, "y": 4500000},
                {"pixel": 1000, "line": 0, "x": 510000, "y": 4500000},
                {"pixel": 0, "line": 1000, "x": 500000, "y": 4490000},
            ],
            "check_points": [
                {"pixel": 500, "line": 500, "x": 505000, "y": 4495000},
                {"pixel": 750, "line": 250, "x": 507500, "y": 4497500},
            ],
        }

    def test_control_points_pass_structure_gate(self):
        gcps, checks = validate_control_points(self.metadata)
        self.assertEqual(len(gcps), 3)
        self.assertEqual(len(checks), 2)

    def test_non_metric_target_crs_is_blocked(self):
        self.metadata["target_crs_units"] = "degree"
        with self.assertRaisesRegex(ValueError, "projected metre units"):
            validate_control_points(self.metadata)

    def test_missing_independent_check_points_are_blocked(self):
        self.metadata["check_points"] = []
        with self.assertRaisesRegex(ValueError, "check_points"):
            validate_control_points(self.metadata)

    def test_reused_gcp_as_check_point_is_blocked(self):
        self.metadata["check_points"][0] = self.metadata["gcps"][0]
        with self.assertRaisesRegex(ValueError, "must not be reused"):
            validate_control_points(self.metadata)

    def test_collinear_check_is_deferred_to_affine_fit(self):
        # Structure validation is separate from the affine rank test.
        self.metadata["gcps"][2] = {"pixel": 2000, "line": 0, "x": 520000, "y": 4500000}
        gcps, _ = validate_control_points(self.metadata)
        self.assertEqual(len(gcps), 3)


if __name__ == "__main__":
    unittest.main()
