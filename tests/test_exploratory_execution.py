import unittest

from uzpac.science.exploratory_execution import (
    EXPLORATORY_ALLOWLIST,
    IMPLEMENTED_FORMULAS,
    ExploratoryCalculationBlocked,
    run_exploratory_calculation,
)


def source_metadata(units="declared units", temporal_support="annual"):
    return {
        "source_id": "TEST-SOURCE",
        "source_reference": "https://example.org/source",
        "source_version": "declared-v1",
        "retrieval_date_utc": "2026-12-13",
        "units": units,
        "temporal_support": temporal_support,
        "spatial_support": "site-level",
    }


class ExploratoryExecutionTests(unittest.TestCase):
    def request(self, formula_id, inputs, parameters=None, **overrides):
        result = {
            "formula_id": formula_id,
            "explicit_opt_in": True,
            "inputs": inputs,
            "parameters": parameters or {},
            "source_metadata": source_metadata(),
        }
        result.update(overrides)
        return result

    def test_runtime_allowlist_matches_registry_permission_inventory(self):
        import json
        from pathlib import Path
        registry = json.loads((Path(__file__).resolve().parents[1] / "data" / "formula_registry.json").read_text(encoding="utf-8"))
        allowed = {
            item["id"] for item in registry["formulas"]
            if item["mode_permissions"]["exploratory_reconstruction"] == "ALLOW_LABELLED"
        }
        self.assertEqual(EXPLORATORY_ALLOWLIST, allowed)
        self.assertTrue(IMPLEMENTED_FORMULAS.issubset(EXPLORATORY_ALLOWLIST))

    def test_explicit_opt_in_and_source_metadata_are_required(self):
        request = self.request("ISO-006", {
            "anchors": [{"year": 0, "value": 0}, {"year": 10, "value": 10}],
            "target_years": [5],
        }, explicit_opt_in=False)
        with self.assertRaisesRegex(ExploratoryCalculationBlocked, "Explicit exploratory opt-in"):
            run_exploratory_calculation(request)
        request = self.request("ISO-006", {
            "anchors": [{"year": 0, "value": 0}, {"year": 10, "value": 10}],
            "target_years": [5],
        }, source_metadata={})
        with self.assertRaisesRegex(ExploratoryCalculationBlocked, "Missing source metadata"):
            run_exploratory_calculation(request)

    def test_scientifically_invalid_formula_is_blocked(self):
        request = self.request("ISO-001", {"observations": []})
        with self.assertRaisesRegex(ExploratoryCalculationBlocked, "not in the registry's exploratory permission"):
            run_exploratory_calculation(request)

    def test_registry_allowed_but_unimplemented_formula_is_not_guessed(self):
        request = self.request("SOIL-001", {"soc": 1})
        with self.assertRaisesRegex(ExploratoryCalculationBlocked, "not in the registry's exploratory permission set"):
            run_exploratory_calculation(request)

    def test_iso006_interpolates_only_inside_verified_anchor_range(self):
        result = run_exploratory_calculation(self.request(
            "ISO-006",
            {"anchors": [{"year": 0, "value": 0}, {"year": 10, "value": 20}], "target_years": [5]},
        ))
        self.assertEqual(result["status"], "EXPLORATORY")
        self.assertEqual(result["result"]["records"][0]["value"], 10)
        self.assertFalse(result["scientific_reconstruction"])
        self.assertEqual(result["input_audit"]["verification_status"], "DECLARED_NOT_INDEPENDENTLY_VERIFIED")
        self.assertTrue(result["input_audit"]["run_manifest_sha256"])
        with self.assertRaisesRegex(ExploratoryCalculationBlocked, "does not extrapolate"):
            run_exploratory_calculation(self.request(
                "ISO-006",
                {"anchors": [{"year": 0, "value": 0}, {"year": 10, "value": 20}], "target_years": [11]},
            ))

    def test_iso005_preserves_archive_identity_and_raw_values(self):
        result = run_exploratory_calculation(self.request(
            "ISO-005",
            {"observations": [
                {"archive_id": "A", "age": 10, "value": 2},
                {"archive_id": "A", "age": 20, "value": 4},
                {"archive_id": "B", "age": 10, "value": 10},
            ]},
            {"time_unit": "cal yr BP", "bp_reference_year": 1950, "step_years": 10},
        ))
        self.assertEqual(result["result"]["archives"], 2)
        self.assertEqual(result["result"]["records"][0]["raw_value"], 2)
        self.assertEqual(result["result"]["records"][0]["centered_value"], -1)
        self.assertEqual(result["result"]["chronology_uncertainty"], "NOT_PROPAGATED")

    def test_agro001_requires_matching_units_and_time_support(self):
        request = self.request("AGRO-001", {
            "precipitation": 300, "et0_baseline": 500, "delta_temperature_c": 1,
            "precipitation_unit": "mm/year", "et0_unit": "mm/year",
            "precipitation_period": "annual", "et0_period": "monthly",
        })
        with self.assertRaisesRegex(ExploratoryCalculationBlocked, "matching precipitation/ET0"):
            run_exploratory_calculation(request)
        request["inputs"]["et0_period"] = "annual"
        result = run_exploratory_calculation(request)
        self.assertAlmostEqual(result["result"]["estimated_et0"], 517.5)
        self.assertAlmostEqual(result["result"]["aridity_index"], 300 / 517.5)

    def test_hol001_keeps_archive_centering_separate(self):
        result = run_exploratory_calculation(self.request("HOL-001", {
            "observations": [
                {"archive_id": "A", "age_years": 101, "value": 1},
                {"archive_id": "A", "age_years": 110, "value": 3},
                {"archive_id": "B", "age_years": 101, "value": 100},
                {"archive_id": "B", "age_years": 110, "value": 102},
            ],
        }))
        self.assertEqual(len(result["result"]["records"]), 2)
        self.assertEqual({row["archive_id"] for row in result["result"]["records"]}, {"A", "B"})
        self.assertEqual(result["result"]["chronology_uncertainty"], "NOT_PROPAGATED")

    def test_agro003_requires_actual_daily_input_not_synthetic_cycle(self):
        with self.assertRaisesRegex(ExploratoryCalculationBlocked, "365 or 366 source daily temperatures"):
            run_exploratory_calculation(self.request(
                "AGRO-003",
                {
                    "daily_temperature_c": [15] * 12,
                    "latitude": 40,
                    "mean_annual_temperature_c": 15,
                },
                source_metadata=source_metadata(units="°C", temporal_support="daily"),
            ))
        result = run_exploratory_calculation(self.request(
            "AGRO-003",
            {
                "daily_temperature_c": [11] * 365,
                "latitude": 40,
                "mean_annual_temperature_c": 15,
            },
            source_metadata=source_metadata(units="°C", temporal_support="daily"),
        ))
        self.assertEqual(result["result"]["gdd10_c_day"], 365)
        self.assertIn("heuristic", result["result"]["limitation"])

    def test_tr004_requires_complete_1959_1980_calibration_period(self):
        with self.assertRaisesRegex(ExploratoryCalculationBlocked, "every calibration year 1959–1980"):
            run_exploratory_calculation(self.request("TR-004", {
                "records": [{"year": 1959, "width": 1.0}],
            }))
        records = [{"year": year, "width": 1.0 + (year - 1959) * 0.01} for year in range(1959, 1982)]
        result = run_exploratory_calculation(self.request("TR-004", {"records": records}))
        self.assertEqual(result["result"]["calibration_period"], [1959, 1980])
        self.assertEqual(len(result["result"]["records"]), 23)


if __name__ == "__main__":
    unittest.main()
