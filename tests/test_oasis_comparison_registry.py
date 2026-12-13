import unittest

from scripts.validate_oasis_comparison_registry import validate_registry


class OasisComparisonRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = {
            "comparison_units": [
                {"id": "fergana_valley", "current_region_geometry_status": "coarse_candidate_screening_only", "confirmed_polygon": None},
                {"id": "tashkent_oasis", "current_region_geometry_status": "coarse_candidate_screening_only", "confirmed_polygon": None},
            ],
            "evidence_groups": [{"id": name} for name in (
                "historical_geography", "gis_geometry", "site_membership",
                "climate_hydrology_soil", "proxy_and_chronology", "common_time_window",
            )],
            "decision_gates": {
                "oasis_ranking": "BLOCKED",
                "climate_superiority_claim": "BLOCKED",
                "historical_border_claim": "BLOCKED",
                "site_region_assignment": "BLOCKED_UNLESS_CITED",
            },
        }
        self.regions = {"regions": [
            {"id": "fergana_valley", "geometry_status": "coarse_candidate_screening_only"},
            {"id": "tashkent_oasis", "geometry_status": "coarse_candidate_screening_only"},
        ]}
        self.sites = [{"site_id": "uzpac_site_001", "region_id": None}]

    def test_candidate_only_registry_passes(self):
        self.assertEqual(validate_registry(self.registry, self.regions, self.sites), [])

    def test_unreviewed_polygon_is_rejected(self):
        self.registry["comparison_units"][0]["confirmed_polygon"] = {"type": "Polygon"}
        self.assertTrue(any("confirmed_polygon" in error for error in validate_registry(self.registry, self.regions, self.sites)))

    def test_ranking_gate_cannot_be_opened(self):
        self.registry["decision_gates"]["oasis_ranking"] = "ALLOWED"
        self.assertTrue(any("oasis_ranking" in error for error in validate_registry(self.registry, self.regions, self.sites)))

    def test_uncited_confirmed_site_membership_is_rejected(self):
        self.sites[0]["region_id"] = "fergana_valley"
        self.sites[0]["classification_source"] = {"reference": ""}
        self.assertTrue(any("lacks a source reference" in error for error in validate_registry(self.registry, self.regions, self.sites)))


if __name__ == "__main__":
    unittest.main()
