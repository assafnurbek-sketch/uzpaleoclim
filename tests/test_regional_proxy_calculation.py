import unittest

from uzpac.science.regional_proxy_calculation import build_regional_proxy_calculation


class RegionalProxyCalculationTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            {
                "site_id": "KESANG", "core_id": "KS06A-H",
                "proxy_id": "SPELEOTHEM_DELTA18O", "age_calBP": 1000,
                "measurement_value": -10.0, "measurement_unit": "per mil VPDB",
                "age_uncertainty_status": "SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH",
                "age_uncertainty_2sigma_years": 40,
            },
            {
                "site_id": "KESANG", "core_id": "KS06A-H",
                "proxy_id": "SPELEOTHEM_DELTA18O", "age_calBP": 900,
                "measurement_value": -12.0, "measurement_unit": "per mil VPDB",
                "age_uncertainty_status": "NO_CHRONOLOGY_HORIZONS",
                "age_uncertainty_2sigma_years": None,
            },
            {
                "site_id": "TONNELNAYA", "core_id": "TON-1",
                "proxy_id": "SPELEOTHEM_DELTA18O", "age_calBP": 800,
                "measurement_value": -6.0, "measurement_unit": "per mil VPDB",
                "age_uncertainty_status": "NO_CHRONOLOGY_HORIZONS",
            },
            {
                "site_id": "KESANG", "core_id": "KS06A-H",
                "proxy_id": "SPELEOTHEM_DELTA18O", "age_calBP": 5000,
                "measurement_value": -99.0, "measurement_unit": "per mil VPDB",
            },
        ]

    def test_calculates_selected_period_anomalies_per_independent_series(self):
        result = build_regional_proxy_calculation(
            "fergana_valley", 900, 1100, self.records, [], {"fergana_valley"}
        )
        self.assertEqual(result["counts"]["source_observations_in_period"], 3)
        self.assertEqual(result["counts"]["independent_series_in_period"], 2)
        kesang = next(
            item for item in result["unassigned_comparison_series"]
            if item["site_id"] == "KESANG"
        )
        self.assertEqual(kesang["n"], 2)
        self.assertAlmostEqual(kesang["mean"], -11.0)
        self.assertEqual(
            [row["anomaly_from_selected_period_mean"] for row in kesang["records"]],
            [1.0, -1.0],
        )
        self.assertEqual(kesang["records"][0]["age_uncertainty_2sigma_years"], 40)
        self.assertEqual(result["regional_series"], [])
        self.assertEqual(
            result["status"],
            "PROXY_SERIES_CALCULATED_BUT_REGIONAL_ASSIGNMENT_UNRESOLVED",
        )
        self.assertIsNone(result["temperature_precipitation"]["temperature_c"])
        self.assertIsNone(result["temperature_precipitation"]["precipitation_mm"])

    def test_only_confirmed_region_assignments_enter_regional_series(self):
        assignments = [
            {
                "region_id": "fergana_valley", "site_id": "KESANG",
                "core_id": "KS06A-H", "proxy_id": "SPELEOTHEM_DELTA18O",
                "status": "CONFIRMED",
            },
            {
                "region_id": "fergana_valley", "site_id": "TONNELNAYA",
                "core_id": "TON-1", "proxy_id": "SPELEOTHEM_DELTA18O",
                "status": "CANDIDATE",
            },
        ]
        result = build_regional_proxy_calculation(
            "fergana_valley", 900, 1100, self.records, assignments, {"fergana_valley"}
        )
        self.assertEqual(len(result["regional_series"]), 1)
        self.assertEqual(result["regional_series"][0]["site_id"], "KESANG")
        self.assertEqual(result["counts"]["region_assigned_series"], 1)

    def test_rejects_unknown_region_and_invalid_period(self):
        with self.assertRaises(ValueError):
            build_regional_proxy_calculation(
                "unknown", 900, 1100, self.records, [], {"fergana_valley"}
            )
        with self.assertRaises(ValueError):
            build_regional_proxy_calculation(
                "fergana_valley", 1100, 900, self.records, [], {"fergana_valley"}
            )


if __name__ == "__main__":
    unittest.main()
