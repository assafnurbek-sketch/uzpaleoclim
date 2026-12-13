import unittest

from uzpac.api.errors import RequestValidationError
from uzpac.api.requests import parse_analysis_query, parse_compare_query


class AnalysisRequestTests(unittest.TestCase):
    def test_valid_defaults_are_bounded(self):
        request = parse_analysis_query({})
        self.assertEqual(request["start"], 300)
        self.assertEqual(request["end"], 400)
        self.assertEqual(request["step"], 10)

    def test_rejects_non_finite_or_out_of_range_coordinates(self):
        for query in ({"lat": ["nan"]}, {"lon": ["181"]}, {"lat": ["91"]}):
            with self.subTest(query=query), self.assertRaises(RequestValidationError):
                parse_analysis_query(query)

    def test_rejects_reversed_or_excessive_period(self):
        for query in (
            {"start": ["401"], "end": ["400"]},
            {"start": ["-3000"], "end": ["3000"]},
            {"step": ["0"]},
        ):
            with self.subTest(query=query), self.assertRaises(RequestValidationError):
                parse_analysis_query(query)

    def test_compare_rejects_empty_or_excessive_site_list(self):
        with self.assertRaises(RequestValidationError):
            parse_compare_query({"sites": [" , , "]})
        with self.assertRaises(RequestValidationError):
            parse_compare_query({"sites": [",".join(f"site{i}" for i in range(26))]})

    def test_compare_deduplicates_site_ids(self):
        result = parse_compare_query({"sites": ["uzpac_site_001,uzpac_site_001"]})
        self.assertEqual(result["sites"], ["uzpac_site_001"])

    def test_occupation_filter_is_separate_from_climate_ce_range(self):
        result = parse_compare_query({
            "sites": ["uzpac_site_001"],
            "start": ["300"],
            "end": ["400"],
            "occupation_convention": ["BCE"],
            "occupation_start": ["100"],
            "occupation_end": ["50"],
        })
        self.assertEqual((result["start"], result["end"]), (300, 400))
        self.assertEqual(
            result["occupation_filter"],
            {
                "convention": "BCE",
                "start": 100,
                "end": 50,
                "bp_reference_year": 1950,
            },
        )

    def test_occupation_filter_rejects_missing_bounds_zero_year_and_reversed_range(self):
        invalid_queries = (
            {"occupation_convention": ["CE"], "occupation_start": ["1"]},
            {
                "occupation_convention": ["BCE"],
                "occupation_start": ["0"],
                "occupation_end": ["1"],
            },
            {
                "occupation_convention": ["BCE"],
                "occupation_start": ["50"],
                "occupation_end": ["100"],
            },
        )
        for query in invalid_queries:
            with self.subTest(query=query), self.assertRaises(RequestValidationError):
                parse_compare_query(query)


if __name__ == "__main__":
    unittest.main()
