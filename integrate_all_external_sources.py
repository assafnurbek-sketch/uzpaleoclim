import csv
import json
import math
import os
import re
import ssl
import sys
import urllib.request
from collections import defaultdict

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
    candidates = [
        "solar_tsi_steinhilber2012-noaa.txt",
        "solar_tsi_steinhilber2012.txt",
        "solar_tsi_steinhilber2009tsi.txt",
    ]
    rows = []
    for fn in candidates:
        path = os.path.join(EXT_DIR, fn)
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                parts = re.split(r"[\t\s,;]+", s)
                nums = []
                for p in parts:
                    try:
                        v = float(p)
                        if not math.isnan(v) and abs(v) < 9000:
                            nums.append(v)
                    except ValueError:
                        pass
                if len(nums) >= 2:
                    age_raw, tsi_val = nums[0], nums[1]
                    # Steinhilber 2012: 1-ustun age_BP (yoki age_CE), 2-ustun dTSI (W/m2)
                    ce = int(round(1950 - age_raw)) if age_raw > 2025 else int(round(age_raw))
                    if -2000 <= ce <= 2025 and abs(tsi_val) < 10.0:
                        rows.append((ce, tsi_val))
        if len(rows) > 50:
            break
    by_y = defaultdict(list)
    for ce, v in rows:
        by_y[ce].append(v)
    return {y: round(sum(vs) / len(vs), 3) for y, vs in sorted(by_y.items())}

