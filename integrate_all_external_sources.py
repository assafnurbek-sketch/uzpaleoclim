import csv
import hashlib
import json
import math
import os
import re
import ssl
import sys
import urllib.request
from collections import defaultdict

from uzpac.science.formula_policy import require_scientific_formula_use

EXT_DIR = "data/external_sources"

# 1. Guliya Ice Core (.txt) faylini avtomatik o'qish
def load_guliya_ice():
    candidates = [
        "guliya_ice_2437_guliya2015_raw_d180_dex.txt",
        "guliya_ice_2437_guliya2015_100yavgs_d180_dex.txt",
        "guliya_ice_2437_guliya-d18o.txt",
        "guliya_ice_2437_guliya1997.txt",
    ]
    rows = []
    for fn in candidates:
        path = os.path.join(EXT_DIR, fn)
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or s.startswith("Age") or s.startswith("Year"):
                    continue
                parts = re.split(r"[\t\s,;]+", s)
                nums = []
                for p in parts:
                    try:
                        v = float(p)
                        if not math.isnan(v) and abs(v) < 900:
                            nums.append(v)
                    except ValueError:
                        pass
                if len(nums) >= 2:
                    age_raw, val = nums[0], nums[1]
                    # Agar age > 2026 bo'lsa BP (1950 - age), aks holda CE yoki kyr BP
                    if 0 <= age_raw <= 12.0:
                        ce = int(round(1950 - age_raw * 1000.0))
                    elif age_raw > 2026:
                        ce = int(round(1950 - age_raw))
                    else:
                        ce = int(round(age_raw))
                    if -2000 <= ce <= 2025:
                        rows.append((ce, val))
        if len(rows) > 30:
            break
    if not rows:
        return {}
    mean_v = sum(v for _, v in rows) / len(rows)
    by_y = defaultdict(list)
    for ce, v in rows:
        by_y[ce].append(v - mean_v)
    return {y: round(sum(vs) / len(vs), 4) for y, vs in sorted(by_y.items())}

# 2. Steinhilber 2012 Quyosh TSI (.txt) faylini avtomatik o'qish
def load_solar_tsi():
    """Read the NOAA Steinhilber file by its named age_calBP and TSI columns."""
    import os
    import csv

    candidates = [
        "solar_tsi_steinhilber2012-noaa.txt",
        "solar_tsi_steinhilber2012.txt",
        "solar_tsi_steinhilber2009tsi.txt",
    ]
    for filename in candidates:
        path = os.path.join(EXT_DIR, filename)
        if not os.path.isfile(path):
            continue
        header = None
        rows = defaultdict(list)
        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                fields = line.split()
                if header is None:
                    normalized = [field.strip().lower() for field in fields]
                    if "tsi" in normalized and any("age" in field for field in normalized):
                        header = normalized
                        continue
                    # Legacy two-column files are not accepted without a documented header.
                    raise ValueError(f"Solar proxy file has no recognized named header: {path}")
                if len(fields) != len(header):
                    continue
                record = dict(zip(header, fields))
                age_key = next((key for key in header if "age" in key), None)
                if age_key is None or "tsi" not in record:
                    raise ValueError(f"Solar proxy file lacks age and TSI columns: {path}")
                try:
                    age_bp = float(record[age_key])
                    tsi_value = float(record["tsi"])
                except ValueError:
                    continue
                if not math.isfinite(age_bp) or not math.isfinite(tsi_value):
                    continue
                if abs(tsi_value) >= 10.0:
                    continue
                year_ce = int(round(1950 - age_bp))
                if -2000 <= year_ce <= 2025:
                    rows[year_ce].append(tsi_value)
        if rows:
            return {year: round(sum(values) / len(values), 4) for year, values in sorted(rows.items())}
    return {}

