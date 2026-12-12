"""Well-mixed CO2 radiative forcing approximation (Myhre et al., 1998).

This calculates radiative forcing only. It does not convert forcing into
temperature, climate sensitivity, precipitation or a paleoclimate forecast.
"""
from __future__ import annotations

import math


MYHRE_CO2_COEFFICIENT_W_M2 = 5.35


def co2_radiative_forcing_w_m2(
    *,
    co2_ppm: float,
    reference_co2_ppm: float,
) -> float:
    """Calculate CO2 forcing relative to a stated reference concentration.

    F = 5.35 * ln(C / C0), in W m-2. Both concentrations must be positive
    and expressed in ppm. The coefficient is the published Myhre et al.
    approximation; it is not fitted to UzPaC proxy data.
    """
    if not math.isfinite(co2_ppm) or co2_ppm <= 0:
        raise ValueError("CO2 concentration must be finite and positive ppm.")
    if not math.isfinite(reference_co2_ppm) or reference_co2_ppm <= 0:
        raise ValueError("Reference CO2 concentration must be finite and positive ppm.")
    return MYHRE_CO2_COEFFICIENT_W_M2 * math.log(co2_ppm / reference_co2_ppm)
