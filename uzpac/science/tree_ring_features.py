"""Causal tree-ring feature construction for chronological validation."""

from __future__ import annotations

import math


def trailing_proxy_mean(
    values: dict[int, float],
    target_year: int,
    radius: int = 1,
) -> float:
    """Average available tree-ring values from target_year-radius through target_year.

    Future observations are deliberately excluded so chronological validation
    features contain only information available at the target year.
    """
    if radius < 0:
        raise ValueError("radius must be zero or greater.")

    selected = [
        float(values[year])
        for year in range(target_year - radius, target_year + 1)
        if year in values
    ]
    if not selected:
        raise ValueError(
            f"No tree-ring observations at or before target year {target_year} "
            f"within trailing radius {radius}."
        )
    if any(not math.isfinite(value) for value in selected):
        raise ValueError("Tree-ring window must contain only finite numeric values.")
    return sum(selected) / len(selected)