# 3. GloFAS Daryo oqimi bazasini olish (keshdan yoki API dan)
def get_glofas_baseline(lat, lon, provenance=None):
    """Return discharge only from a source- and content-verified GloFAS cache."""
    target_json = os.path.join(EXT_DIR, f"glofas_{lat:.2f}_{lon:.2f}.json")
    sidecar = target_json + ".provenance.json"
    if not os.path.isfile(target_json) or not os.path.isfile(sidecar):
        reason = "Verified GloFAS cache and provenance sidecar are required; synthetic and 45 m3/s defaults are disabled."
        if provenance is not None:
            provenance.record_missing("GLOFAS-RIVER-DISCHARGE", reason=reason)
        raise RuntimeError(reason)

    with open(sidecar, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    required_metadata = (
        "source_url", "product", "version", "retrieved_utc",
        "latitude", "longitude", "units", "temporal_coverage", "file_sha256",
    )
    missing_metadata = [key for key in required_metadata if metadata.get(key) in (None, "")]
    if missing_metadata:
        raise RuntimeError(
            "GloFAS cache rejected: provenance sidecar lacks required fields: "
            + ", ".join(missing_metadata)
        )
    if metadata.get("source") not in {"GloFAS", "GloFAS-ERA5"}:
        raise RuntimeError("GloFAS cache rejected: sidecar does not identify a recognized GloFAS source.")
    if not str(metadata["source_url"]).startswith("https://"):
        raise RuntimeError("GloFAS cache rejected: source_url must be an HTTPS source URL.")
    if "glofas" not in str(metadata["product"]).lower():
        raise RuntimeError("GloFAS cache rejected: product metadata does not identify GloFAS.")
    if metadata.get("units") not in {"m3/s", "m^3 s-1"}:
        raise RuntimeError("GloFAS cache rejected: discharge units are missing or unsupported.")
    if abs(float(metadata["latitude"]) - float(lat)) > 0.05 or abs(float(metadata["longitude"]) - float(lon)) > 0.05:
        raise RuntimeError("GloFAS cache rejected: sidecar coordinates do not match requested site.")
    coverage = metadata.get("temporal_coverage")
    if not isinstance(coverage, list) or len(coverage) != 2 or not all(coverage):
        raise RuntimeError("GloFAS cache rejected: temporal coverage must contain start and end dates.")

    digest = hashlib.sha256()
    with open(target_json, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    if metadata.get("file_sha256") != digest.hexdigest():
        raise RuntimeError("GloFAS cache rejected: file SHA-256 does not match provenance sidecar.")

    with open(target_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    if data.get("daily_units", {}).get("river_discharge") not in {"m³/s", "m3/s", "m^3 s-1"}:
        raise RuntimeError("GloFAS cache rejected: JSON discharge units are missing or unsupported.")
    if data.get("latitude") is None or data.get("longitude") is None:
        raise RuntimeError("GloFAS cache rejected: JSON coordinate metadata is missing.")
    if abs(float(data["latitude"]) - float(lat)) > 0.05 or abs(float(data["longitude"]) - float(lon)) > 0.05:
        raise RuntimeError("GloFAS cache rejected: JSON coordinates do not match requested site.")

    daily = data.get("daily", {})
    times = daily.get("time", [])
    discharge = daily.get("river_discharge", [])
    if not times or len(times) != len(discharge):
        raise RuntimeError("GloFAS cache rejected: daily dates and discharge arrays are empty or inconsistent.")
    if coverage != [times[0], times[-1]]:
        raise RuntimeError("GloFAS cache rejected: temporal coverage does not match daily date range.")
    vals = [float(v) for v in discharge if v is not None]
    if not vals or any(not math.isfinite(v) or v < 0 for v in vals):
        raise RuntimeError("GloFAS cache rejected: no valid non-negative daily discharge values.")
    if provenance is not None:
        provenance.record_source(
            "GLOFAS-RIVER-DISCHARGE", provenance_class="EXTERNAL_DATA",
            source_kind="verified_local_cache", source_ref=metadata["source_url"],
            file_path=target_json, version=str(metadata["version"]), units="m3/s",
            temporal_coverage=coverage,
            parameters={"latitude": lat, "longitude": lon, "product": metadata["product"]},
            note="Source URL, product/version, coordinates, temporal coverage and file SHA-256 validated.",
        )
    return round(sum(vals) / len(vals), 2)

# 4. FAO EcoCrop ekinlar mosligi (0-100 ball)
def evaluate_crops(air_t, precip_mm, river_q, base_q):
    require_scientific_formula_use(["HYD-002", "HYD-003", "AGRO-002"])
    # Sug'orish koeffitsienti (daryo oqimi yuqori bo'lsa sun'iy sug'orish yog'in yetishmovchiligini qoplaydi)
    irrig_bonus = min(35.0, (river_q / max(base_q, 1.0)) * 22.0)

    def score_crop(t_opt, p_req, needs_heavy_water=False):
        t_fit = max(0.0, 1.0 - abs(air_t - t_opt) / 11.0) * 50.0
        eff_water = precip_mm + (river_q * 1.4 if needs_heavy_water else irrig_bonus * 6.0)
        w_fit = min(eff_water / p_req, 1.0) * 50.0
        return round(min(100.0, t_fit + w_fit), 1)

    wheat = score_crop(16.5, 420.0, False)
    barley = score_crop(15.0, 350.0, False)
    rice = score_crop(22.0, 950.0, True)
    grape = score_crop(19.0, 460.0, False)
    best = max([("Bug'doy", wheat), ("Arpa", barley), ("Sholi", rice), ("Uzum", grape)], key=lambda x: x[1])
    return wheat, barley, rice, grape, f"{best[0]} ({best[1]})"

def interp_series(d_map, y):
    """Interpolate within proxy coverage only; missing/out-of-range data are errors."""
    if not d_map:
        raise ValueError("Cannot interpolate an empty external proxy series.")
    ks = sorted(d_map.keys())
    if y in d_map:
        return d_map[y]
    if y < ks[0] or y > ks[-1]:
        raise ValueError(
            f"Requested year {y} is outside proxy coverage {ks[0]}..{ks[-1]}; "
            "extrapolation is disabled."
        )
    for i in range(len(ks) - 1):
        y1, y2 = ks[i], ks[i + 1]
        if y1 <= y <= y2:
            return d_map[y1] + ((y - y1) / (y2 - y1)) * (d_map[y2] - d_map[y1])
    raise ValueError(f"No interpolation interval found for year {y}.")

# Explicit CLI-only cache builder. Importing this module must remain read-only.
if __name__ == "__main__":
    guliya_map = load_guliya_ice()
    solar_map = load_solar_tsi()
    os.makedirs("data", exist_ok=True)
    with open("data/integrated_external_proxies.json", "w", encoding="utf-8") as f:
        json.dump({"guliya": guliya_map, "solar_tsi": solar_map}, f)
    print(
        f"Yuklangan tashqi proksilar: Guliya Ice = {len(guliya_map)} nuqta | "
        f"Solar TSI = {len(solar_map)} nuqta"
    )

def _uzpaleo_offline_urlopen(url, *args, **kwargs):
    """Compatibility wrapper for real HTTP requests; no local synthetic payloads."""
    from urllib.request import urlopen
    return urlopen(url, *args, **kwargs)
