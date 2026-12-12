import unittest

from uzpac.science.shared_proxy_methods import (
    LEGACY_FORCING_PROFILE,
    PROXY_SITES,
    compute_proxy_weights,
    haversine_km,
    interpolate_forcing,
)


class SharedProxyMethodsTests(unittest.TestCase):
    def test_legacy_forcing_profile_is_ordered_and_unique(self):
        years = [row[0] for row in LEGACY_FORCING_PROFILE]
        self.assertEqual(len(years), 21)
        self.assertEqual(years, sorted(set(years)))

    def test_interpolation_returns_exact_anchor(self):
        self.assertEqual(interpolate_forcing(536, LEGACY_FORCING_PROFILE), (0.45, -0.85))

    def test_interpolation_is_linear_between_anchors(self):
        result = interpolate_forcing((536 + 550) / 2, LEGACY_FORCING_PROFILE)
        self.assertEqual(result, (0.335, -0.75))

    def test_interpolation_rejects_extrapolation(self):
        for year in (-201, 1951):
            with self.subTest(year=year), self.assertRaises(ValueError):
                interpolate_forcing(year, LEGACY_FORCING_PROFILE)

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
