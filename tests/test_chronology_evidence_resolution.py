import unittest

# ruff: noqa: E701, E702
from scripts.audit_chronology_evidence_resolution import _chronology_age_column, _same_age_in_source_units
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
    def test_missing_dated_horizon_table_is_not_mislabeled_as_outside_range(self):
        self.assertEqual(
            assess_sample_depth(4.0, []).status,
            "NO_DATED_HORIZON_TABLE_AVAILABLE",
        )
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

    def test_clean_age_matches_noaa_in_native_source_units(self):
        self.assertTrue(_same_age_in_source_units("3.57", 3.57))
        self.assertFalse(_same_age_in_source_units("3.57", 3570.0))
        self.assertTrue(_same_age_in_source_units("7969", 7969.0))
if __name__ == "__main__": unittest.main()
