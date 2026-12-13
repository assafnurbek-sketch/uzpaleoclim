"""Bounded parsing for analysis API query parameters."""
from __future__ import annotations

import math
from typing import Mapping, Sequence

from .errors import RequestValidationError
from uzpac.site_registry import DATE_CONVENTIONS, interval_to_astronomical


def _value(query: Mapping[str, Sequence[str]], key: str, default: str) -> str:
    values = query.get(key)
    return str(values[0]) if values else default


def parse_analysis_query(query: Mapping[str, Sequence[str]]) -> dict[str, object]:
    name = _value(query, "name", "Axsikent").strip()
    try:
        latitude = float(_value(query, "lat", "40.88"))
        longitude = float(_value(query, "lon", "71.45"))
        start = int(_value(query, "start", "300"))
        end = int(_value(query, "end", "400"))
        step = int(_value(query, "step", "10"))
    except (TypeError, ValueError, OverflowError) as exc:
        raise RequestValidationError("Coordinates, years, and step must be valid numbers.") from exc
    if not name or len(name) > 160:
        raise RequestValidationError("Site name must contain 1–160 characters.")
    if not math.isfinite(latitude) or not -90 <= latitude <= 90:
        raise RequestValidationError("Latitude must be finite and between -90 and 90.")
    if not math.isfinite(longitude) or not -180 <= longitude <= 180:
        raise RequestValidationError("Longitude must be finite and between -180 and 180.")
    if start > end:
        raise RequestValidationError("Start year must not exceed end year.")
    if end - start > 5000:
        raise RequestValidationError("Requested period exceeds the 5,000-year API limit.")
    if not 1 <= step <= 1000:
        raise RequestValidationError("Step must be between 1 and 1,000 years.")
    if ((end - start) // step) + 1 > 5001:
        raise RequestValidationError("Requested analysis contains too many time steps.")
    return {
        "name": name, "lat": latitude, "lon": longitude,
        "start": start, "end": end, "step": step,
    }


def parse_compare_query(query: Mapping[str, Sequence[str]]) -> dict[str, object]:
    raw_sites = _value(
        query, "sites",
        "uzpac_site_001,uzpac_site_002,uzpac_site_003,uzpac_site_004,uzpac_site_005",
    )
    sites = list(dict.fromkeys(part.strip() for part in raw_sites.split(",") if part.strip()))
    if not sites or len(sites) > 25:
        raise RequestValidationError("Select between 1 and 25 archaeological sites.")
    base = parse_analysis_query({
        "name": ["comparison"],
        "lat": ["0"], "lon": ["0"],
        "start": [_value(query, "start", "300")],
        "end": [_value(query, "end", "400")],
        "step": [_value(query, "step", "10")],
    })
    occupation_values = {
        "convention": _value(query, "occupation_convention", "").strip(),
        "start": _value(query, "occupation_start", "").strip(),
        "end": _value(query, "occupation_end", "").strip(),
    }
    occupation_filter = None
    if any(occupation_values.values()):
        if not all(occupation_values.values()):
            raise RequestValidationError(
                "Occupation filter requires a date convention, start year, and end year."
            )
        convention = occupation_values["convention"]
        if convention not in DATE_CONVENTIONS:
            raise RequestValidationError("Unsupported occupation date convention.")
        try:
            occupation_start = float(occupation_values["start"])
            occupation_end = float(occupation_values["end"])
            bp_reference_year = int(_value(query, "occupation_bp_reference_year", "1950"))
            interval_to_astronomical(
                occupation_start,
                occupation_end,
                convention,
                bp_reference_year=bp_reference_year,
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise RequestValidationError(f"Invalid occupation-period filter: {exc}") from exc
        if convention in {"BCE", "CE"}:
            occupation_start = int(occupation_start)
            occupation_end = int(occupation_end)
        occupation_filter = {
            "convention": convention,
            "start": occupation_start,
            "end": occupation_end,
            "bp_reference_year": bp_reference_year,
        }
    return {
        "sites": sites,
        "start": base["start"],
        "end": base["end"],
        "step": base["step"],
        "occupation_filter": occupation_filter,
    }
