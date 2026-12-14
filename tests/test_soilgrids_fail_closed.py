import json
import unittest
from unittest.mock import patch

import soil_self_healing as soil


class _Response:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def read(self):
        return self.payload


class _Provenance:
    def __init__(self):
        self.missing = []
        self.records = []

    def record_missing(self, dataset_id, reason):
        self.missing.append((dataset_id, reason))

    def record(self, *args, **kwargs):
        self.records.append((args, kwargs))


class SoilGridsSeparationTests(unittest.TestCase):
    def test_legacy_fallback_is_not_returned_as_soilgrids(self):
        provenance = _Provenance()
        legacy = {"score": 73.5, "source": "AutoFallback_GeoModel", "updated_at": 1, "is_fallback": True}
        with patch.object(soil, "_load_cache", return_value={"40.880_71.450": legacy}), \
             patch.object(soil, "_fetch_isric_soilgrids", return_value=None):
            result = soil.get_soilgrids_properties(40.88, 71.45, provenance=provenance)
        self.assertIsNone(result)
        self.assertEqual(provenance.missing[0][0], "UZPAC-SOIL")

    def test_fresh_modelled_soilgrids_properties_are_preserved(self):
        import time
        cached = {
            "soc_g_kg": 12.0, "clay_pct": 22.0, "sand_pct": 38.0, "ph": 7.5,
            "source": "ISRIC_SoilGrids_v2",
            "source_url": "https://rest.isric.org/soilgrids/v2.0/properties/query",
            "product_version": "SoilGrids v2.0",
            "provenance_class": "MODELLED",
            "depth": "0-30cm", "statistic": "mean",
            "units": {"soc_g_kg": "g/kg", "clay_pct": "%", "sand_pct": "%", "ph": "pH"},
            "latitude": 40.88, "longitude": 71.45, "retrieved_utc": "2026-12-14T00:00:00+00:00",
            "updated_at": int(time.time()), "is_fallback": False,
        }
        with patch.object(soil, "_load_cache", return_value={"40.880_71.450": cached}), \
             patch.object(soil, "_fetch_isric_soilgrids") as fetch:
            result = soil.get_soilgrids_properties(40.88, 71.45)
        self.assertEqual(result["soc_g_kg"], 12.0)
        self.assertEqual(result["provenance_class"], "MODELLED")
        self.assertNotIn("score", result)
        fetch.assert_not_called()

    def test_legacy_scalar_bonitet_api_fails_closed(self):
        with patch.object(soil, "get_soilgrids_properties", return_value={"soc_g_kg": 12.0}):
            self.assertIsNone(soil.get_soilgrids_profile(40.88, 71.45))

    def test_live_request_returns_properties_not_score(self):
        payload = {"properties": {"layers": [
            {"name": "soc", "depths": [{"values": {"mean": 120}}]},
            {"name": "clay", "depths": [{"values": {"mean": 220}}]},
            {"name": "sand", "depths": [{"values": {"mean": 380}}]},
            {"name": "phh2o", "depths": [{"values": {"mean": 75}}]},
        ]}}
        with patch.object(soil, "_uzpaleo_offline_urlopen", return_value=_Response(payload)):
            result = soil._fetch_isric_soilgrids(40.88, 71.45)
        self.assertEqual(result["source"], "ISRIC_SoilGrids_v2")
        self.assertEqual(result["provenance_class"], "MODELLED")
        self.assertEqual(result["soc_g_kg"], 12.0)
        self.assertNotIn("score", result)

    def test_incomplete_soilgrids_profile_is_rejected(self):
        payload = {"properties": {"layers": [
            {"name": "soc", "depths": [{"values": {"mean": 120}}]},
            {"name": "clay", "depths": [{"values": {"mean": 220}}]},
            {"name": "sand", "depths": [{"values": {"mean": 380}}]},
        ]}}
        with patch.object(soil, "_uzpaleo_offline_urlopen", return_value=_Response(payload)):
            self.assertIsNone(soil._fetch_isric_soilgrids(40.88, 71.45))


if __name__ == "__main__":
    unittest.main()
