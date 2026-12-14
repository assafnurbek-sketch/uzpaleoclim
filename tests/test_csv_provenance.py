import csv
import io
import unittest

from uzpac.api.csv_provenance import enrich_site_csv_with_coordinates


class SiteCsvCoordinateProvenanceTests(unittest.TestCase):
    def test_legacy_site_id_gets_canonical_coordinates(self):
        source = "site_id,site_name,year,value\\n26,Burquttepa,2000,1.5\\n"
        output = enrich_site_csv_with_coordinates(source)
        row = next(csv.DictReader(io.StringIO(output)))
        self.assertEqual(row["canonical_site_id"], "uzpac_site_026")
        self.assertEqual(row["site_latitude"], "40.13823")
        self.assertEqual(row["site_longitude"], "65.39405")
        self.assertEqual(row["coordinate_crs"], "EPSG:4326")
        self.assertEqual(row["coordinate_units"], "decimal_degrees")
        self.assertEqual(
            row["coordinate_status"],
            "registry_recorded_source_not_independently_verified",
        )

    def test_unique_site_name_can_resolve_when_id_is_absent(self):
        source = "site_name,year\\nBurquttepa,2000\\n"
        output = enrich_site_csv_with_coordinates(source)
        row = next(csv.DictReader(io.StringIO(output)))
        self.assertEqual(row["canonical_site_id"], "uzpac_site_026")
        self.assertEqual(row["site_latitude"], "40.13823")

    def test_unmatched_site_is_not_assigned_guessed_coordinates(self):
        source = "site_id,site_name,year\\n999,Unknown site,2000\\n"
        output = enrich_site_csv_with_coordinates(source)
        row = next(csv.DictReader(io.StringIO(output)))
        self.assertEqual(row["site_latitude"], "")
        self.assertEqual(row["site_longitude"], "")
        self.assertEqual(row["coordinate_status"], "missing_or_unmatched_site_identity")

    def test_non_site_csv_is_left_unchanged(self):
        source = "year,temperature\\n2000,12.5\\n"
        self.assertEqual(enrich_site_csv_with_coordinates(source), source)


if __name__ == "__main__":
    unittest.main()
