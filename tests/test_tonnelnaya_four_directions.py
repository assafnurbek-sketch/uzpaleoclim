import unittest

from uzpac.science.tonnelnaya_four_directions import (
    TONNELNAYA_QUANTITATIVE_TRANSFER,
    build_tonnelnaya_four_directions,
)


def observation(core, proxy, value, z, age=1000, chronology="BRACKETED_NO_UNCERTAINTY_PROPAGATION"):
    return {
        "site_id": "TONNELNAYA",
        "core_id": core,
        "proxy_id": proxy,
        "measurement_value": value,
        "measurement_unit": "per mil VPDB",
        "within_core_z": z,
        "age_calBP": age,
        "depth_mm": 12.5,
        "age_uncertainty_status": chronology,
        "age_uncertainty_2sigma_years": None,
        "source_file": f"data/{core.lower()}_isotope.txt",
        "source_doi": "10.25921/73x9-kn53",
    }


class TonnelnayaFourDirectionsTests(unittest.TestCase):
    def test_temperature_and_precipitation_transfers_are_disabled(self):
        self.assertFalse(TONNELNAYA_QUANTITATIVE_TRANSFER["temperature_c"])
        self.assertFalse(TONNELNAYA_QUANTITATIVE_TRANSFER["precipitation_mm"])
        self.assertEqual(
            TONNELNAYA_QUANTITATIVE_TRANSFER["blocked_formula_ids"],
            ["ISO-001", "ISO-002"],
        )

    def test_four_directions_are_returned_without_climate_unit_conversion(self):
        records = [
            observation("TON-1", "SPELEOTHEM_DELTA18O", -7.2, 2.2),
            observation("TON-1", "SPELEOTHEM_DELTA13C", -2.1, -0.4),
            observation("TON-2", "SPELEOTHEM_DELTA18O", -6.8, -2.3),
            observation("TON-2", "SPELEOTHEM_DELTA13C", -1.8, 2.1),
            observation("KESANG", "SPELEOTHEM_DELTA18O", -8.0, 3.0),
        ]
        result = build_tonnelnaya_four_directions(records)
        directions = {item["id"]: item for item in result["directions"]}
        self.assertEqual(len(directions), 4)
        self.assertEqual(directions["MOISTURE_SOURCE_AND_CIRCULATION"]["status"], "AVAILABLE")
        self.assertEqual(directions["EFFECTIVE_MOISTURE"]["status"], "AVAILABLE")
        self.assertEqual(directions["HYDROLOGICAL_VARIABILITY"]["status"], "AVAILABLE")
        self.assertEqual(directions["CLIMATE_EVENTS_AND_CHRONOLOGY"]["status"], "AVAILABLE")
        self.assertEqual(result["source_cores"], ["TON-1", "TON-2"])
        self.assertTrue(all("temperature_c" not in row and "precipitation_mm" not in row
                            for row in result["series"]))

    def test_trace_element_gap_is_explicit_and_hydrology_is_partial(self):
        records = [
            observation("TON-1", "SPELEOTHEM_DELTA13C", -2.1, 0.1),
        ]
        result = build_tonnelnaya_four_directions(records)
        hydrology = next(item for item in result["directions"]
                         if item["id"] == "HYDROLOGICAL_VARIABILITY")
        self.assertEqual(hydrology["status"], "AVAILABLE")
        self.assertEqual(hydrology["missing_or_unintegrated_proxies"], ["Sr/Ca", "S/Ca"])
        self.assertIn("δ13C-only interpretation is partial", hydrology["interpretation"])

    def test_large_z_scores_are_candidates_not_declared_events(self):
        records = [observation("TON-2", "SPELEOTHEM_DELTA18O", -8.1, 2.4)]
        result = build_tonnelnaya_four_directions(records)
        climate = next(item for item in result["directions"]
                       if item["id"] == "CLIMATE_EVENTS_AND_CHRONOLOGY")
        self.assertEqual(len(climate["candidate_excursions_by_series"]), 1)
        self.assertIn("not as established climate events", climate["interpretation"])

    def test_unrelated_archives_are_not_mixed_into_tonnelnaya(self):
        result = build_tonnelnaya_four_directions([
            observation("KS06A-H", "SPELEOTHEM_DELTA18O", -7.0, 1.0)
        ])
        self.assertEqual(result["series"], [])
        self.assertEqual(result["directions"][0]["status"], "NO_DATA")


if __name__ == "__main__":
    unittest.main()
