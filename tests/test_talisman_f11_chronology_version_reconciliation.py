from __future__ import annotations

import unittest

from scripts.reconcile_talisman_f11_chronology_versions import (
    ChronologyReconciliationError,
    compare_versions,
)


HEADER_2021 = (
    "samp_id depth_top_mm 238U_ppb age_corr_BP1950 age_corr_2s_yr meas_yr"
)
HEADER_2024 = (
    "samp_id depth_top_mm 238U_ppb age_corr_BP1950 age_corr_2s_yr date_used"
)


def fixture(version: str, changed_age: bool = False) -> str:
    header = HEADER_2021 if version == "2021" else HEADER_2024
    lines = ["# NOAA fixture", "# Chronology_Table:", f"# {header}"]
    for index in range(1, 34):
        age = 1000 + index
        if changed_age and index == 12 and version == "2024":
            age += 1
        if version == "2021":
            lines.append(
                f"# F11-{index} {index}.0 500.0 {age} 10 2016"
            )
        else:
            lines.append(
                f"# F11-{index} {index}.0 500 {age}.0 10.0 yes"
            )
    lines.extend(["#--------------------", "# Variables"])
    return "\n".join(lines) + "\n"


class F11ChronologyVersionTests(unittest.TestCase):
    def test_identical_shared_fields_match_despite_version_specific_columns(self) -> None:
        result = compare_versions(fixture("2021"), fixture("2024"))
        self.assertEqual(result["dated_horizon_count_2021"], 33)
        self.assertEqual(result["dated_horizon_count_2024"], 33)
        self.assertEqual(result["matched_horizon_count"], 33)
        self.assertEqual(result["mismatch_count"], 0)
        self.assertIn("meas_yr", result["version_specific_fields_excluded"]["2021"])
        self.assertIn("date_used", result["version_specific_fields_excluded"]["2024"])

    def test_changed_corrected_age_is_reported_not_reconciled(self) -> None:
        result = compare_versions(
            fixture("2021"), fixture("2024", changed_age=True)
        )
        self.assertEqual(result["mismatch_count"], 1)
        self.assertEqual(result["mismatches"][0]["sample_id"], "F11-12")
        self.assertEqual(result["mismatches"][0]["field"], "age_corr_BP1950")

    def test_missing_horizon_fails_closed(self) -> None:
        with self.assertRaises(ChronologyReconciliationError):
            compare_versions(
                fixture("2021").replace("# F11-33 33.0 500.0 1033 10 2016\n", ""),
                fixture("2024"),
            )

    def test_different_sample_ids_fail_closed(self) -> None:
        with self.assertRaises(ChronologyReconciliationError):
            compare_versions(
                fixture("2021"),
                fixture("2024").replace("# F11-33 ", "# F11-X "),
            )


if __name__ == "__main__":
    unittest.main()
