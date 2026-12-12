"""Dimensionally consistent catchment water-balance accounting.

This module computes residual runoff depth from explicit catchment-average
water-balance terms and converts a supplied runoff depth to discharge. It is
not a rainfall-runoff generation or routing model; each component must be
observed or supplied by a separately calibrated model.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class CatchmentWaterBalance:
    runoff_depth_mm_day: float
    discharge_m3_s: float
    water_inputs_mm_day: float
    water_losses_mm_day: float
    storage_change_mm_day: float


def runoff_depth_to_discharge_m3_s(
    runoff_depth_mm_day: float,
    catchment_area_km2: float,
) -> float:
    """Convert catchment-average runoff depth to mean discharge."""
    if not math.isfinite(runoff_depth_mm_day) or runoff_depth_mm_day < 0:
        raise ValueError("Runoff depth must be finite and non-negative.")
    if not math.isfinite(catchment_area_km2) or catchment_area_km2 <= 0:
        raise ValueError("Catchment area must be finite and positive.")
    # 1 mm over 1 km² = 1,000 m³; divide by 86,400 s/day.
    return runoff_depth_mm_day * catchment_area_km2 * 1000.0 / 86400.0


def calculate_catchment_water_balance(
    *,
    precipitation_mm_day: float,
    snowmelt_mm_day: float,
    glacier_melt_mm_day: float,
    groundwater_inflow_mm_day: float,
    return_flow_mm_day: float,
    interbasin_import_mm_day: float,
    groundwater_outflow_mm_day: float,
    actual_et_mm_day: float,
    storage_change_mm_day: float,
    abstraction_mm_day: float,
    interbasin_export_mm_day: float,
    runoff_mm_day: float | None = None,
    closure_tolerance_mm_day: float | None = None,
    catchment_area_km2: float,
) -> CatchmentWaterBalance:
    """Close a catchment water balance or verify an independently supplied runoff.

    All fluxes are catchment-area-equivalent mm/day. Positive storage_change
    means increasing catchment storage and therefore reduces runoff. If
    runoff_mm_day is supplied, it is checked against the balance residual.
    """
    fluxes = {
        "precipitation_mm_day": precipitation_mm_day,
        "snowmelt_mm_day": snowmelt_mm_day,
        "glacier_melt_mm_day": glacier_melt_mm_day,
        "groundwater_inflow_mm_day": groundwater_inflow_mm_day,
        "return_flow_mm_day": return_flow_mm_day,
        "interbasin_import_mm_day": interbasin_import_mm_day,
        "groundwater_outflow_mm_day": groundwater_outflow_mm_day,
        "actual_et_mm_day": actual_et_mm_day,
        "abstraction_mm_day": abstraction_mm_day,
        "interbasin_export_mm_day": interbasin_export_mm_day,
    }
    for name, value in fluxes.items():
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and non-negative.")
    if not math.isfinite(storage_change_mm_day):
        raise ValueError("Storage change must be finite.")
    inputs = sum(
        fluxes[name] for name in (
            "precipitation_mm_day", "snowmelt_mm_day", "glacier_melt_mm_day",
            "groundwater_inflow_mm_day", "return_flow_mm_day",
            "interbasin_import_mm_day",
        )
    )
    losses = sum(
        fluxes[name] for name in (
            "actual_et_mm_day", "groundwater_outflow_mm_day", "abstraction_mm_day", "interbasin_export_mm_day",
        )
    )
    residual = inputs - losses - storage_change_mm_day
    if residual < -1e-9:
        raise ValueError(
            "Water-balance residual is negative; supplied inputs/losses/storage change are inconsistent."
        )
    residual = max(0.0, residual)
    if runoff_mm_day is not None:
        if not math.isfinite(runoff_mm_day) or runoff_mm_day < 0:
            raise ValueError("Supplied runoff must be finite and non-negative.")
        if (closure_tolerance_mm_day is None
                or not math.isfinite(closure_tolerance_mm_day)
                or closure_tolerance_mm_day < 0):
            raise ValueError("A finite non-negative closure tolerance is required with supplied runoff.")
        if abs(runoff_mm_day - residual) > closure_tolerance_mm_day:
            raise ValueError(
                f"Supplied runoff ({runoff_mm_day} mm/day) does not close "
                f"the water balance ({residual} mm/day; tolerance "
                f"{closure_tolerance_mm_day} mm/day)."
            )
        residual = runoff_mm_day
    discharge = runoff_depth_to_discharge_m3_s(residual, catchment_area_km2)
    return CatchmentWaterBalance(
        runoff_depth_mm_day=residual,
        discharge_m3_s=discharge,
        water_inputs_mm_day=inputs,
        water_losses_mm_day=losses,
        storage_change_mm_day=storage_change_mm_day,
    )