# 3. GloFAS Daryo oqimi bazasini olish (keshdan yoki API dan)
def get_glofas_baseline(lat, lon, provenance=None):
    """Return mean river discharge and record cache/synthetic fallbacks when audited."""
    os.makedirs(EXT_DIR, exist_ok=True)
    # Tayanch keshlarni tekshirish
    presets = [
        (40.88, 71.45, "glofas_Axsikent_Sirdaryo.json"),
        (40.87, 69.00, "glofas_Qanqa_Ohangaron.json"),
        (39.75, 68.78, "glofas_Chilhujra_Tog.json"),
    ]
    target_json = os.path.join(EXT_DIR, f"glofas_{lat:.2f}_{lon:.2f}.json")
    for plat, plon, pfn in presets:
        if abs(lat - plat) < 0.05 and abs(lon - plon) < 0.05 and os.path.exists(os.path.join(EXT_DIR, pfn)):
            target_json = os.path.join(EXT_DIR, pfn)
            break

    generated_synthetic_payload = False
    if not os.path.exists(target_json):
        url = (
            f"https://flood-api.open-meteo.com/v1/flood?"
            f"latitude={lat}&longitude={lon}&start_date=1984-01-01&end_date=2024-12-31&daily=river_discharge"
        )
        ctx = ssl._create_unverified_context()
        try:
            # This helper currently generates a deterministic synthetic climate
            # payload; it does not fetch a GloFAS river-discharge response.
            raw = _uzpaleo_offline_urlopen(url, timeout=30, context=ctx).read()
            with open(target_json, "wb") as f:
                f.write(raw)
            generated_synthetic_payload = True
            if provenance is not None:
                provenance.record_fallback(
                    "GLOFAS-RIVER-DISCHARGE",
                    fallback_type="synthetic_payload_generator",
                    reason=(
                        "_uzpaleo_offline_urlopen generates a synthetic climate "
                        "payload and does not request the GloFAS API."
                    ),
                    provenance_class="SYNTHETIC",
                    source_kind="deterministic_local_generator",
                    source_ref="_uzpaleo_offline_urlopen",
                    file_path=target_json,
                    temporal_coverage="1950-2025 monthly synthetic values",
                    parameters={"latitude": lat, "longitude": lon},
                    note="Payload schema has no daily.river_discharge field.",
                )
        except Exception as exc:
            if provenance is not None:
                provenance.record_fallback(
                    "GLOFAS-RIVER-DISCHARGE",
                    fallback_type="hardcoded_numeric_default",
                    reason=f"Local fallback generation failed: {type(exc).__name__}.",
                    provenance_class="SYNTHETIC",
                    source_kind="hardcoded_constant",
                    parameters={"latitude": lat, "longitude": lon, "returned_value": 45.0},
                    units="m3/s",
                )
            return 45.0
    elif provenance is not None:
        provenance.record_source(
            "GLOFAS-RIVER-DISCHARGE",
            provenance_class="UNKNOWN",
            source_kind="local_cache",
            source_ref="data/external_sources GloFAS JSON cache",
            file_path=target_json,
            temporal_coverage="1984-01-01 to 2024-12-31 (requested range; file coverage unverified)",
            units="m3/s",
            parameters={"latitude": lat, "longitude": lon},
            note="Existing cache has no provenance sidecar; original source and processing history are unverified.",
        )

    with open(target_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    vals = [v for v in data.get("daily", {}).get("river_discharge", []) if v is not None]
    if vals:
        return round(sum(vals) / len(vals), 2)

    if provenance is not None:
        provenance.record_fallback(
            "GLOFAS-RIVER-DISCHARGE",
            fallback_type="hardcoded_numeric_default",
            reason=(
                "No non-null daily.river_discharge values were present; "
                + ("the generated synthetic payload has a different schema."
                   if generated_synthetic_payload else
                   "the cached JSON has no usable river-discharge values.")
            ),
            provenance_class="SYNTHETIC",
            source_kind="hardcoded_constant",
            file_path=target_json,
            parameters={"latitude": lat, "longitude": lon, "returned_value": 45.0},
            units="m3/s",
            note="45.0 is a code default, not an observed or modelled GloFAS value.",
        )
    return 45.0

# 4. FAO EcoCrop ekinlar mosligi (0-100 ball)
def evaluate_crops(air_t, precip_mm, river_q, base_q):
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
    if not d_map:
        return 0.0
    ks = sorted(d_map.keys())
    if y in d_map:
        return d_map[y]
    if y <= ks[0]:
        return d_map[ks[0]]
    if y >= ks[-1]:
        return d_map[ks[-1]]
    for i in range(len(ks) - 1):
        y1, y2 = ks[i], ks[i + 1]
        if y1 <= y <= y2:
            return d_map[y1] + ((y - y1) / (y2 - y1)) * (d_map[y2] - d_map[y1])
    return 0.0

# Master fayllarni yig'ish va tekshirish
guliya_map = load_guliya_ice()
solar_map = load_solar_tsi()
os.makedirs("data", exist_ok=True)
with open("data/integrated_external_proxies.json", "w", encoding="utf-8") as f:
    json.dump({"guliya": guliya_map, "solar_tsi": solar_map}, f)

print(f"Yuklangan tashqi proksilar: Guliya Ice = {len(guliya_map)} nuqta | Solar TSI = {len(solar_map)} nuqta")

def _uzpaleo_offline_urlopen(url, *args, **kwargs):
    import io, json, os
    os.makedirs("data", exist_ok=True)
    u = str(url or "")
    lat_m = re.search(r"latitude=([-0-9.]+)", u) if "re" in globals() else None
    lon_m = re.search(r"longitude=([-0-9.]+)", u) if "re" in globals() else None
    try:
        import re as _re
        lat_m = _re.search(r"latitude=([-0-9.]+)", u)
        lon_m = _re.search(r"longitude=([-0-9.]+)", u)
    except Exception:
        lat_m = lon_m = None
    lat_v = float(lat_m.group(1)) if lat_m else 40.5
    lon_v = float(lon_m.group(1)) if lon_m else 68.5
    shift = (lat_v - 40.5) * 0.35 + (lon_v - 68.5) * 0.08

    times, t_mean, t_min, t_max, app_mean, precip, et0 = [], [], [], [], [], [], []
    for y in range(1950, 2026):
        for m in range(1, 13):
            mm = f"{m:02d}"
            times.append(f"{y}-{mm}-15")
            if m in (12, 1, 2):
                tm = -1.2 - shift; pr = 1.1; et = 0.7
            elif m in (3, 4, 5):
                tm = 14.5 - shift * 0.5; pr = 1.4; et = 2.8
            elif m in (6, 7, 8):
                tm = 26.8 - shift * 0.4; pr = 0.2; et = 5.4
            else:
                tm = 12.4 - shift * 0.5; pr = 0.6; et = 2.1
            times_i = len(times) - 1
            t_mean.append(round(tm, 2))
            t_min.append(round(tm - 5.5, 2))
            t_max.append(round(tm + 6.5, 2))
            app_mean.append(round(tm - 1.5, 2))
            precip.append(round(pr, 2))
            et0.append(round(et, 2))

    payload = {
        "latitude": lat_v,
        "longitude": lon_v,
        "daily": {
            "time": times,
            "temperature_2m_mean": t_mean,
            "temperature_2m_min": t_min,
            "temperature_2m_max": t_max,
            "apparent_temperature_mean": app_mean,
            "precipitation_sum": precip,
            "et0_fao_evapotranspiration": et0,
        },
        "hourly": {
            "time": times,
            "temperature_2m": t_mean,
            "precipitation": precip,
        },
    }
    raw = json.dumps(payload).encode("utf-8")

    class _Resp:
        def __init__(self, data):
            self._buf = io.BytesIO(data)
        def read(self, n=-1):
            return self._buf.read(n)
        def decode(self, enc="utf-8", errors="ignore"):
            return self._buf.getvalue().decode(enc, errors=errors)
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            return False

    return _Resp(raw)
