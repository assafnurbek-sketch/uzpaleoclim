import json
import tempfile
import unittest
from pathlib import Path

from provenance_runtime import ProvenanceRun

from uzpac.science.shared_proxy_methods import (
    LEGACY_FORCING_PROFILE,
    PROXY_SITES,
    compute_proxy_weights,
    haversine_km,
    interpolate_forcing,
    interpolate_proxy,
    require_proxy_value,
    block_unverified_forcing,
)


class SharedProxyMethodsTests(unittest.TestCase):
    def test_legacy_forcing_profile_is_ordered_and_unique(self):
        years = [row[0] for row in LEGACY_FORCING_PROFILE]
        self.assertEqual(len(years), 21)
        self.assertEqual(years, sorted(set(years)))

    def test_legacy_forcing_interpolation_is_blocked(self):
        with self.assertRaisesRegex(RuntimeError, "Legacy NATURAL_FORCING is disabled"):
            interpolate_forcing(536, LEGACY_FORCING_PROFILE)

    def test_explicit_nonlegacy_profile_interpolation_is_linear(self):
        profile = ((0, 0.0, 0.1), (10, 1.0, 0.3))
        self.assertEqual(interpolate_forcing(0, profile), (0.0, 0.1))
        self.assertEqual(interpolate_forcing(5, profile), (0.5, 0.2))

    def test_interpolation_rejects_extrapolation(self):
        profile = ((0, 0.0, 0.1), (10, 1.0, 0.3))
        for year in (-1, 11):
            with self.subTest(year=year), self.assertRaises(ValueError):
                interpolate_forcing(year, profile)


    def test_proxy_interpolation_returns_exact_and_interior_values(self):
        series = {100: 2.0, 200: 4.0, 300: 8.0}
        years = [100, 200, 300]
        self.assertEqual(interpolate_proxy(series, years, 200), 4.0)
        self.assertEqual(interpolate_proxy(series, years, 150), 3.0)

    def test_proxy_interpolation_rejects_extrapolation(self):
        series = {100: 2.0, 200: 4.0, 300: 8.0}
        for year in (99, 301):
            with self.subTest(year=year), self.assertRaisesRegex(ValueError, "outside proxy coverage"):
                interpolate_proxy(series, [100, 200, 300], year)

    def test_proxy_interpolation_rejects_empty_or_invalid_series(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            interpolate_proxy({}, [], 150)
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            interpolate_proxy({100: 1.0, 200: 2.0}, [200, 100], 150)
        with self.assertRaisesRegex(ValueError, "absent"):
            interpolate_proxy({100: 1.0}, [100, 200], 100)


    def test_require_proxy_value_accepts_valid_value(self):
        self.assertEqual(require_proxy_value(1.25, "GULIYA_ICE_CORE", 500), 1.25)

    def test_require_proxy_value_rejects_missing_or_nonfinite_value(self):
        for value in (None, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "substituting zero"):
                require_proxy_value(value, "GULIYA_ICE_CORE", 500)


    def test_unverified_forcing_is_recorded_and_blocks_calculation(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            audit_path = Path(temp_dir) / "blocked_forcing.json"
            provenance = ProvenanceRun(
                site_name="forcing-block-test",
                start_year=500,
                end_year=900,
            )
            with self.assertRaisesRegex(RuntimeError, "UNKNOWN"):
                block_unverified_forcing(
                    provenance,
                    "LEGACY_NATURAL_FORCING_TABLE",
                    str(audit_path),
                    note="No source or calibration.",
                )

            self.assertTrue(audit_path.is_file())
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
            self.assertEqual(audit["summary"]["event_count"], 1)
            event = audit["events"][0]
            self.assertEqual(event["event_type"], "calculation_blocked")
            self.assertEqual(event["dataset_id"], "LEGACY_NATURAL_FORCING_TABLE")
            self.assertEqual(event["provenance_class"], "UNKNOWN")
            self.assertEqual(event["status"], "blocked_unverified")

    def test_proxy_weights_are_normalized(self):
        weights = compute_proxy_weights(40.88, 71.45)
        self.assertEqual(len(weights), len(PROXY_SITES))
        self.assertAlmostEqual(sum(weights), 1.0, places=3)
        self.assertTrue(all(0 <= weight <= 1 for weight in weights))

    def test_distance_is_symmetric_and_zero_at_same_point(self):
        self.assertEqual(haversine_km(40.0, 70.0, 40.0, 70.0), 0.0)
        self.assertAlmostEqual(
            haversine_km(40.0, 70.0, 41.0, 71.0),
            haversine_km(41.0, 71.0, 40.0, 70.0),
        )


if __name__ == "__main__":
    unittest.main()
