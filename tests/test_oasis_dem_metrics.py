import hashlib
import json
import unittest

from scripts.metrics_oasis_dem import validate_review


class OasisDemMetricGateTests(unittest.TestCase):
    def setUp(self):
        self.geometry = {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
        }
        self.metadata = {
            "region_id": "test_oasis",
            "geometry": self.geometry,
            "crs": "EPSG:32642",
            "source_map_id": "MAP-001",
            "map_scale": "1:50000",
            "georeferencing_control_points": [{"id": "cp1", "x": 1, "y": 2}],
            "digitisation_method": "manual",
            "digitised_by": "researcher",
            "reviewer": "reviewer",
            "licence": "CC-BY-4.0",
            "source_reference": "https://example.org/map",
            "valid_period_start": 700,
            "valid_period_end": 900,
            "review_status": "reviewed_period_specific",
            "georeferencing_rmse": 12.5,
            "positional_uncertainty_m": 30,
            "geometry_sha256": hashlib.sha256(
                json.dumps(self.geometry, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
        }

    def test_reviewed_geometry_passes_gate(self):
        validate_review(self.metadata, self.geometry)

    def test_candidate_geometry_is_blocked(self):
        self.metadata["review_status"] = "source_derived_under_review"
        with self.assertRaisesRegex(ValueError, "not reviewed_period_specific"):
            validate_review(self.metadata, self.geometry)

    def test_geometry_checksum_mismatch_is_blocked(self):
        self.metadata["geometry_sha256"] = "wrong"
        with self.assertRaisesRegex(ValueError, "checksum"):
            validate_review(self.metadata, self.geometry)

    def test_missing_provenance_is_blocked(self):
        del self.metadata["source_map_id"]
        with self.assertRaisesRegex(ValueError, "source_map_id"):
            validate_review(self.metadata, self.geometry)

    def test_reversed_period_is_blocked(self):
        self.metadata["valid_period_start"] = 1000
        with self.assertRaisesRegex(ValueError, "reversed"):
            validate_review(self.metadata, self.geometry)


if __name__ == "__main__":
    unittest.main()
