import tempfile
import unittest
from pathlib import Path

from scripts.build_speleothem_proxy_evidence import (
    SOURCE_SERIES,
    EXPECTED_PROXY_SERIES_COUNT,
    EXPECTED_ISOTOPE_SERIES_COUNT,
    build_proxy_records,
    parse_noaa_speleothem_file,
    PROXY_METADATA,
    write_proxy_product,
)
from uzpac.api.evidence_analysis import build_speleothem_proxy_evidence


ROOT = Path(__file__).resolve().parents[1]


class SpeleothemProxyEvidenceTests(unittest.TestCase):
    def test_all_registered_noaa_files_parse_with_both_isotopes(self):
        for source in SOURCE_SERIES:
            with self.subTest(core=source["core_id"]):
                rows = parse_noaa_speleothem_file(ROOT / source["path"])
                self.assertGreater(len(rows), 1)
                for variable in source["proxy_variables"]:
                    self.assertTrue(any(row[variable] is not None for row in rows))
                self.assertTrue(all(row["age_calBP"] is not None for row in rows))

    def test_noaa_trace_element_columns_map_sr_ca_and_s_ca_without_unit_conversion(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "trace_elements.txt"
            source.write_text(
                "# NOAA WDS test fixture; synthetic parser fixture, not observations\n"
                "## depth_mm\tdepth,,,millimeter,,speleothems,,,N,distance from top\n"
                "## age_calBP\tage,,,calendar year before present,,speleothems,,,N,\n"
                "## Sr/Ca\tstrontium/calcium,calcium carbonate,,dimensionless,,speleothems,raw,energy-dispersive x-ray fluorescence spectroscopy,N,ITRAX\n"
                "## S/Ca\tsulfur/calcium,calcium carbonate,,dimensionless,,speleothems,raw,energy-dispersive x-ray fluorescence spectroscopy,N,ITRAX\n"
                "# Data:\n"
                "depth_mm\tage_calBP\tSr/Ca\tS/Ca\n"
                "1.0\t8104\t0.000664\t0.000330\n"
                "1.2\t8131\t0.000692\tNA\n",
                encoding="utf-8",
            )
            rows = parse_noaa_speleothem_file(source)
        self.assertEqual(len(rows), 2)
        self.assertAlmostEqual(rows[0]["SrCa"], 0.000664)
        self.assertAlmostEqual(rows[0]["SCa"], 0.000330)
        self.assertAlmostEqual(rows[1]["SrCa"], 0.000692)
        self.assertIsNone(rows[1]["SCa"])
        self.assertEqual(rows[0]["age_calBP"], 8104)
        self.assertEqual(PROXY_METADATA["SCa"]["unit"], "dimensionless S/Ca ratio")

    def test_kesang_ka_bp_source_ages_are_normalized_to_cal_yr_bp(self):
        for source_path, expected_min, expected_max in (
            ("data/kesang2016ks06a-hiso-noaa.txt", 3570, 9890),
            ("data/kesang2016ks08-2-hiso-noaa.txt", 8429, 15009),
        ):
            with self.subTest(source=source_path):
                rows = parse_noaa_speleothem_file(ROOT / source_path)
                ages = [row["age_calBP"] for row in rows]
                self.assertEqual(min(ages), expected_min)
                self.assertEqual(max(ages), expected_max)

    def test_ks08_6_published_series_has_46_paired_isotope_observations(self):
        rows = parse_noaa_speleothem_file(ROOT / "data/kesang2016ks08-6iso-noaa.txt")
        self.assertEqual(len(rows), 46)
        self.assertEqual(rows[0]["age_calBP"], 852)
        self.assertEqual(rows[-1]["age_calBP"], 1318)
        self.assertAlmostEqual(rows[0]["d18OcarbVPDB"], -7.15)
        self.assertAlmostEqual(rows[0]["d13CcarbVPDB"], -1.85)

    def test_proxy_product_keeps_cores_and_isotopes_separate(self):
        records, manifest = build_proxy_records(ROOT)
        keys = {(row["site_id"], row["core_id"], row["proxy_id"]) for row in records}
        self.assertEqual(len(keys), EXPECTED_PROXY_SERIES_COUNT)
        self.assertEqual(len(manifest["series"]), EXPECTED_PROXY_SERIES_COUNT)
        self.assertEqual(len(manifest["source_publications"]), 2)
        self.assertEqual(manifest["status"], "PUBLISHED_PROXY_DATA_USABLE_FOR_PALEO_INTERPRETATION")
        self.assertEqual(manifest["calibration_status"], "INSTRUMENTAL_TRANSFER_FUNCTION_PENDING")
        self.assertFalse(manifest["synthetic_observations_created"])
        self.assertTrue(all(row["climate_variable_conversion"] == "NONE" for row in records))
        self.assertTrue(all(row["interpolation"] == "NONE" for row in records))
        self.assertTrue(all(row["cross_core_averaging"] == "NONE" for row in records))
        self.assertTrue(any(row["age_uncertainty_status"] == "SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH" for row in records))
        self.assertTrue(all(
            row["age_uncertainty_2sigma_years"] is None
            or row["age_uncertainty_status"] == "SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH"
            for row in records
        ))
        self.assertTrue(all(
            row["age_uncertainty_status"] == "NO_DATED_HORIZON_TABLE_AVAILABLE"
            and row["age_uncertainty_2sigma_years"] is None
            for row in records if row["core_id"] == "KS08-6"
        ))


    def test_talisman_f11_isotope_and_trace_series_have_exact_horizon_links_only(self):
        records, manifest = build_proxy_records(ROOT)
        f11 = [row for row in records if row["core_id"] == "F11"]
        by_proxy = {}
        for row in f11:
            by_proxy.setdefault(row["proxy_id"], []).append(row)
        self.assertEqual(len(by_proxy["SPELEOTHEM_DELTA18O"]), 2001)
        self.assertEqual(len(by_proxy["SPELEOTHEM_DELTA13C"]), 2001)
        self.assertEqual(len(by_proxy["SPELEOTHEM_SR_CA"]), 1984)
        for proxy_id, rows in by_proxy.items():
            exact = [
                row for row in rows
                if row["age_uncertainty_status"] == "SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH"
            ]
            self.assertEqual(len(exact), 33)
            self.assertTrue(all(row["age_uncertainty_2sigma_years"] is not None for row in exact))
            self.assertTrue(all(
                row["age_uncertainty_2sigma_years"] is None
                for row in rows if row not in exact
            ))
            self.assertTrue(all(row["climate_variable_conversion"] == "NONE" for row in rows))
            self.assertTrue(all(row["interpolation"] == "NONE" for row in rows))
        f11_series = [item for item in manifest["series"] if item["core_id"] == "F11"]
        self.assertEqual(len(f11_series), 3)
        isotope = next(item for item in f11_series if item["proxy_id"] == "SPELEOTHEM_DELTA18O")
        trace = next(item for item in f11_series if item["proxy_id"] == "SPELEOTHEM_SR_CA")
        self.assertEqual((isotope["age_min_calBP"], isotope["age_max_calBP"]), (656, 7774))
        self.assertEqual((trace["age_min_calBP"], trace["age_max_calBP"]), (717, 7763))
        self.assertEqual(trace["measurement_unit"], "dimensionless Sr/Ca ratio")

    def test_source_reported_chronology_is_attached_only_at_exact_depths(self):
        records, _manifest = build_proxy_records(ROOT)
        self.assertTrue(records)
        allowed = {
            "SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH",
            "DIRECT_DATED_HORIZON",
            "BRACKETED_NO_UNCERTAINTY_PROPAGATION",
            "BRACKET_CROSSES_HIATUS",
            "AT_HIATUS_BOUNDARY",
            "OUTSIDE_DATED_HORIZON_RANGE",
            "NO_DATED_HORIZON_TABLE_AVAILABLE",
        }
        for row in records:
            self.assertIn(row["age_uncertainty_status"], allowed)
            uncertainty = row["age_uncertainty_2sigma_years"]
            if uncertainty is not None:
                self.assertGreaterEqual(uncertainty, 0)
                self.assertEqual(
                    row["age_uncertainty_status"],
                    "SOURCE_REPORTED_2SIGMA_EXACT_DEPTH_MATCH",
                )
            if row["core_id"] == "KS08-6":
                self.assertEqual(row["age_uncertainty_status"], "NO_DATED_HORIZON_TABLE_AVAILABLE")
                self.assertIsNone(uncertainty)
            if row["age_uncertainty_status"] == "BRACKETED_NO_UNCERTAINTY_PROPAGATION":
                self.assertIsNone(uncertainty)
                self.assertIsNotNone(row["lower_bracketing_age_calBP"])
                self.assertIsNotNone(row["upper_bracketing_age_calBP"])

    def test_api_defaults_to_full_archive_instead_of_a_fixed_300_400_ce_window(self):
        evidence = build_speleothem_proxy_evidence()
        self.assertIsNone(evidence["requested_period_ce"])
        self.assertEqual(
            evidence["requested_period_observations"],
            evidence["total_source_observations"],
        )
        self.assertEqual(evidence["total_core_proxy_series"], EXPECTED_PROXY_SERIES_COUNT)
        self.assertEqual(evidence["total_core_isotope_series"], EXPECTED_ISOTOPE_SERIES_COUNT)
        transfer = evidence["source_specific_quantitative_transfer"]
        self.assertEqual(transfer["source_id"], "TONNELNAYA_TON1_TON2")
        self.assertEqual(transfer["temperature_c"], "DISABLED_PENDING_ARCHIVE_SPECIFIC_CALIBRATION_AND_INDEPENDENT_VALIDATION")
        self.assertEqual(transfer["precipitation_mm"], "DISABLED_PENDING_ARCHIVE_SPECIFIC_CALIBRATION_AND_INDEPENDENT_VALIDATION")
        self.assertEqual(transfer["blocked_formula_ids"], ["ISO-001", "ISO-002"])
        self.assertEqual(transfer["proxy_evidence_use"], "ALLOWED_WITH_EXPLICIT_INTERPRETATION_AND_CHRONOLOGY_LIMITS")
        directions = evidence["interpretation_directions"]
        self.assertEqual(directions["evidence_label"], "REGIONAL_PALEOCLIMATE_EVIDENCE")
        self.assertEqual(
            [item["id"] for item in directions["directions"]],
            [
                "MOISTURE_SOURCE_AND_ATMOSPHERIC_CIRCULATION",
                "EFFECTIVE_MOISTURE_CONDITIONS",
                "HYDROLOGICAL_VARIABILITY",
                "CLIMATE_EVENTS_AND_CHRONOLOGY",
            ],
        )
        self.assertEqual(
            directions["directions"][0]["status"],
            "AVAILABLE_FOR_PROXY_INTERPRETATION",
        )
        self.assertEqual(
            directions["directions"][1]["status"],
            "AVAILABLE_FOR_PROXY_INTERPRETATION",
        )
        paired = evidence["ton_paired_evidence"]["cores"]
        self.assertEqual({k:v["n"] for k,v in paired.items()}, {"TON-1":1701,"TON-2":1066})
        for item in paired.values():
            self.assertTrue(all(r["age_low"] <= r["age_high"] for r in item["rows"]))
        hydrology = directions["directions"][2]
        self.assertEqual(
            hydrology["status"],
            "READY_FOR_MULTIPROXY_INTERPRETATION",
        )
        self.assertNotIn("SPELEOTHEM_SR_CA", hydrology["missing_proxy_ids"])
        self.assertNotIn("SPELEOTHEM_S_CA", hydrology["missing_proxy_ids"])
        self.assertEqual(
            directions["directions"][3]["status"],
            "CHRONOLOGY_AVAILABLE_WITH_HIATUS_AND_UNCERTAINTY_LIMITS",
        )
        self.assertEqual(
            directions["quantitative_temperature_c"],
            transfer["temperature_c"],
        )
        self.assertEqual(
            directions["quantitative_precipitation_mm"],
            transfer["precipitation_mm"],
        )
        self.assertEqual(len(evidence["series"]), EXPECTED_PROXY_SERIES_COUNT)
        self.assertTrue(all(item["selected_observations"] > 0 for item in evidence["series"]))
        self.assertIsNotNone(evidence["archive_coverage_ce_envelope"]["start"])
        self.assertIsNotNone(evidence["archive_coverage_ce_envelope"]["end"])

    def test_api_period_filter_is_optional_and_does_not_change_source_archive(self):
        full = build_speleothem_proxy_evidence()
        selected = build_speleothem_proxy_evidence(300, 400)
        self.assertEqual(selected["requested_period_ce"], {"start": 300, "end": 400})
        self.assertEqual(selected["total_source_observations"], full["total_source_observations"])
        self.assertEqual(selected["requested_period_observations"], 52)
        for item in selected["ton_paired_evidence"]["cores"].values():
            self.assertTrue(all(300 <= r["year_astronomical"] <= 400 for r in item["rows"]))
        populated = [
            (item["core_id"], item["proxy_id"], item["selected_observations"])
            for item in selected["series"] if item["selected_observations"]
        ]
        self.assertEqual(len(populated), 5)
        self.assertEqual(
            set(populated),
            {
                ("TON-2", "SPELEOTHEM_DELTA18O", 2),
                ("TON-2", "SPELEOTHEM_DELTA13C", 2),
                ("F11", "SPELEOTHEM_DELTA18O", 16),
                ("F11", "SPELEOTHEM_DELTA13C", 16),
                ("F11", "SPELEOTHEM_SR_CA", 16),
            },
        )
        self.assertEqual(len(selected["series"]), len(full["series"]))

    def test_api_rejects_a_single_period_bound(self):
        with self.assertRaises(ValueError):
            build_speleothem_proxy_evidence(300, None)
        with self.assertRaises(ValueError):
            build_speleothem_proxy_evidence(None, 400)

    def test_within_core_standardized_values_are_centered_without_cross_core_mixing(self):
        records, _manifest = build_proxy_records(ROOT)
        groups = {}
        for row in records:
            groups.setdefault((row["site_id"], row["core_id"], row["proxy_id"]), []).append(row["within_core_z"])
        self.assertEqual(len(groups), EXPECTED_PROXY_SERIES_COUNT)
        for values in groups.values():
            self.assertAlmostEqual(sum(values) / len(values), 0.0, places=6)

    def test_product_writer_creates_reproducible_csv_and_manifest(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            result = write_proxy_product(temp_dir, ROOT)
            self.assertTrue(Path(result["csv_path"]).is_file())
            self.assertTrue(Path(result["manifest_path"]).is_file())
            self.assertGreater(result["observation_count"], 0)
            self.assertEqual(result["series_count"], EXPECTED_PROXY_SERIES_COUNT)


if __name__ == "__main__":
    unittest.main()
