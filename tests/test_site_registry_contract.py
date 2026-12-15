import unittest
from collections import Counter

from uzpac.site_registry import (
    RegistryContractError,
    interval_to_astronomical,
    load_site_registry,
    phase_overlaps,
    validate_crosswalk,
    year_to_astronomical,
)


class SiteRegistryCrosswalkTests(unittest.TestCase):
    def test_all_canonical_ids_map_to_unchanged_legacy_ids(self):
        self.assertEqual(validate_crosswalk(), [])
        sites, _ = load_site_registry()
        self.assertEqual(len(sites), 220)
        self.assertEqual(
            {site["legacy_master_site_id"] for site in sites},
            set(range(1, 221)),
        )
        self.assertEqual(len({site["site_id"] for site in sites}), 220)

    def test_candidates_and_unresolved_chronology_are_not_promoted(self):
        sites, _ = load_site_registry()
        confirmed = [site for site in sites if site["geography"]["status"] == "confirmed"]
        self.assertEqual(
            [site["site_id"] for site in confirmed],
            [
                "uzpac_site_001",
                "uzpac_site_002",
                "uzpac_site_004",
                "uzpac_site_005",
                "uzpac_site_008",
                "uzpac_site_049",
                "uzpac_site_052",
                "uzpac_site_078",
                "uzpac_site_124",
                "uzpac_site_147",
                "uzpac_site_182",
                "uzpac_site_190",
            ],
        )
        self.assertEqual(
            {site["site_id"]: site["region_id"] for site in confirmed},
            {
                "uzpac_site_001": "fergana_valley",
                "uzpac_site_002": "tashkent_oasis",
                "uzpac_site_004": "samarkand_zarafshan",
                "uzpac_site_005": "bukhara_lower_zarafshan",
                "uzpac_site_008": "khorezm_lower_amudarya",
                "uzpac_site_049": "surkhandarya_north_bactria",
                "uzpac_site_052": "khorezm_lower_amudarya",
                "uzpac_site_078": "surkhandarya_north_bactria",
                "uzpac_site_182": "khorezm_lower_amudarya",
                "uzpac_site_124": "surkhandarya_north_bactria",
                "uzpac_site_147": "tashkent_oasis",
                "uzpac_site_190": "bukhara_lower_zarafshan",
            },
        )
        candidates = [
            candidate
            for site in sites
            for candidate in site["geography"]["candidate_regions"]
        ]
        self.assertTrue(candidates)
        self.assertTrue(
            all(
                candidate["evidence_status"] == "candidate_only"
                and candidate["source"] == "coarse_coordinate_screening"
                and candidate["level"]
                for candidate in candidates
            )
        )
        self.assertTrue(all(
            site["occupation_chronology"] == {"status": "unresolved", "phases": []}
            for site in sites
            if site["site_id"] not in {
                "uzpac_site_001",
                "uzpac_site_002",
                "uzpac_site_004",
                "uzpac_site_005",
                "uzpac_site_008",
                "uzpac_site_049",
                "uzpac_site_052",
                "uzpac_site_078",
                "uzpac_site_124",
                "uzpac_site_147",
                "uzpac_site_182",
                "uzpac_site_190",
            }
        ))
        enriched = {
            site["site_id"]: site["occupation_chronology"]
            for site in sites
            if site["site_id"] in {
                "uzpac_site_001",
                "uzpac_site_002",
                "uzpac_site_004",
                "uzpac_site_005",
                "uzpac_site_008",
                "uzpac_site_049",
                "uzpac_site_052",
                "uzpac_site_078",
                "uzpac_site_124",
                "uzpac_site_147",
                "uzpac_site_182",
                "uzpac_site_190",
            }
        }
        self.assertEqual(
            {site_id: chronology["status"] for site_id, chronology in enriched.items()},
            {
                "uzpac_site_001": "needs_review",
                "uzpac_site_002": "needs_review",
                "uzpac_site_004": "needs_review",
                "uzpac_site_005": "needs_review",
                "uzpac_site_008": "needs_review",
                "uzpac_site_049": "unresolved",
                "uzpac_site_052": "needs_review",
                "uzpac_site_078": "unresolved",
                "uzpac_site_182": "documented",
                "uzpac_site_124": "needs_review",
                "uzpac_site_147": "needs_review",
                "uzpac_site_190": "needs_review",
            },
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_001"]["phases"]],
            ["documented", "documented", "needs_review"],
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_004"]["phases"]],
            ["documented", "needs_review"],
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_005"]["phases"]],
            ["documented", "documented", "needs_review"],
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_008"]["phases"]],
            ["documented", "documented", "needs_review"],
        )
        self.assertEqual(
            enriched["uzpac_site_008"]["phases"][0]["date_range"],
            {
                "convention": "BCE",
                "start": 400,
                "end": 301,
                "precision": "4th century BCE",
                "verbatim_date": "This ancient city, founded in the 4th century BC",
            },
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_052"]["phases"]],
            ["documented", "needs_review"],
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_182"]["phases"]],
            ["documented"],
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_190"]["phases"]],
            ["documented"],
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_002"]["phases"]],
            ["documented", "documented", "documented"],
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_124"]["phases"]],
            ["documented", "needs_review", "needs_review", "needs_review", "needs_review"],
        )
        self.assertEqual(
            [phase["status"] for phase in enriched["uzpac_site_147"]["phases"]],
            ["documented", "needs_review", "needs_review"],
        )
        self.assertEqual(
            enriched["uzpac_site_005"]["phases"][1]["date_range"],
            {
                "convention": "BCE",
                "start": 400,
                "end": 301,
                "precision": "4th century BCE",
                "verbatim_date": "found as a small village in the IV century B.C.",
            },
        )
        self.assertEqual(
            enriched["uzpac_site_190"]["phases"][0]["date_range"]["convention"],
            "BCE",
        )
        self.assertEqual(
            (
                enriched["uzpac_site_190"]["phases"][0]["date_range"]["start"],
                enriched["uzpac_site_190"]["phases"][0]["date_range"]["end"],
            ),
            (400, 201),
        )

    def test_duplicate_names_keep_distinct_stable_ids(self):
        sites, _ = load_site_registry()
        groups = Counter(site["name"] for site in sites)
        duplicate_names = {name for name, count in groups.items() if count > 1}
        self.assertEqual(len(duplicate_names), 5)
        for name in duplicate_names:
            ids = [site["site_id"] for site in sites if site["name"] == name]
            self.assertEqual(len(ids), len(set(ids)))


