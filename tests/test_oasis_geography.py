import unittest

from scripts.validate_oasis_geography import validate
from uzpac.domain.oasis_context import OasisContextError, build_oasis_context


class OasisGeographyTests(unittest.TestCase):
    def setUp(self):
        self.background_contract = {"dimensions": [{"variables": ["elevation_mean_m"]}]}
        self.registry = {
            "scope": {"country_code": "UZ"},
            "geometry_record_contract": {"required_fields": ["source_map_id", "review_status"]},
            "regions": [{
                "id": "test_oasis",
                "geometry_status": "coarse_candidate_screening_only",
                "geometry": None,
                "hydro_systems": ["test river"],
                "geographic_parameters": {
                    "elevation_m": {"status": "not_yet_measured"},
                    "relief": {"status": "requires_dem_analysis"},
                    "climate_zone": {"status": "requires_period_specific_analysis"},
                    "soil": {"status": "requires_spatial_dataset_and_field_validation"},
                    "vegetation": {"status": "requires_palaeobotanical_and_landcover_evidence"},
                },
            }],
            "background_model_contract": {
                "dimensions": [{"id": name} for name in (
                    "elevation_relief", "hydrology", "continentality_aridity",
                    "soil_properties", "vegetation_landcover", "human_water_management",
                )],
                "injection_policy": {
                    "default_role": "contextual_covariates_and_stratification",
                    "forbidden_default_role": "direct_proxy_adjustment_or_unvalidated_climate_correction",
                    "missing_value_policy": "unknown_not_zero",
                    "coefficient_policy": "No regional correction coefficients until independent validation.",
                },
            },
        }
        self.radar = {
            "search_topics": [str(i) for i in range(12)],
            "providers": [{"id": "crossref", "enabled": True}, {"id": "openalex", "enabled": True}, {"id": "datacite", "enabled": True}],
            "promotion_policy": "Only human-reviewed sources may be promoted.",
        }

    def test_registry_passes(self):
        self.assertEqual(validate(self.registry, self.radar), [])

    def test_unreviewed_geometry_rejected(self):
        self.registry["regions"][0]["geometry"] = {"type": "Polygon", "coordinates": []}
        self.assertTrue(any("geometry cannot be populated" in e for e in validate(self.registry, self.radar)))

    def test_confirmed_membership_requires_citation(self):
        region = {"id": "test_oasis"}
        with self.assertRaises(OasisContextError):
            build_oasis_context(
                region, membership_status="confirmed_with_citation",
                membership_evidence_id=None, period={"start": 500, "end": 800, "date_convention": "CE"},
            )

    def test_candidate_context_never_injected(self):
        result = build_oasis_context(
            {"id": "test_oasis"}, membership_status="candidate",
            membership_evidence_id=None,
            period={"start": 500, "end": 800, "date_convention": "CE"},
            background_contract=self.background_contract,
            feature_values={"elevation_mean_m": 500},
        )
        self.assertEqual(result["feature_values"], {})
        self.assertEqual(result["model_role"], "candidate_context_only_not_injected")
        self.assertFalse(result["proxy_adjustment_applied"])

    def test_confirmed_context_is_descriptive_only(self):
        result = build_oasis_context(
            {"id": "test_oasis"}, membership_status="confirmed_with_citation",
            membership_evidence_id="SRC-001",
            period={"start": 500, "end": 800, "date_convention": "CE"},
            background_contract=self.background_contract,
            feature_values={"elevation_mean_m": 500},
            feature_sources={"elevation_mean_m": ["DEM-001"]},
            feature_evidence_classes={"elevation_mean_m": "DEM_DERIVED"},
            feature_uncertainty={"elevation_mean_m": {"std_m": 12}},
        )
        self.assertEqual(result["feature_values"]["elevation_mean_m"], 500)
        self.assertIsNone(result["regional_correction_coefficients"])
        self.assertFalse(result["proxy_adjustment_applied"])

    def test_invalid_period_rejected(self):
        with self.assertRaises(OasisContextError):
            build_oasis_context(
                {"id": "test_oasis"}, membership_status="candidate",
                membership_evidence_id=None,
                period={"start": 900, "end": 500, "date_convention": "CE"},
            )


if __name__ == "__main__":
    unittest.main()
