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


if __name__ == "__main__":
    unittest.main()
