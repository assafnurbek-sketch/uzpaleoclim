import unittest
from scripts.station_selection import DAYS, profile, rank, shortlist


class StationTests(unittest.TestCase):
    def test_calendar_gaps(self):
        p = profile(["1950-01-01", "1950-01-01", "2025-12-31"])
        self.assertEqual(p["gap"], DAYS-2)
        self.assertEqual(p["days"], 2)
        self.assertEqual(profile(["1950-01-01"])["gap"], DAYS-1)

    def test_out_of_period(self):
        with self.assertRaises(ValueError):
            profile(["1949-12-31"])

    def test_missing_source_blocks_selection(self):
        self.assertIsNone(rank([(1, "A")], {}, "PRCP"))
        self.assertEqual(rank([(1, "A")], {("A","PRCP"):profile([])}, "PRCP"), [])

    def test_distance_and_tie(self):
        stats = profile(["1980-01-01"])
        p = {(s,"TMIN"):stats for s in "ABC"}
        self.assertEqual(rank([(4,"A"),(2,"C"),(2,"B")],p,"TMIN")[0], (2,"B"))

    def test_coverage_can_outweigh_distance(self):
        p = {("A","PRCP"):profile(["1980-01-01"]),
             ("B","PRCP"):profile(["1980-01-01","1990-01-01"])}
        self.assertEqual(rank([(11,"A"),(11.32,"B")],p,"PRCP")[0][1],"B")

    def test_shortlist(self):
        stations = {str(i):dict(latitude=40, longitude=70+i/10,
                    elements={"PRCP":dict(first_year=1950,last_year=2025)}) for i in range(5)}
        stations["0"]["elements"]["PRCP"]["last_year"] = 1949
        site = dict(lat=40,lon=70)
        self.assertEqual([s for _,s in shortlist(site,stations,"PRCP")],["1","2","3"])
        self.assertFalse(shortlist(site,stations,"TMIN"))
