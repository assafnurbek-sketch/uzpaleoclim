import tempfile
import unittest
from pathlib import Path

from scripts.audit_ghcnd_220_site_inventory import (
    haversine_km, inventory_screen, parse_inventory, parse_sites,
)


def inventory_line(station, lat, lon, element, first, last):
    return f"{station:<11} {lat:8.3f} {lon:9.3f} {element:4s} {first:4d} {last:4d}\n"


class GHCN220InventoryTests(unittest.TestCase):
    def test_haversine_zero_distance(self):
        self.assertAlmostEqual(haversine_km(40, 70, 40, 70), 0.0, places=6)

    def test_parse_inventory_fixed_width(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "inventory.txt"
            path.write_text(
                inventory_line("UZM00000001", 40.0, 70.0, "TMAX", 1940, 2025)
                + inventory_line("UZM00000001", 40.0, 70.0, "TMIN", 1941, 2024)
                + inventory_line("UZM00000001", 40.0, 70.0, "PRCP", 1930, 2025),
                encoding="ascii",
            )
            parsed = parse_inventory(path)
        self.assertEqual(set(parsed), {"UZM00000001"})
        self.assertEqual(parsed["UZM00000001"]["elements"]["TMIN"]["first_year"], 1941)

    def test_parse_sites_requires_220_unique_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sites.json"
            sites = [
                {"site_id": f"uzpac_site_{i:03d}", "name": f"Site {i}", "lat": 40.0, "lon": 70.0}
                for i in range(1, 221)
            ]
            import json
            path.write_text(json.dumps(sites), encoding="utf-8")
            self.assertEqual(len(parse_sites(path)), 220)
            sites[-1]["site_id"] = sites[0]["site_id"]
            path.write_text(json.dumps(sites), encoding="utf-8")
            with self.assertRaises(ValueError):
                parse_sites(path)

    def test_inventory_screen_keeps_archive_only_status(self):
        sites = [{
            "site_id": "uzpac_site_001", "name": "Test site", "lat": 40.0, "lon": 70.0,
            "country_code": "UZ", "region_id": "test", "classification_status": "verified",
        }]
        stations = {"UZM00000001": {
            "station_id": "UZM00000001", "latitude": 40.1, "longitude": 70.1,
            "elements": {
                "TMAX": {"first_year": 1940, "last_year": 2025},
                "TMIN": {"first_year": 1940, "last_year": 2025},
                "PRCP": {"first_year": 1940, "last_year": 2025},
            },
        }}
        row = inventory_screen(sites, stations)[0]
        self.assertEqual(row["archive_screen_status"], "ARCHIVE_CANDIDATE_WITHIN_50KM")
        self.assertEqual(row["nearest_common_station_id"], "UZM00000001")
        self.assertEqual(row["common_station_overlap_years"], 76)
        self.assertIn("not assessed", row["interpretation"])


if __name__ == "__main__":
    unittest.main()
