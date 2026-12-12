import math
import unittest

from uzpac.science.radiative_forcing import co2_radiative_forcing_w_m2


class CO2RadiativeForcingTests(unittest.TestCase):
    def test_reference_concentration_has_zero_forcing(self):
        self.assertAlmostEqual(
            co2_radiative_forcing_w_m2(co2_ppm=280, reference_co2_ppm=280),
            0.0,
        )

    def test_doubling_co2_matches_logarithmic_formula(self):
        result = co2_radiative_forcing_w_m2(
            co2_ppm=560,
            reference_co2_ppm=280,
        )
        self.assertAlmostEqual(result, 5.35 * math.log(2.0))

    def test_halving_co2_gives_negative_forcing(self):
        result = co2_radiative_forcing_w_m2(
            co2_ppm=140,
            reference_co2_ppm=280,
        )
        self.assertLess(result, 0.0)

    def test_nonpositive_or_nonfinite_concentrations_fail_closed(self):
        with self.assertRaises(ValueError):
            co2_radiative_forcing_w_m2(co2_ppm=0, reference_co2_ppm=280)
        with self.assertRaises(ValueError):
            co2_radiative_forcing_w_m2(co2_ppm=float("nan"), reference_co2_ppm=280)


if __name__ == "__main__":
    unittest.main()
