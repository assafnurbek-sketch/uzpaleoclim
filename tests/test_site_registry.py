import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SiteRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "data" / "master_220_sites.json"
        cls.payload = json.loads(path.read_text(encoding="utf-8"))
        cls.sites = cls.payload["sites"]

    def test_declared_count_matches_records(self):
        self.assertEqual(self.payload["count"], len(self.sites))

    def test_site_ids_are_unique(self):
        ids = [site["site_id"] for site in self.sites]
        self.assertEqual(len(ids), len(set(ids)))

    def test_coordinates_are_numeric_and_in_geographic_range(self):
        for site in self.sites:
            with self.subTest(site_id=site.get("site_id")):
                lat = float(site["lat"])
                lon = float(site["lon"])
                self.assertGreaterEqual(lat, -90)
                self.assertLessEqual(lat, 90)
                self.assertGreaterEqual(lon, -180)
                self.assertLessEqual(lon, 180)

    def test_missing_region_is_not_silently_invented(self):
        # Empty region fields are a data-quality issue to resolve from sources,
        # not values that software should fill with guessed labels.
        self.assertTrue(all("region" in site for site in self.sites))


if __name__ == "__main__":
    unittest.main()
