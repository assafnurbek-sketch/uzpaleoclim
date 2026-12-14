import unittest

from paleo_master_cli import interp_forcing


class LegacyForcingBlockedTests(unittest.TestCase):
    def test_unverified_legacy_forcing_interpolation_raises(self):
        with self.assertRaisesRegex(RuntimeError, "Legacy NATURAL_FORCING is disabled"):
            interp_forcing(536)


if __name__ == "__main__":
    unittest.main()
