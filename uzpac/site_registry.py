"""Canonical archaeological-site identity, classification, and chronology contracts."""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CANONICAL_REGISTRY = ROOT / "data" / "uzb_archaeological_sites.json"
LEGACY_REGISTRY = ROOT / "data" / "master_220_sites.json"
REGION_CATALOG = ROOT / "data" / "archaeological_regions.json"
CROSSWALK = ROOT / "data" / "site_registry_crosswalk.json"
SITE_ID_PATTERN = re.compile(r"^uzpac_site_(\d{3})$")
DATE_CONVENTIONS = {"BCE", "CE", "cal_yr_BP"}


def canonical_registry_path() -> Path:
    """Resolve the editable canonical registry, seeding a configured path once."""
    configured = os.environ.get("UZPAC_SITE_REGISTRY_FILE", "").strip()
    if not configured:
        return CANONICAL_REGISTRY

    path = Path(configured).expanduser()
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if path == CANONICAL_REGISTRY.resolve() or path.exists():
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(CANONICAL_REGISTRY.read_bytes())
        stream.flush()
        os.fsync(stream.fileno())
    return path


class RegistryContractError(ValueError):
    """Raised when site identity or classification data violate the registry contract."""


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def crosswalk_legacy_id(site_id: str) -> int:
    """Map the immutable canonical serial to the legacy integer ID, never by row position."""
    match = SITE_ID_PATTERN.fullmatch(site_id)
    if not match:
        raise RegistryContractError(f"Invalid canonical site ID: {site_id!r}")
    return int(match.group(1))


def validate_crosswalk() -> list[str]:
    """Check the stable-ID crosswalk against both registries without changing either source."""
    canonical = _read_json(canonical_registry_path())
    legacy_doc = _read_json(LEGACY_REGISTRY)
    policy = _read_json(CROSSWALK)
    legacy_sites = legacy_doc.get("sites")
    if not isinstance(canonical, list) or not isinstance(legacy_sites, list):
        return ["Both registries must contain site arrays."]

    errors: list[str] = []
    tolerance = float(policy["coordinate_tolerance_degrees"])
    canonical_by_id: dict[str, dict[str, Any]] = {}
    for site in canonical:
        site_id = site.get("site_id")
        if not isinstance(site_id, str) or site_id in canonical_by_id:
            errors.append(f"Missing or duplicate canonical site ID: {site_id!r}")
            continue
        canonical_by_id[site_id] = site

    legacy_by_id: dict[int, dict[str, Any]] = {}
    for site in legacy_sites:
        site_id = site.get("site_id")
        if not isinstance(site_id, int) or site_id in legacy_by_id:
            errors.append(f"Missing or duplicate legacy site ID: {site_id!r}")
            continue
        legacy_by_id[site_id] = site

    expected_count = policy["expected_count"]
    if len(canonical_by_id) != expected_count:
        errors.append("Canonical registry count differs from the crosswalk contract.")
    if len(legacy_by_id) != expected_count:
        errors.append("Legacy registry count differs from the crosswalk contract.")

    for site_id, site in canonical_by_id.items():
        try:
            legacy_id = crosswalk_legacy_id(site_id)
        except RegistryContractError as exc:
            errors.append(str(exc))
            continue
        legacy = legacy_by_id.get(legacy_id)
        if legacy is None:
            errors.append(f"{site_id} has no legacy record with integer ID {legacy_id}.")
            continue
        for coordinate in ("lat", "lon"):
            try:
                difference = abs(float(site[coordinate]) - float(legacy[coordinate]))
            except (KeyError, TypeError, ValueError):
                errors.append(f"{site_id} has an invalid {coordinate} crosswalk coordinate.")
                continue
            if difference > tolerance:
                errors.append(
                    f"{site_id} and legacy ID {legacy_id} differ in {coordinate} "
                    f"by {difference:g} degrees."
                )

    if set(legacy_by_id) != set(range(1, expected_count + 1)):
        errors.append("Legacy integer IDs do not cover the expected stable ID range.")
    return errors


