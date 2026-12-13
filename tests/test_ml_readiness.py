import unittest

from uzpac.science.ml_readiness import assess_ml_training_readiness


def metadata(**overrides):
    result = {
        "source_id": "TEST-SOURCE-001",
        "unit": "degC",
        "spatial_support": "single grid cell",
        "temporal_support": "annual",
        "provenance_status": "VERIFIED",
        "calibration_status": "ELIGIBLE_FOR_EXPLORATORY_MODELING",
    }
    result.update(overrides)
    return result


class MLReadinessTests(unittest.TestCase):
    def setUp(self):
        self.years = list(range(1950, 2010))
        self.target = [float(year % 13) for year in self.years]
        self.features = [
            {
                "id": "tree_ring_index",
                **metadata(unit="dimensionless", source_id="TREE-RING-REF-01"),
                "values": [float((year % 7) - 3) for year in self.years],
            },
            {
                "id": "annual_precipitation",
                **metadata(unit="mm/year", source_id="ERA5-REANALYSIS-01"),
                "values": [float(200 + year % 17) for year in self.years],
            },
        ]

    def assess(self, **overrides):
        arguments = {
            "years": self.years,
            "target_values": self.target,
            "target_metadata": metadata(),
            "features": self.features,
        }
        arguments.update(overrides)
        return assess_ml_training_readiness(**arguments)

    def test_verified_complete_data_gets_exploratory_readiness_only(self):
        result = self.assess()
        self.assertEqual(result["status"], "READY_FOR_EXPLORATORY_VALIDATION")
        self.assertGreaterEqual(result["fold_count"], 3)
        self.assertFalse(result["execution_allowed"])
        self.assertFalse(result["scientific_approval"])
        for fold in result["folds"]:
            self.assertLess(fold["train_end"], fold["test_start"])
            self.assertGreaterEqual(
                fold["test_start"] - fold["train_end"],
                fold["embargo_years"] + 1,
            )

    def test_unverified_feature_provenance_blocks_readiness(self):
        features = [dict(self.features[0], provenance_status="UNKNOWN")]
        result = self.assess(features=features)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertTrue(any("provenance_status must be VERIFIED" in item for item in result["blockers"]))

    def test_missing_or_nonfinite_feature_values_are_not_imputed(self):
        features = [dict(self.features[0], values=self.features[0]["values"][:-1] + [float("nan")])]
        result = self.assess(features=features)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertTrue(any("no imputation is allowed" in item for item in result["blockers"]))

    def test_year_gaps_block_annual_training(self):
        years = self.years[:20] + [year + 1 for year in self.years[20:]]
        result = self.assess(years=years)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertTrue(any("consecutive" in item for item in result["blockers"]))

    def test_duplicate_feature_ids_block_readiness(self):
        features = [self.features[0], dict(self.features[1], id=self.features[0]["id"])]
        result = self.assess(features=features)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertTrue(any("duplicate feature id" in item for item in result["blockers"]))

    def test_insufficient_temporal_coverage_blocks_blocked_cv(self):
        years = list(range(2000, 2020))
        result = self.assess(
            years=years,
            target_values=[1.0] * len(years),
            features=[dict(self.features[0], values=[1.0] * len(years))],
        )
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["fold_count"], 0)

    def test_scientific_eligibility_is_not_inferred_from_exploratory_status(self):
        result = self.assess()
        self.assertEqual(
            result["claim_level"],
            "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED",
        )
        self.assertFalse(result["scientific_approval"])

    def test_invalid_fold_configuration_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "min_train_years must be"):
            self.assess(min_train_years=10)


if __name__ == "__main__":
    unittest.main()
