"""Source-preserving NOAA Steinhilber et al. (2012) solar TSI records.

The NOAA TSI column is a 22-year mean difference relative to the PMOD 1986
solar minimum (1365.57 W m-2). It is not an absolute irradiance series and
must not be expanded into annual observations.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

NOAA_TSI_FILENAME = "solar_tsi_steinhilber2012-noaa.txt"
NOAA_TSI_URL = "https://www.ncei.noaa.gov/access/paleo-search/study/12894"
NOAA_DATASET_DOI = "10.25921/ytyh-f437"
PUBLICATION_DOI = "10.1073/pnas.1118965109"
PMOD_1986_MINIMUM_W_M2 = 1365.57
BP_REFERENCE_YEAR = 1950
TEMPORAL_AVERAGE_YEARS = 22


def load_solar_tsi_records(path: str | Path | None = None) -> list[dict[str, Any]]:
    """Read each NOAA source row without annual aggregation or interpolation."""
    source = Path(path) if path is not None else Path("data/external_sources") / NOAA_TSI_FILENAME
    if not source.is_file():
        raise FileNotFoundError(f"NOAA TSI source file not found: {source}")

    header: list[str] | None = None
    records: list[dict[str, Any]] = []
    with source.open("r", encoding="utf-8", errors="strict") as stream:
        for line_number, raw in enumerate(stream, start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            fields = line.split()
            if header is None:
                header = fields
                normalized = [field.strip() for field in header]
                if len(normalized) < 7 or normalized[0] != "age_calBP":
                    raise ValueError("NOAA TSI header must contain age_calBP and the named TSI fields.")
                if normalized[5] != "TSI" or normalized[6] != "TSIErr":
                    raise ValueError("NOAA TSI must be read from named sixth column TSI and seventh column TSIErr, not 1.PC.")
                continue
            if len(fields) != len(header):
                raise ValueError(f"Malformed NOAA TSI row at line {line_number}: expected {len(header)} fields.")
            row = dict(zip(header, fields))
            try:
                age_bp = float(row["age_calBP"])
                anomaly = float(row["TSI"])
                uncertainty = float(row["TSIErr"])
            except (KeyError, ValueError) as exc:
                raise ValueError(f"Invalid age/TSI/TSIErr at line {line_number}.") from exc
            if not all(math.isfinite(value) for value in (age_bp, anomaly, uncertainty)):
                raise ValueError(f"Non-finite NOAA TSI value at line {line_number}.")
            if uncertainty < 0:
                raise ValueError(f"Negative NOAA TSI uncertainty at line {line_number}.")
            records.append({
                "age_calBP": age_bp,
                "bp_reference_year": BP_REFERENCE_YEAR,
                "year_CE": BP_REFERENCE_YEAR - age_bp,
                "tsi_difference_from_pmod_1986_minimum_w_m2": anomaly,
                "uncertainty_w_m2": uncertainty,
                "reference_tsi_w_m2": PMOD_1986_MINIMUM_W_M2,
                "temporal_average_years": TEMPORAL_AVERAGE_YEARS,
                "temporal_resolution": "22-year mean",
                "provenance_class": "PROXY",
                "source": NOAA_TSI_URL,
                "dataset_doi": NOAA_DATASET_DOI,
                "publication_doi": PUBLICATION_DOI,
                "source_row": len(records) + 1,
            })
    if not records:
        raise ValueError(f"No data rows found in NOAA TSI file: {source}")
    return records
