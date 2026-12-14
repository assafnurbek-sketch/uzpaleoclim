"""Read-only classification of proxy sample depths against reported U-Th horizons."""
# ruff: noqa: E701, E702
from __future__ import annotations
import math
from dataclasses import asdict, dataclass
from typing import Any, Iterable, Mapping

@dataclass(frozen=True)
class DatedHorizon:
    depth_mm: float
    age_years_bp: float
    uncertainty_2sigma_years: float | None
    sample_id: str | None
    source_row: int

@dataclass(frozen=True)
class DepthAssessment:
    depth_mm: float
    status: str
    lower_horizon: dict[str, Any] | None
    upper_horizon: dict[str, Any] | None
    depth_gap_mm: float | None
    hiatus_boundary_depths_mm: tuple[float, ...] = ()

def _number(value: Any) -> float | None:
    try: result = float(value)
    except (TypeError, ValueError): return None
    return result if math.isfinite(result) else None

def build_horizons(rows: Iterable[Mapping[str, Any]], *, age_column: str,
                   uncertainty_column: str, years_per_age_unit: float,
                   uncertainty_years_per_unit: float) -> tuple[list[DatedHorizon], list[float]]:
    horizons, hiatuses = [], []
    for row_number, row in enumerate(rows, start=1):
        depth = _number(row.get("depth_top_mm"))
        if depth is None: continue
        sample_id = str(row.get("samp_id") or "").strip() or None
        date_type = str(row.get("date_type") or "").strip().lower()
        if date_type == "hiatus":
            hiatuses.append(depth); continue
        if str(row.get("date_used") or "").strip().lower() == "no": continue
        age = _number(row.get(age_column))
        if age is None: continue
        uncertainty = _number(row.get(uncertainty_column))
        if uncertainty is not None: uncertainty *= uncertainty_years_per_unit
        horizons.append(DatedHorizon(depth, age * years_per_age_unit, uncertainty, sample_id, row_number))
    return sorted(horizons, key=lambda x: x.depth_mm), sorted(set(hiatuses))

def assess_sample_depth(depth_mm: float, horizons: Iterable[DatedHorizon],
                        hiatus_boundaries_mm: Iterable[float] = (),
                        *, exact_tolerance_mm: float = 1e-8) -> DepthAssessment:
    depth = _number(depth_mm)
    if depth is None: raise ValueError("depth_mm must be finite")
    ordered = sorted(horizons, key=lambda x: x.depth_mm)
    hiatuses = tuple(sorted(set(float(v) for v in hiatus_boundaries_mm)))
    exact = [h for h in ordered if abs(h.depth_mm-depth) <= exact_tolerance_mm]
    if len(exact) == 1:
        item = asdict(exact[0])
        return DepthAssessment(depth, "DIRECT_DATED_HORIZON", item, item, 0.0, hiatuses)
    if len(exact) > 1:
        return DepthAssessment(depth, "AMBIGUOUS_DUPLICATE_HORIZON", None, None, 0.0, hiatuses)
    if any(abs(depth-v) <= exact_tolerance_mm for v in hiatuses):
        return DepthAssessment(depth, "AT_HIATUS_BOUNDARY", None, None, None, hiatuses)
    if not ordered:
        return DepthAssessment(depth, "NO_DATED_HORIZON_TABLE_AVAILABLE", None, None, None, hiatuses)
    lower = [h for h in ordered if h.depth_mm < depth]
    upper = [h for h in ordered if h.depth_mm > depth]
    lo = asdict(lower[-1]) if lower else None
    hi = asdict(upper[0]) if upper else None
    if not lower or not upper:
        return DepthAssessment(depth, "OUTSIDE_DATED_HORIZON_RANGE", lo, hi, None, hiatuses)
    a, b = lower[-1], upper[0]
    crossed = tuple(v for v in hiatuses if a.depth_mm < v < b.depth_mm)
    if crossed:
        return DepthAssessment(depth, "BRACKET_CROSSES_HIATUS", lo, hi, b.depth_mm-a.depth_mm, crossed)
    return DepthAssessment(depth, "BRACKETED_NO_UNCERTAINTY_PROPAGATION", lo, hi, b.depth_mm-a.depth_mm, hiatuses)

def assess_dataset_depths(sample_depths: Iterable[float], horizons: Iterable[DatedHorizon],
                          hiatus_boundaries_mm: Iterable[float] = ()) -> dict[str, Any]:
    assessments = [asdict(assess_sample_depth(d, horizons, hiatus_boundaries_mm)) for d in sample_depths]
    counts: dict[str, int] = {}
    for item in assessments: counts[item["status"]] = counts.get(item["status"], 0)+1
    return {"sample_count": len(assessments), "status_counts": counts, "assessments": assessments,
            "policy": "Only unique exact dated-horizon matches inherit a source-reported marginal 2σ width. Bracketing does not imply interpolation or an age-depth posterior."}
