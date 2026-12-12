"""Daily FAO-56 Penman-Monteith reference evapotranspiration.

Inputs are daily meteorological quantities with explicit units. The function
returns reference-crop ET0, not crop-specific ETc or actual evapotranspiration.
It does not estimate missing radiation, humidity, or wind observations.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class FAO56Result:
    eto_mm_day: float
    eto_raw_mm_day: float
    net_radiation_mj_m2_day: float
    extraterrestrial_radiation_mj_m2_day: float
    actual_vapour_pressure_kpa: float
    saturation_vapour_pressure_kpa: float
    wind_speed_2m_m_s: float


def saturation_vapour_pressure_kpa(temp_c: float) -> float:
    """Saturation vapour pressure (FAO-56 Eq. 11), kPa."""
    if not math.isfinite(temp_c) or temp_c <= -237.3:
        raise ValueError("Temperature must be finite and greater than -237.3 °C.")
    return 0.6108 * math.exp(17.27 * temp_c / (temp_c + 237.3))


def atmospheric_pressure_kpa(elevation_m: float) -> float:
    """Atmospheric pressure at elevation (FAO-56 Eq. 7), kPa."""
    if not math.isfinite(elevation_m) or not -500 <= elevation_m <= 9000:
        raise ValueError("Elevation must be finite and within -500..9000 m.")
    return 101.3 * (((293.0 - 0.0065 * elevation_m) / 293.0) ** 5.26)


def wind_speed_at_2m(wind_speed_m_s: float, measurement_height_m: float) -> float:
    """Convert measured wind speed to 2 m (FAO-56 Eq. 47)."""
    if not math.isfinite(wind_speed_m_s) or wind_speed_m_s < 0:
        raise ValueError("Wind speed must be finite and non-negative.")
    if not math.isfinite(measurement_height_m) or measurement_height_m < 2:
        raise ValueError("Wind measurement height must be at least 2 m.")
    if measurement_height_m == 2:
        return wind_speed_m_s
    return wind_speed_m_s * 4.87 / math.log(67.8 * measurement_height_m - 5.42)


def extraterrestrial_radiation_mj_m2_day(latitude_deg: float, day_of_year: int) -> float:
    """Daily extraterrestrial radiation (FAO-56 Annex 2), MJ m-2 day-1."""
    if not math.isfinite(latitude_deg) or not -90 <= latitude_deg <= 90:
        raise ValueError("Latitude must be within -90..90 degrees.")
    if not 1 <= day_of_year <= 366:
        raise ValueError("day_of_year must be within 1..366.")
    phi = math.radians(latitude_deg)
    dr = 1.0 + 0.033 * math.cos(2.0 * math.pi * day_of_year / 365.0)
    solar_declination = 0.409 * math.sin(2.0 * math.pi * day_of_year / 365.0 - 1.39)
    argument = -math.tan(phi) * math.tan(solar_declination)
    sunset_angle = math.acos(max(-1.0, min(1.0, argument)))
    value = (
        24.0 * 60.0 / math.pi * 0.0820 * dr
        * (sunset_angle * math.sin(phi) * math.sin(solar_declination)
           + math.cos(phi) * math.cos(solar_declination) * math.sin(sunset_angle))
    )
    return max(0.0, value)


def calculate_fao56_eto(
    *,
    day: date,
    latitude_deg: float,
    elevation_m: float,
    tmin_c: float,
    tmax_c: float,
    relative_humidity_mean_pct: float,
    wind_speed_m_s: float,
    wind_measurement_height_m: float,
    solar_radiation_mj_m2_day: float,
) -> FAO56Result:
    """Calculate daily grass-reference ET0 using FAO-56 Penman-Monteith.

    Required units:
      temperatures: °C; relative humidity: percent (0..100); wind: m s-1;
      radiation: MJ m-2 day-1; elevation: m; latitude: decimal degrees.
    Missing meteorological inputs are errors; no empirical fallback is applied.
    """
    values = (
        latitude_deg, elevation_m, tmin_c, tmax_c, relative_humidity_mean_pct,
        wind_speed_m_s, wind_measurement_height_m, solar_radiation_mj_m2_day,
    )
    if not all(math.isfinite(value) for value in values):
        raise ValueError("All meteorological inputs must be finite.")
    if tmax_c < tmin_c:
        raise ValueError("tmax_c cannot be lower than tmin_c.")
    if not 0.0 <= relative_humidity_mean_pct <= 100.0:
        raise ValueError("Mean relative humidity must be within 0..100 percent.")
    if solar_radiation_mj_m2_day < 0:
        raise ValueError("Solar radiation must be non-negative.")

    tmean = (tmin_c + tmax_c) / 2.0
    es = (saturation_vapour_pressure_kpa(tmin_c)
          + saturation_vapour_pressure_kpa(tmax_c)) / 2.0
    # FAO-56 Eq. 19: when only mean RH is available, ea = RHmean * es.
    ea = es * relative_humidity_mean_pct / 100.0

    delta = (
        4098.0 * saturation_vapour_pressure_kpa(tmean)
        / ((tmean + 237.3) ** 2)
    )
    pressure = atmospheric_pressure_kpa(elevation_m)
    gamma = 0.000665 * pressure
    ra = extraterrestrial_radiation_mj_m2_day(latitude_deg, day.timetuple().tm_yday)
    rso = (0.75 + 2.0e-5 * elevation_m) * ra
    rns = 0.77 * solar_radiation_mj_m2_day

    if rso <= 0:
        cloudiness = 0.3
    else:
        ratio = solar_radiation_mj_m2_day / rso
        cloudiness = 1.35 * min(max(ratio, 0.3), 1.0) - 0.35

    sigma = 4.903e-9
    tmax_k = tmax_c + 273.16
    tmin_k = tmin_c + 273.16
    rnl = (
        sigma * (tmax_k ** 4 + tmin_k ** 4) / 2.0
        * (0.34 - 0.14 * math.sqrt(ea)) * cloudiness
    )
    rn = rns - rnl
    u2 = wind_speed_at_2m(wind_speed_m_s, wind_measurement_height_m)

    raw = (
        0.408 * delta * rn
        + gamma * (900.0 / (tmean + 273.0)) * u2 * (es - ea)
    ) / (delta + gamma * (1.0 + 0.34 * u2))

    # Negative daily reference ET is not physically reportable as evaporation.
    # Preserve the raw equation result for auditability and report ET0 >= 0.
    return FAO56Result(
        eto_mm_day=max(0.0, raw),
        eto_raw_mm_day=raw,
        net_radiation_mj_m2_day=rn,
        extraterrestrial_radiation_mj_m2_day=ra,
        actual_vapour_pressure_kpa=ea,
        saturation_vapour_pressure_kpa=es,
        wind_speed_2m_m_s=u2,
    )