def year_to_astronomical(year: float | int, convention: str, bp_reference: int = 1950) -> float:
    """Convert a year to an astronomical year axis; astronomical year 0 is 1 BCE."""
    if convention not in DATE_CONVENTIONS:
        raise ValueError(f"Unsupported date convention: {convention!r}")
    if isinstance(year, bool) or not isinstance(year, (int, float)) or not math.isfinite(year):
        raise ValueError("Year must be a finite number.")
    if convention in {"BCE", "CE"} and not float(year).is_integer():
        raise ValueError(f"{convention} year values must be whole years.")
    if convention == "BCE":
        if year < 1:
            raise ValueError("BCE years start at 1; there is no historical year zero.")
        return 1 - year
    if convention == "CE":
        if year < 1:
            raise ValueError("CE years start at 1; there is no historical year zero.")
        return float(year)
    return bp_reference - float(year)


def interval_to_astronomical(
    start: float | int,
    end: float | int,
    convention: str,
    start_uncertainty: float | int = 0,
    end_uncertainty: float | int = 0,
    bp_reference_year: int = 1950,
) -> tuple[float, float]:
    """Return an oldest-to-youngest interval widened by stated endpoint uncertainty."""
    if (
        isinstance(bp_reference_year, bool)
        or not isinstance(bp_reference_year, int)
        or bp_reference_year < 1
    ):
        raise ValueError("BP reference year must be a positive CE integer.")
    start_year = year_to_astronomical(start, convention, bp_reference_year)
    end_year = year_to_astronomical(end, convention, bp_reference_year)
    if start_year > end_year:
        raise ValueError("Interval start must be older than or equal to interval end.")
    uncertainties = (start_uncertainty, end_uncertainty)
    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
        for value in uncertainties
    ):
        raise ValueError("Interval uncertainties must be finite, non-negative years.")
    return start_year - float(start_uncertainty), end_year + float(end_uncertainty)


def validate_occupation_chronology(site_id: str, chronology: dict[str, Any]) -> None:
    status = chronology.get("status", "unresolved")
    if status not in {"documented", "needs_review", "unresolved"}:
        raise RegistryContractError(f"{site_id} has an unsupported chronology status.")
    phases = chronology.get("phases")
    if not isinstance(phases, list):
        raise RegistryContractError(f"{site_id} occupation phases must be an array.")
    documented_count = 0
    for phase in phases:
        if not isinstance(phase, dict) or phase.get("status") not in {
            "documented", "candidate", "needs_review", "unresolved"
        }:
            raise RegistryContractError(f"{site_id} has a malformed occupation phase.")
        if phase["status"] != "documented":
            continue
        documented_count += 1
        date_range = phase.get("date_range")
        source = phase.get("source")
        if not isinstance(date_range, dict) or not isinstance(source, dict):
            raise RegistryContractError(
                f"{site_id} documented phases require date bounds and a citation."
            )
        if (
            source.get("citation_status") != "verified"
            or not isinstance(source.get("reference"), str)
            or not source["reference"].strip()
        ):
            raise RegistryContractError(
                f"{site_id} documented phases require a verified source citation."
            )
        if (
            date_range.get("convention") == "cal_yr_BP"
            and "bp_reference_year" not in date_range
        ):
            raise RegistryContractError(
                f"{site_id} cal yr BP phases must preserve their reference year."
            )
        try:
            interval_to_astronomical(
                date_range["start"],
                date_range["end"],
                date_range["convention"],
                date_range.get("start_uncertainty", 0),
                date_range.get("end_uncertainty", 0),
                date_range.get("bp_reference_year", 1950),
            )
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise RegistryContractError(
                f"{site_id} has invalid documented occupation bounds: {exc}"
            ) from exc
    if status == "documented" and not documented_count:
        raise RegistryContractError(
            f"{site_id} cannot have documented chronology without documented phases."
        )
    if status == "documented" and documented_count != len(phases):
        raise RegistryContractError(
            f"{site_id} mixed documented and unresolved phases must use needs_review status."
        )
    if status == "unresolved" and documented_count:
        raise RegistryContractError(
            f"{site_id} documented phases cannot have unresolved chronology status."
        )


def _candidate_regions(site: dict[str, Any], regions: list[dict[str, Any]]) -> list[str]:
    candidates = set(site.get("candidate_region_ids") or [])
    for region in regions:
        bounds = region.get("candidate_bounds") or {}
        lat_bounds, lon_bounds = bounds.get("lat"), bounds.get("lon")
        if (
            isinstance(lat_bounds, list)
            and len(lat_bounds) == 2
            and isinstance(lon_bounds, list)
            and len(lon_bounds) == 2
            and lat_bounds[0] <= site["lat"] <= lat_bounds[1]
            and lon_bounds[0] <= site["lon"] <= lon_bounds[1]
        ):
            candidates.add(region["id"])
    return sorted(candidates)


