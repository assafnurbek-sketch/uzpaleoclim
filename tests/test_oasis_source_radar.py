import unittest

from scripts.discover_oasis_sources import deduplicate
from uzpac.domain.oasis_context import OasisContextError, build_oasis_context


class OasisSourceRadarTests(unittest.TestCase):
    def test_duplicate_sources_are_merged_across_doi_formats(self):
        records = [
            {
                "provider": "crossref",
                "source_id": "doi:10.1/abc",
                "title": "A",
                "matched_query": "q1",
            },
            {
                "provider": "openalex",
                "source_id": "https://doi.org/10.1/abc",
                "title": "A",
                "matched_query": "q2",
            },
        ]
        result = deduplicate(records)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["providers"], ["crossref", "openalex"])
        self.assertEqual(result[0]["matched_queries"], ["q1", "q2"])

    def test_unknown_feature_is_rejected(self):
        with self.assertRaises(OasisContextError):
            build_oasis_context(
                {"id": "test"},
                membership_status="confirmed_with_citation",
                membership_evidence_id="SRC-1",
                period={"start": 1, "end": 2, "date_convention": "CE"},
                background_contract={"dimensions": [{"variables": ["elevation_mean_m"]}]},
                feature_values={"invented_temperature_correction": 2},
            )


if __name__ == "__main__":
    unittest.main()
