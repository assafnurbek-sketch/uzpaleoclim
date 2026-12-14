"""Shared, explicitly unvalidated historical forcing profiles and spatial weights.

The two legacy engines contain different embedded forcing tables. They are
preserved as named profiles until their original scientific sources can be
verified; this module centralizes interpolation and distance weighting only.
"""
from __future__ import annotations

import math

PROXY_SITES = {
    "ks": {"name": "Kesang Cave", "lat": 42.87, "lon": 81.75, "type": "cave"},
    "ton": {"name": "Tonnel'naya Cave", "lat": 38.40, "lon": 67.23, "type": "cave"},
    "iss": {"name": "Issiqko'l Basin", "lat": 42.45, "lon": 77.25, "type": "lake"},
}

# The pre-existing engines contain the same 21-point table. It is
# centralized here, but remains scientifically unverified: the repository
# does not establish primary sources, calibration, or uncertainty.
LEGACY_FORCING_PROFILE = (
    (-200, 0.02, 0.10), (1, 0.01, 0.25), (150, 0.02, 0.30),
    (250, 0.08, -0.20), (300, 0.03, -0.10), (330, 0.02, 0.15),
    (350, 0.11, -0.35), (370, 0.07, -0.25), (400, 0.03, -0.05),
    (450, 0.09, -0.30), (536, 0.45, -0.85), (550, 0.22, -0.65),
    (600, 0.04, -0.10), (800, 0.02, 0.20), (950, 0.01, 0.45),
    (1100, 0.02, 0.40), (1257, 0.55, -0.50), (1450, 0.14, -0.75),
    (1650, 0.12, -0.95), (1815, 0.48, -0.45), (1950, 0.02, 0.20),
)


def interpolate_proxy(values: dict[float, float], sorted_years: list[float], year: float) -> float:
    """Interpolate a proxy value only within verified series coverage.

    Missing/empty series, invalid year ordering, incomplete key maps and
    out-of-coverage requests fail closed; no edge clamping or zero fallback.
    """
    if not values or not sorted_years:
        raise ValueError("Cannot interpolate: proxy series is empty.")
    if any(right <= left for left, right in zip(sorted_years, sorted_years[1:])):
        raise ValueError("Proxy years must be strictly increasing.")
    if any(key not in values for key in sorted_years):
        raise ValueError("Proxy year index contains keys absent from the value map.")
    if year < sorted_years[0] or year > sorted_years[-1]:
        raise ValueError(
            f"Requested year {year} is outside proxy coverage "
            f"{sorted_years[0]}..{sorted_years[-1]}; extrapolation is disabled."
        )
    if year in values:
        return values[year]
    for left, right in zip(sorted_years, sorted_years[1:]):
        if left <= year <= right:
            fraction = (year - left) / (right - left)
            return values[left] + fraction * (values[right] - values[left])
    raise ValueError(f"No interpolation interval found for year {year}.")


def interpolate_forcing(year: float, profile: tuple[tuple[int, float, float], ...]) -> tuple[float, float]:
    """Interpolate only explicitly supplied non-legacy forcing profiles."""
    if profile is LEGACY_FORCING_PROFILE or profile == LEGACY_FORCING_PROFILE:
        raise RuntimeError(
            "Legacy NATURAL_FORCING is disabled: source identity, units, chronology, "
            "uncertainty and interpolation justification are unverified."
        )
    if len(profile) < 2:
        raise ValueError("Forcing profile requires at least two points.")
    years = [point[0] for point in profile]
    if any(b <= a for a, b in zip(years, years[1:])):
        raise ValueError("Forcing profile years must be strictly increasing.")
    if year < years[0] or year > years[-1]:
        raise ValueError(f"Requested year {year} is outside coverage {years[0]}..{years[-1]} CE.")
    for left, right in zip(profile, profile[1:]):
        y1, v1, s1 = left
        y2, v2, s2 = right
        if y1 <= year <= y2:
            fraction = (year - y1) / (y2 - y1)
            return (
                round(v1 + fraction * (v2 - v1), 3),
                round(s1 + fraction * (s2 - s1), 3),
            )
    raise ValueError(f"No interpolation interval found for year {year}.")


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    if not (-90 <= lat1 <= 90 and -90 <= lat2 <= 90):
        raise ValueError("Latitude outside [-90, 90].")
    if not (-180 <= lon1 <= 180 and -180 <= lon2 <= 180):
        raise ValueError("Longitude outside [-180, 180].")
    radius_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius_km * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_proxy_weights(lat: float, lon: float) -> tuple[float, float, float]:
    distances = [
        max(haversine_km(lat, lon, PROXY_SITES[key]["lat"], PROXY_SITES[key]["lon"]), 1.0)
        for key in ("ks", "ton", "iss")
    ]
    raw = [1.0 / distances[0] ** 1.5, 1.0 / distances[1] ** 1.5, 0.65 / distances[2] ** 1.5]
    total = sum(raw)
    return tuple(round(value / total, 3) for value in raw)


def require_proxy_value(value: float | None, dataset_id: str, year: int) -> float:
    """Require an observed proxy value; never convert missing data to neutral zero."""
    if value is None or not math.isfinite(float(value)):
        raise ValueError(
            f"Required proxy {dataset_id} has no valid value for year {year}; "
            "the scientific calculation is blocked rather than substituting zero."
        )
    return float(value)


def block_unverified_forcing(
    provenance,
    dataset_id: str,
    audit_path: str,
    *,
    note: str,
) -> None:
    """Persist an explicit UNKNOWN-forcing block and stop the scientific run."""
    provenance.record(
        "calculation_blocked",
        dataset_id=dataset_id,
        provenance_class="UNKNOWN",
        source_kind="hard_coded_parameter_table",
        status="blocked_unverified",
        note=note,
    )
    provenance.write_json(audit_path)
    raise RuntimeError(
        f"Scientific calculation blocked: {dataset_id} is UNKNOWN and is not "
        f"permitted to influence model outputs. Provenance audit: {audit_path}"
    )
