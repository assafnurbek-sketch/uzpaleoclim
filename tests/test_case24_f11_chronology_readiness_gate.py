from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.inventory_talisman_f11_observations import EXPECTED_FILES
from scripts.case24_f11_chronology_readiness_gate import (
    ReadinessError,
    build_report,
)


def chronology_fixture(non_monotonic: bool = False) -> str:
    lines = [
        "# NOAA F11 fixture",
        "# samp_id depth_top_mm 238U_ppb age_corr_BP1950 age_corr_2s_yr",
    ]
    for index in range(1, 34):
        age = 7000 - index * 190
        if non_monotonic and index == 18:
            age += 800
        lines.append(
            f"# F11-{index} {index * 2}.0 500.0 {age}.0 12.0"
        )
    return "\n".join(lines) + "\n"


class F11ChronologyReadinessTests(unittest.TestCase):
    def test_valid_table_is_structurally_checked_but_not_approved(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "tan2024-f11_iso.txt"
            path.write_text(chronology_fixture(), encoding="utf-8")
            report = build_report(path)
            self.assertEqual(report["structural_checks"]["dated_horizon_count"], 33)
            self.assertEqual(
                report["status"],
                "NOT_APPROVED_FOR_OBSERVATION_AGE_ASSIGNMENT",
            )
            self.assertFalse(report["model_decision"]["age_depth_model_run"])
            self.assertEqual(
                report["structural_checks"]["age_uncertainty_conversion"],
                "NONE",
            )

    def test_non_monotonic_age_table_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "tan2024-f11_iso.txt"
            path.write_text(chronology_fixture(non_monotonic=True), encoding="utf-8")
            with self.assertRaises(ReadinessError):
                build_report(path)

    def test_missing_uncertainty_field_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "tan2024-f11_iso.txt"
            text = chronology_fixture().replace(
                "age_corr_BP1950 age_corr_2s_yr",
                "age_corr_BP1950",
            )
            text = "\n".join(" ".join(line.split()[:-1]) if "F11-" in line else line
                             for line in text.splitlines()) + "\n"
            path.write_text(text, encoding="utf-8")
            with self.assertRaises(ReadinessError):
                build_report(path)


if __name__ == "__main__":
    unittest.main()
