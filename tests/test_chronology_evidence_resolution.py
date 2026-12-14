import unittest
from pathlib import Path

# ruff: noqa: E701, E702
from scripts.audit_chronology_evidence_resolution import _chronology_age_column, _same_age_in_source_units, run, render
from uzpac.science.d18o_ingestion import D13C_SOURCES, SOURCES
from uzpac.science.chronology_evidence import DatedHorizon, assess_sample_depth, build_horizons

class ChronologyEvidenceResolutionTests(unittest.TestCase):
    def setUp(self):
        self.horizons=[DatedHorizon(1.0,1000.0,20.0,"A",1),DatedHorizon(5.0,2000.0,30.0,"B",2)]
    def test_exact_horizon(self):
        self.assertEqual(assess_sample_depth(1.0,self.horizons).status,"DIRECT_DATED_HORIZON")
    def test_bracket_does_not_interpolate(self):
        r=assess_sample_depth(3.0,self.horizons)
        self.assertEqual(r.status,"BRACKETED_NO_UNCERTAINTY_PROPAGATION")
        self.assertEqual(r.lower_horizon["age_years_bp"],1000.0)
        self.assertEqual(r.upper_horizon["age_years_bp"],2000.0)
    def test_hiatus_crossing(self):
        self.assertEqual(assess_sample_depth(3.0,self.horizons,[2.0]).status,"BRACKET_CROSSES_HIATUS")
    def test_no_extrapolation(self):
        self.assertEqual(assess_sample_depth(8.0,self.horizons).status,"OUTSIDE_DATED_HORIZON_RANGE")
    def test_duplicate_horizon(self):
        h=self.horizons+[DatedHorizon(1.0,1100.0,25.0,"A2",3)]
        self.assertEqual(assess_sample_depth(1.0,h).status,"AMBIGUOUS_DUPLICATE_HORIZON")
    def test_unit_conversion_and_hiatus(self):
        rows=[{"samp_id":"S1","depth_top_mm":"1.5","age_corr_kaBP1950":"3.80","age_corr_2s_ka":"0.06"},{"samp_id":"NA","date_type":"Hiatus","depth_top_mm":"2.0"}]
        h, hiatus=build_horizons(rows,age_column="age_corr_kaBP1950",uncertainty_column="age_corr_2s_ka",years_per_age_unit=1000,uncertainty_years_per_unit=1000)
        self.assertEqual(h[0].age_years_bp,3800); self.assertEqual(h[0].uncertainty_2sigma_years,60); self.assertEqual(hiatus,[2.0])

    def test_source_age_column_names_match_noaa_chronology_headers(self):
        for spec in (*SOURCES, *D13C_SOURCES):
            expected = "age_corr_kaBP1950" if spec.age_unit == "cal ka BP" else "age_corr_BP1950"
            self.assertEqual(_chronology_age_column(spec), expected)

    def test_ks08_6_is_reported_without_invented_horizon_links(self):
        repository_root = Path(__file__).resolve().parents[1]
        report = run(repository_root)
        self.assertEqual(len(report["datasets"]), 13)
        for source_id in ("KESANG_KS08_6_D18O", "KESANG_KS08_6_D13C"):
            item = next(row for row in report["datasets"] if row["source_id"] == source_id)
            self.assertEqual(item["sample_count"], 46)
            self.assertEqual(item["chronology_horizon_count"], 0)
            self.assertEqual(item["reported_u_th_horizon_count"], 4)
            self.assertEqual(
                item["sample_depth_link_status"],
                "NOT_ASSESSED_NO_STRUCTURED_HORIZON_TABLE_IN_NOAA_EXPORT",
            )
            self.assertEqual(
                item["status_counts"]["NO_STRUCTURED_HORIZON_TABLE_IN_NOAA_EXPORT"],
                46,
            )
            self.assertEqual(item["age_uncertainty_status"], "NOT_AVAILABLE_PER_OBSERVATION")
            expected_age_unit_status = ("PARTIALLY_VERIFIED_FROM_NOAA_PARENT_STUDY_METADATA" if source_id.endswith("_D13C") else "VERIFIED_FROM_LOCAL_HEADER_COMMENT_AND_NOAA_PARENT_METADATA")
            self.assertEqual(item["age_unit_verification_status"], expected_age_unit_status)
            self.assertEqual(item["source_copy_integrity_status"], "NOT_BYTE_COMPARED_TO_NOAA_ORIGINAL")
            self.assertEqual(item["assessments"], [])
        self.assertIn("No structured horizon table", render(report))
        self.assertEqual(report["proxy_evidence_series_count"], 13)
        self.assertEqual(report["derived_series_exclusions"][0]["observation_count"], 1762)
        expected = {
            "TALISMAN_F11_ISO_2024_D18O": (2001, 33, 1893, 75),
            "TALISMAN_F11_ISO_2024_D13C": (2001, 33, 1893, 75),
            "TALISMAN_F11_TRACE_2024_SR_CA": (1984, 33, 1893, 58),
        }
        for source_id, values in expected.items():
            row = next(item for item in report["datasets"] if item["source_id"] == source_id)
            self.assertEqual((
                row["sample_count"],
                row["status_counts"]["DIRECT_DATED_HORIZON"],
                row["status_counts"]["BRACKETED_NO_UNCERTAINTY_PROPAGATION"],
                row["status_counts"]["OUTSIDE_DATED_HORIZON_RANGE"],
            ), values)
            self.assertEqual(row["sample_depth_link_status"], "CLASSIFIED_FROM_ARCHIVED_NOAA_RAW_SOURCE")
            self.assertEqual(row["age_model_method_status"], "PUBLISHED_COPRA_AGE_MODEL_REPORTED_NOT_IMPORTED")

    def test_clean_age_matches_noaa_in_native_source_units(self):
        self.assertTrue(_same_age_in_source_units("3.57", 3.57))
        self.assertFalse(_same_age_in_source_units("3.57", 3570.0))
        self.assertTrue(_same_age_in_source_units("7969", 7969.0))
if __name__ == "__main__": unittest.main()