def load_site_registry() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load canonical sites and expose conservative normalized geography/chronology."""
    errors = validate_crosswalk()
    if errors:
        raise RegistryContractError("Site registry crosswalk failed: " + "; ".join(errors[:5]))

    raw_sites = _read_json(canonical_registry_path())
    region_catalog = _read_json(REGION_CATALOG)
    regions = region_catalog.get("regions", [])
    region_by_id = {region["id"]: region for region in regions}
    sites: list[dict[str, Any]] = []
    seen: set[str] = set()

    for raw in raw_sites:
        site = dict(raw)
        site_id = site.get("site_id")
        if not isinstance(site_id, str) or site_id in seen:
            raise RegistryContractError(f"Missing or duplicate canonical site ID: {site_id!r}")
        seen.add(site_id)
        legacy_id = crosswalk_legacy_id(site_id)
        source = dict(site.get("classification_source") or {})
        old_region_id = site.get("region_id")
        citation_url = source.get("url")
        has_verified_citation = (
            site.get("classification_status") == "verified"
            and source.get("citation_status") == "verified"
            and isinstance(source.get("reference"), str)
            and bool(source["reference"].strip())
            and isinstance(citation_url, str)
            and citation_url.startswith("https://")
        )
        confirmed_region_ids = (
            [old_region_id]
            if has_verified_citation and old_region_id in region_by_id
            else []
        )
        candidate_ids = set(_candidate_regions(site, regions))
        if old_region_id and old_region_id not in confirmed_region_ids:
            candidate_ids.add(old_region_id)
        candidate_ids.difference_update(confirmed_region_ids)
        valid_candidates = sorted(candidate_ids.intersection(region_by_id))
        if confirmed_region_ids:
            geography_status = "confirmed"
        elif valid_candidates:
            geography_status = "candidate"
        else:
            geography_status = "unassigned"
        site["legacy_master_site_id"] = legacy_id
        site["region_id"] = confirmed_region_ids[0] if confirmed_region_ids else None
        site["candidate_region_ids"] = valid_candidates
        site["classification_status"] = (
            "verified" if confirmed_region_ids else "needs_review"
        )
        site["geography"] = {
            "status": geography_status,
            "confirmed_region_ids": confirmed_region_ids,
            "candidate_regions": [
                {
                    "region_id": region_id,
                    "level": region_by_id[region_id]["level"],
                    "evidence_status": "candidate_only",
                    "source": "coarse_coordinate_screening",
                }
                for region_id in valid_candidates
            ],
            "source": source,
            "citation_status": "verified" if confirmed_region_ids else "unverified",
        }

        chronology = site.get("occupation_chronology")
        if not isinstance(chronology, dict):
            chronology = {"status": "unresolved", "phases": []}
        chronology.setdefault("status", "unresolved")
        chronology.setdefault("phases", [])
        validate_occupation_chronology(site_id, chronology)
        site["occupation_chronology"] = chronology
        sites.append(site)

    return sites, region_catalog


def phase_overlaps(
    phase: dict[str, Any],
    convention: str,
    start: float | int,
    end: float | int,
    bp_reference_year: int = 1950,
) -> bool:
    """Check interval overlap on a shared astronomical axis; unresolved phases never match."""
    if phase.get("status") != "documented":
        return False
    interval = phase.get("date_range")
    if not isinstance(interval, dict):
        return False
    phase_convention = interval.get("convention")
    phase_start, phase_end = interval_to_astronomical(
        interval["start"],
        interval["end"],
        phase_convention,
        interval.get("start_uncertainty", 0),
        interval.get("end_uncertainty", 0),
        interval.get("bp_reference_year", 1950),
    )
    filter_start, filter_end = interval_to_astronomical(
        start,
        end,
        convention,
        bp_reference_year=bp_reference_year,
    )
    return phase_start <= filter_end and phase_end >= filter_start


def site_matches_occupation_filter(
    site: dict[str, Any], occupation_filter: dict[str, Any]
) -> bool:
    chronology = site.get("occupation_chronology") or {}
    return any(
        phase_overlaps(
            phase,
            occupation_filter["convention"],
            occupation_filter["start"],
            occupation_filter["end"],
            occupation_filter.get("bp_reference_year", 1950),
        )
        for phase in chronology.get("phases", [])
    )
