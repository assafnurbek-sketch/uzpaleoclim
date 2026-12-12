"""Strict temporal-axis checks for modern daily climate inputs."""
from __future__ import annotations

from datetime import date
from typing import Any


def is_daily_time_axis(values: Any) -> bool:
    """Return True only for a complete, strictly increasing one-day date sequence.

    This is a structural cadence check, not proof that the upstream product is
    observational or scientifically suitable for proxy calibration.
    """
    if not isinstance(values, list) or len(values) < 2:
        return False
    parsed: list[date] = []
    for value in values:
        try:
            parsed.append(date.fromisoformat(str(value).strip()[:10]))
        except (TypeError, ValueError):
            return False
    return all((right - left).days == 1 for left, right in zip(parsed, parsed[1:]))
