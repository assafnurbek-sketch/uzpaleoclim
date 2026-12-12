import unittest
from unittest.mock import patch

from ml_paleo_ensemble import build_feature_vector
from uzpac.science.tree_ring_features import trailing_proxy_mean


class TreeRingLeakageTests(unittest.TestCase):
    def test_future_observations_do_not_change_trailing_mean(self):
        before_future_data = {1999: 2.0, 2000: 4.0}
        after_future_data_added = {1999: 2.0, 2000: 4.0, 2001: 1000.0}

        first = trailing_proxy_mean(before_future_data, 2000, radius=1)
        second = trailing_proxy_mean(after_future_data_added, 2000, radius=1)

        self.assertEqual(first, 3.0)
        self.assertEqual(second, first)

    def test_feature_builder_is_invariant_to_future_tree_ring_values(self):
        proxies = {
            "weights": (0.4, 0.4, 0.2),
            "ks_o": {1999: 1.0}, "ks_ok": [1999],
            "ton_o": {1999: 2.0}, "ton_ok": [1999],
            "ks_c": {1999: 3.0}, "ks_ck": [1999],
            "ton_c": {1999: 4.0}, "ton_ck": [1999],
        }
        past_and_target = {1999: 2.0, 2000: 4.0}
        with_future_outlier = {1999: 2.0, 2000: 4.0, 2001: 1000.0}

        with (
            patch("ml_paleo_ensemble.interp_val", side_effect=[1.0, 2.0, 3.0, 4.0]),
            patch("ml_paleo_ensemble.interp_forcing", return_value=(0.1, 0.0)),
            patch("ml_paleo_ensemble.interp_series", return_value=5.0),
        ):
            first = build_feature_vector(
                2000, proxies, past_and_target, {1999: 6.0}, {1999: 7.0}, step_yr=1
            )

        with (
            patch("ml_paleo_ensemble.interp_val", side_effect=[1.0, 2.0, 3.0, 4.0]),
            patch("ml_paleo_ensemble.interp_forcing", return_value=(0.1, 0.0)),
            patch("ml_paleo_ensemble.interp_series", return_value=5.0),
        ):
            second = build_feature_vector(
                2000, proxies, with_future_outlier, {1999: 6.0}, {1999: 7.0}, step_yr=1
            )

        self.assertEqual(first, second)
        self.assertEqual(first[2], 3.0)

    def test_missing_trailing_window_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "No tree-ring observations"):
            trailing_proxy_mean({2001: 10.0}, 2000, radius=1)

    def test_non_finite_tree_ring_value_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            trailing_proxy_mean({2000: float("inf")}, 2000, radius=1)


if __name__ == "__main__":
    unittest.main()
