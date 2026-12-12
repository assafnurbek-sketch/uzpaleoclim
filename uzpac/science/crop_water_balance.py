"""FAO-56 root-zone soil-water balance step with explicit site/crop inputs.

This is a daily accounting step, not a yield model. Crop coefficients, soil
hydraulic properties, runoff, irrigation and capillary rise must be supplied
from documented sources or measurements; no defaults are inferred.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class CropWaterBalanceResult:
    day: date
    total_available_water_mm: float
    readily_available_water_mm: float
    depletion_before_et_mm: float
    stress_coefficient_ks: float
    crop_et_potential_mm: float
    crop_et_actual_mm: float
    deep_percolation_mm: float
    end_depletion_mm: float
    unmet_crop_et_mm: float


def daily_crop_water_balance_step(
    *,
    day: date,
    et0_mm_day: float,
    crop_coefficient_kc: float,
    precipitation_mm_day: float,
    runoff_mm_day: float,
    irrigation_mm_day: float,
    capillary_rise_mm_day: float,
    theta_field_capacity_m3_m3: float,
    theta_wilting_point_m3_m3: float,
    root_depth_m: float,
    depletion_fraction_p: float,
    previous_depletion_mm: float,
) -> CropWaterBalanceResult:
    """Advance a FAO-56 root-zone depletion balance by one day.

    Soil-water contents are volumetric fractions (m3/m3), root depth is m,
    water fluxes and depletion are mm/day or mm. All daily fluxes are explicit.
    Positive storage_change is represented by increasing depletion; runoff and
    deep percolation leave the root zone. Kc and p are crop/stage inputs.
    """
    if not isinstance(day, date):
        raise ValueError("day must be a datetime.date instance.")
    values = (
        et0_mm_day, crop_coefficient_kc, precipitation_mm_day, runoff_mm_day,
        irrigation_mm_day, capillary_rise_mm_day, theta_field_capacity_m3_m3,
        theta_wilting_point_m3_m3, root_depth_m, depletion_fraction_p,
        previous_depletion_mm,
    )
    if not all(math.isfinite(value) for value in values):
        raise ValueError("All crop and soil-water inputs must be finite.")
    if et0_mm_day < 0 or crop_coefficient_kc < 0:
        raise ValueError("ET0 and Kc must be non-negative.")
    if min(precipitation_mm_day, runoff_mm_day, irrigation_mm_day, capillary_rise_mm_day) < 0:
        raise ValueError("Daily water fluxes must be non-negative.")
    if runoff_mm_day > precipitation_mm_day:
        raise ValueError("Runoff cannot exceed daily precipitation.")
    if not 0 <= theta_wilting_point_m3_m3 < theta_field_capacity_m3_m3 <= 1:
        raise ValueError("Require 0 <= wilting point < field capacity <= 1.")
    if root_depth_m <= 0:
        raise ValueError("Root depth must be positive.")
    if not 0 < depletion_fraction_p < 1:
        raise ValueError("Depletion fraction p must be strictly between 0 and 1.")

    taw = 1000.0 * (
        theta_field_capacity_m3_m3 - theta_wilting_point_m3_m3
    ) * root_depth_m
    if not 0 <= previous_depletion_mm <= taw:
        raise ValueError("Previous depletion must be within 0..TAW.")

    raw = depletion_fraction_p * taw
    net_water_input = (
        precipitation_mm_day - runoff_mm_day
        + irrigation_mm_day + capillary_rise_mm_day
    )
    depletion_before_et = previous_depletion_mm - net_water_input
    deep_percolation = max(0.0, -depletion_before_et)
    depletion_before_et = max(0.0, depletion_before_et)

    if depletion_before_et <= raw:
        ks = 1.0
    else:
        ks = max(0.0, (taw - depletion_before_et) / (taw - raw))

    etc = crop_coefficient_kc * et0_mm_day
    available_water = max(0.0, taw - depletion_before_et)
    eta = min(ks * etc, available_water)
    end_depletion = depletion_before_et + eta
    return CropWaterBalanceResult(
        day=day,
        total_available_water_mm=taw,
        readily_available_water_mm=raw,
        depletion_before_et_mm=depletion_before_et,
        stress_coefficient_ks=ks,
        crop_et_potential_mm=etc,
        crop_et_actual_mm=eta,
        deep_percolation_mm=deep_percolation,
        end_depletion_mm=end_depletion,
        unmet_crop_et_mm=max(0.0, etc - eta),
    )
