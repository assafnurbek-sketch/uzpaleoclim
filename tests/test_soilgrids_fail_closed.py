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

    def record_missing(self, dataset_id, reason):
        self.missing.append((dataset_id, reason))


class SoilGridsFailClosedTests(unittest.TestCase):
    def test_unavailable_remote_data_does_not_return_cached_fallback(self):
        provenance = _Provenance()
        legacy_fallback = {
            "score": 73.5,
            "source": "Offline_Default",
            "updated_at": 1,
            "is_fallback": True,
        }
        with patch.object(soil, "_load_cache", return_value={"40.880_71.450": legacy_fallback}), \
             patch.object(soil, "_fetch_isric_soilgrids", return_value=None):
            result = soil.get_soilgrids_profile(40.88, 71.45, provenance=provenance)

        self.assertIsNone(result)
        self.assertEqual(len(provenance.missing), 1)
        self.assertEqual(provenance.missing[0][0], "soilgrids_bonitet")

    def test_fresh_verified_soilgrids_cache_is_accepted(self):
        import time

        cached = {
            "score": 61.2,
            "source": "ISRIC_SoilGrids_v2",
            "updated_at": int(time.time()),
            "is_fallback": False,
        }
        with patch.object(soil, "_load_cache", return_value={"40.880_71.450": cached}), \
             patch.object(soil, "_fetch_isric_soilgrids") as fetch:
            result = soil.get_soilgrids_profile(40.88, 71.45)

        self.assertEqual(result, 61.2)
        fetch.assert_not_called()

    def test_live_request_uses_default_verified_tls_context(self):
        payload = {
            "properties": {
                "layers": [
                    {"name": "soc", "depths": [{"values": {"mean": 120}}]},
                    {"name": "clay", "depths": [{"values": {"mean": 220}}]},
                    {"name": "sand", "depths": [{"values": {"mean": 380}}]},
                    {"name": "phh2o", "depths": [{"values": {"mean": 75}}]},
                ]
            }
        }
        seen = {}

        def fake_open(request, **kwargs):
            seen.update(kwargs)
            return _Response(payload)

        with patch.object(soil, "_uzpaleo_offline_urlopen", side_effect=fake_open):
            result = soil._fetch_isric_soilgrids(40.88, 71.45)

        self.assertIsNotNone(result)
        self.assertEqual(result["source"], "ISRIC_SoilGrids_v2")
        self.assertNotIn("context", seen)
        self.assertEqual(seen.get("timeout"), 8)

    def test_incomplete_soilgrids_profile_is_rejected(self):
        payload = {
            "properties": {
                "layers": [
                    {"name": "soc", "depths": [{"values": {"mean": 120}}]},
                    {"name": "clay", "depths": [{"values": {"mean": 220}}]},
                    {"name": "sand", "depths": [{"values": {"mean": 380}}]},
                ]
            }
        }
        with patch.object(soil, "_uzpaleo_offline_urlopen", return_value=_Response(payload)):
            result = soil._fetch_isric_soilgrids(40.88, 71.45)

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
