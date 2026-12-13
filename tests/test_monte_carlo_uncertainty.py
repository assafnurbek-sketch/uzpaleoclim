import unittest

from uzpac.science.monte_carlo_uncertainty import moving_block_residual_ensemble


class MovingBlockMonteCarloTests(unittest.TestCase):
    def test_seeded_ensemble_is_reproducible_and_shape_safe(self):
        args = {
            "point_predictions": [1.0, 2.0, 3.0, 4.0],
            "residual_role": "calibration_training",
            "calibration_residuals": [-0.4, -0.2, 0.1, 0.3, 0.5, 0.2, -0.1, -0.3, 0.0, 0.4],
            "draws": 120,
            "block_length": 3,
            "seed": 17,
        }
        first = moving_block_residual_ensemble(**args)
        second = moving_block_residual_ensemble(**args)
        self.assertEqual(first, second)
        self.assertEqual(len(first["ensemble_predictions"]), 120)
        self.assertTrue(all(len(row) == 4 for row in first["ensemble_predictions"]))
        self.assertEqual(first["status"], "EXPLORATORY_ONLY_NOT_SCIENTIFICALLY_VALIDATED")

    def test_rejects_holdout_residuals(self):
        with self.assertRaisesRegex(ValueError, "holdout residuals are forbidden"):
            moving_block_residual_ensemble([1.0], [0.1] * 10, residual_role="holdout")

    def test_rejects_holdout_scale_inputs_that_are_too_short_or_invalid(self):
        with self.assertRaisesRegex(ValueError, "at least 10"):
            moving_block_residual_ensemble([1.0], [0.1] * 9, residual_role="calibration_training")
        with self.assertRaisesRegex(ValueError, "at least 100"):
            moving_block_residual_ensemble([1.0], [0.1] * 10, residual_role="calibration_training", draws=99)
        with self.assertRaisesRegex(ValueError, "block_length"):
            moving_block_residual_ensemble([1.0], [0.1] * 10, residual_role="calibration_training", block_length=11)
        with self.assertRaisesRegex(ValueError, "finite"):
            moving_block_residual_ensemble([float("nan")], [0.1] * 10, residual_role="calibration_training")


if __name__ == "__main__":
    unittest.main()
