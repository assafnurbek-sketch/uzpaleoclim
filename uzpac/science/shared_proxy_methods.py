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

# Values copied from the pre-existing master engine. Their primary source,
# calibration and uncertainty are not established in the repository.
MASTER_FORCING_PROFILE = (
    (-200, 0.02, 0.10), (1, 0.01, 0.25), (150, 0.02, 0.30),
    (250, 0.08, -0.20), (300, 0.03, -0.10), (330, 0.02, 0.15),
    (350, 0.11, -0.35), (370, 0.07, -0.25), (400, 0.03, -0.05),
    (450, 0.09, -0.30), (536, 0.45, -0.85), (550, 0.22, -0.65),
    (600, 0.04, -0.10), (800, 0.02, 0.20), (950, 0.01, 0.45),
    (1100, 0.02, 0.40), (1257, 0.55, -0.50), (1450, 0.14, -0.75),
    (1650, 0.12, -0.95), (1815, 0.48, -0.45), (1950, 0.02, 0.20),
)

# Values copied from the pre-existing multi-proxy engine. They are not
# silently merged with MASTER_FORCING_PROFILE because the values differ.
MULTIPROXY_FORCING_PROFILE = (
    (-200, 0.02, 0.10), (1, 0.01, 0.25), (150, 0.02, 0.30),
    (250, 0.08, -0.20), (300, 0.03, -0.10), (330, 0.02, 0.15),
    (350, 0.11, -0.35), (370, 0.07, -0.25), (400, 0.03, -0.05),
    (450, 0.09, -0.30), (536, 0.45, -0.85), (550, 0.22, -0.65),
    (600, 0.04, -0.10), (800, 0.02, 0.20), (950, 0.01, 0.45),
    (1100, 0.02, 0.40), (1257, 0.55, -0.50), (1450, 0.14, -0.75),
    (1650, 0.12, -0.95), (1815, 0.48, -0.45), (1950, 0.02, 0.20),
)


def interpolate_forcing(year: float, profile: tuple[tuple[int, float, float], ...]) -> tuple[float, float]:
    """Linearly interpolate within profile coverage; never extrapolate."""
    if len(profile) < 2:
        raise ValueError("Forcing profile requires at least two points.")
    years = [point[0] for point in profile]
    if any(b <= a for a, b in zip(years, years[1:])):
        raise ValueError("Forcing profile years must be strictly increasing.")
    if year < years[0] or year > years[-1]:
        raise ValueError(f"Forcing profile coverage is {years[0]}..{years[-1]} CE; got {year}.")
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