class OccupationChronologyTests(unittest.TestCase):
    def test_bce_ce_and_bp_convert_without_a_historical_year_zero(self):
        self.assertEqual(year_to_astronomical(1, "BCE"), 0)
        self.assertEqual(year_to_astronomical(1, "CE"), 1)
        self.assertEqual(year_to_astronomical(1950, "cal_yr_BP"), 0)
        for year, convention in ((0, "BCE"), (0, "CE")):
            with self.subTest(year=year, convention=convention), self.assertRaises(ValueError):
                year_to_astronomical(year, convention)
        self.assertEqual(
            interval_to_astronomical(1000, 900, "cal_yr_BP", bp_reference_year=2000),
            (1000.0, 1100.0),
        )

    def test_reversed_intervals_and_invalid_uncertainty_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "older"):
            interval_to_astronomical(100, 200, "BCE")
        with self.assertRaisesRegex(ValueError, "non-negative"):
            interval_to_astronomical(20, 10, "BCE", start_uncertainty=-1)

    def test_uncertainty_is_included_in_inclusive_interval_overlap(self):
        phase = {
            "status": "documented",
            "date_range": {
                "convention": "BCE",
                "start": 110,
                "end": 100,
                "start_uncertainty": 2,
                "end_uncertainty": 3,
            },
        }
        self.assertTrue(phase_overlaps(phase, "BCE", 98, 98))
        self.assertFalse(phase_overlaps(phase, "BCE", 95, 94))

    def test_cross_convention_overlap_uses_shared_astronomical_axis(self):
        bce_phase = {
            "status": "documented",
            "date_range": {"convention": "BCE", "start": 1, "end": 1},
        }
        ce_phase = {
            "status": "documented",
            "date_range": {"convention": "CE", "start": 1, "end": 1},
        }
        self.assertFalse(phase_overlaps(bce_phase, "CE", 1, 1))
        self.assertFalse(phase_overlaps(ce_phase, "BCE", 1, 1))

    def test_bp_phase_retains_its_reference_epoch_when_compared_with_ce(self):
        phase = {
            "status": "documented",
            "date_range": {
                "convention": "cal_yr_BP",
                "start": 1000,
                "end": 900,
                "bp_reference_year": 2000,
            },
        }
        self.assertTrue(phase_overlaps(phase, "CE", 1000, 1100))
        self.assertFalse(phase_overlaps(phase, "CE", 1101, 1200))

    def test_unresolved_phases_never_match(self):
        self.assertFalse(
            phase_overlaps({"status": "unresolved"}, "CE", 1, 10)
        )

    def test_invalid_documented_chronology_is_rejected(self):
        with self.assertRaises(RegistryContractError):
            from uzpac.site_registry import validate_occupation_chronology

            validate_occupation_chronology(
                "uzpac_site_001",
                {
                    "status": "documented",
                    "phases": [
                        {
                            "status": "documented",
                            "date_range": {"convention": "CE", "start": 0, "end": 1},
                            "source": {"reference": "Unverified"},
                        }
                    ],
                },
            )

    def test_calibrated_bp_chronology_requires_its_reference_epoch(self):
        from uzpac.site_registry import validate_occupation_chronology

        with self.assertRaisesRegex(RegistryContractError, "reference year"):
            validate_occupation_chronology(
                "uzpac_site_001",
                {
                    "status": "documented",
                    "phases": [
                        {
                            "status": "documented",
                            "date_range": {
                                "convention": "cal_yr_BP",
                                "start": 1000,
                                "end": 900,
                            },
                            "source": {
                                "reference": "Reviewed source",
                                "citation_status": "verified",
                            },
                        }
                    ],
                },
            )


if __name__ == "__main__":
    unittest.main()
