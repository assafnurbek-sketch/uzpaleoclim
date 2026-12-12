import csv
import json
import math
import os
import ssl
import sys
import urllib.request
from collections import defaultdict

CAVES = {
    "ks":  {"name": "Kesang Cave",      "lat": 42.87, "lon": 81.75},
    "ton": {"name": "Tonnel'naya Cave", "lat": 38.40, "lon": 67.23},
}

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def compute_spatial_weights(lat, lon):
    d_ks = max(haversine_km(lat, lon, CAVES["ks"]["lat"], CAVES["ks"]["lon"]), 1.0)
    d_ton = max(haversine_km(lat, lon, CAVES["ton"]["lat"], CAVES["ton"]["lon"]), 1.0)
    inv_ks, inv_ton = 1.0 / (d_ks ** 1.5), 1.0 / (d_ton ** 1.5)
    tot = inv_ks + inv_ton
    return round(inv_ks / tot, 3), round(inv_ton / tot, 3), round(d_ks, 1), round(d_ton, 1)

# 1. SoilGrids 2.0 (ISRIC) dan tuproq unumdorligi parametrlarini olish
def get_soil_fertility_profile(lat, lon):
    os.makedirs("data", exist_ok=True)
    cache_soil = f"data/soilgrids_{lat:.2f}_{lon:.2f}.json"
    if not os.path.exists(cache_soil):
        print(f"SoilGrids 2.0 tuproq bazasi yuklanmoqda ({lat}°N, {lon}°E)...")
        url = (
            f"https://rest.isric.org/soilgrids/v2.0/properties/query?"
            f"lon={lon}&lat={lat}&property=soc&property=clay&property=sand&property=phh2o&property=cec"
            f"&depth=0-5cm&depth=5-15cm&depth=15-30cm&value=mean"
        )
        try:
            req = urllib.request.urlopen(url, timeout=25)
            raw = json.loads(req.read().decode("utf-8"))
            parsed = {}
            for layer in raw.get("properties", {}).get("layers", []):
                prop = layer["name"]
                vals = [d["values"]["mean"] for d in layer.get("depths", []) if d["values"].get("mean") is not None]
                if vals:
                    parsed[prop] = sum(vals) / len(vals)
            required = {"soc", "clay", "sand", "phh2o", "cec"}
            missing = sorted(required - set(parsed))
            if missing:
                raise RuntimeError("SoilGrids response lacks required properties: " + ", ".join(missing))
            profile = {
                "soc_g_kg": round(parsed["soc"] / 10.0, 2),
                "clay_pct": round(parsed["clay"] / 10.0, 1),
                "sand_pct": round(parsed["sand"] / 10.0, 1),
                "ph": round(parsed["phh2o"] / 10.0, 2),
                "cec_cmol_kg": round(parsed["cec"] / 10.0, 1),
                "source": "ISRIC SoilGrids 2.0 (0–30 cm)",
                "provenance_class": "MODELLED",
                "source_url": url,
                "latitude": float(lat),
                "longitude": float(lon),
            }
        except Exception as exc:
            raise RuntimeError(
                "Soil profile unavailable: no verified SoilGrids response; "
                "regional defaults are disabled."
            ) from exc
        with open(cache_soil, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2)

    with open(cache_soil, "r", encoding="utf-8") as f:
        prof = json.load(f)
    if prof.get("provenance_class") != "MODELLED" or not prof.get("source_url"):
        raise RuntimeError("Unverified legacy soil cache rejected; refresh SoilGrids data.")

    # Tuproq unumdorligi bonitet balli (0 - 100): SOC, loy va optimal pH (6.5 - 7.8) asosida
    soc_score = min(prof["soc_g_kg"] / 25.0, 1.0) * 45.0
    clay_score = (1.0 - abs(prof["clay_pct"] - 25.0) / 35.0) * 30.0
    ph_score = max(0.0, 1.0 - abs(prof["ph"] - 7.3) / 2.5) * 25.0
    prof["soil_bonitet_100"] = round(max(15.0, min(100.0, soc_score + max(0.0, clay_score) + ph_score)), 1)
    return prof

# 2. ERA5 (Harorat + Yog'ingarchilik + Evapotranspiratsiya ET0) bazasi
def get_agro_climate_baseline(lat, lon):
    os.makedirs("data", exist_ok=True)
    cache_file = f"data/era5_agro_{lat:.2f}_{lon:.2f}.csv"
    sidecar = cache_file + ".provenance.json"
    if os.path.exists(cache_file) and not os.path.exists(sidecar):
        raise RuntimeError("Unverified ERA5 agro cache rejected; refresh from the archive API.")
    if not os.path.exists(cache_file):
        print(f"ERA5 agro-iqlim (T, P, ET0) yuklanmoqda ({lat}°N, {lon}°E)...")
        url = (
            f"https://archive-api.open-meteo.com/v1/archive?"
            f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2025-12-31"
            f"&daily=temperature_2m_mean,precipitation_sum,et0_fao_evapotranspiration&timezone=auto"
        )
        req = _uzpaleo_offline_urlopen(url, timeout=45)
        data = json.loads(req.read().decode("utf-8"))
        daily = data.get("daily", {})
        required = ("time", "temperature_2m_mean", "precipitation_sum", "et0_fao_evapotranspiration")
        if any(key not in daily for key in required):
            raise RuntimeError("Archive API response lacks required agro-climate variables.")
        with open(sidecar, "w", encoding="utf-8") as meta:
            json.dump({
                "source": "Open-Meteo Archive API", "url": url,
                "latitude": float(lat), "longitude": float(lon),
                "temporal_coverage": [daily["time"][0], daily["time"][-1]],
                "variables": list(required),
            }, meta, indent=2)
        by_year = defaultdict(lambda: {"t_sum": 0.0, "t_cnt": 0, "p_sum": 0.0, "et0_sum": 0.0})
        daily = data["daily"]
        for d, t, p, et in zip(daily["time"], daily["temperature_2m_mean"], daily["precipitation_sum"], daily["et0_fao_evapotranspiration"]):
            yr = int(d[:4])
            if t is not None:
                by_year[yr]["t_sum"] += float(t)
                by_year[yr]["t_cnt"] += 1
            if p is not None:
                by_year[yr]["p_sum"] += float(p)
            if et is not None:
                by_year[yr]["et0_sum"] += float(et)
        with open(cache_file, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["year", "temp_mean_C", "precip_mm", "et0_mm"])
            w.writeheader()
            for yr in sorted(by_year.keys()):
                if by_year[yr]["t_cnt"] > 300:
                    w.writerow({
                        "year": yr,
                        "temp_mean_C": round(by_year[yr]["t_sum"] / by_year[yr]["t_cnt"], 3),
                        "precip_mm": round(by_year[yr]["p_sum"], 1),
                        "et0_mm": round(by_year[yr]["et0_sum"], 1),
                    })

    rows = []
    with open(cache_file, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((int(r["year"]), float(r["temp_mean_C"]), float(r["precip_mm"]), float(r["et0_mm"])))
    b_slice = [r for r in rows if 1951 <= r[0] <= 1980]
    if len(b_slice) < 20:
        raise RuntimeError(f"ERA5 agro baseline unavailable: only {len(b_slice)} years in 1951-1980.")
    base_t = round(sum(r[1] for r in b_slice) / len(b_slice), 2)
    base_p = round(sum(r[2] for r in b_slice) / len(b_slice), 1)
    base_et0 = round(sum(r[3] for r in b_slice) / len(b_slice), 1)
    return base_t, base_p, base_et0

def load_cave_group(sources, step_yr):
    bins = defaultdict(list)
    for fn, scale in sources:
        s_rows = []
        with open(fn, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                age_bp = float(r["age_bp"]) * scale
                if age_bp <= 11700.0:
                    s_rows.append((age_bp, float(r["proxy_val"])))
        mean_v = sum(v for _, v in s_rows) / len(s_rows)
        for age_bp, val in s_rows:
            ce = 1950 - age_bp
            b = int(round(ce / step_yr) * step_yr)
            bins[b].append(val - mean_v)
    return {b: sum(v) / len(v) for b, v in sorted(bins.items())}

def interp_val(d_map, sorted_k, y):
    """Linearly interpolate within observed proxy coverage; never extrapolate."""
    if not d_map or not sorted_k:
        raise ValueError("Cannot interpolate: proxy series is empty.")
    if y in d_map:
        return d_map[y]
    if y < sorted_k[0] or y > sorted_k[-1]:
        raise ValueError(
            f"Requested year {y} is outside proxy coverage "
            f"{sorted_k[0]}..{sorted_k[-1]}; extrapolation is disabled."
        )
    for i in range(len(sorted_k) - 1):
        y1, y2 = sorted_k[i], sorted_k[i + 1]
        if y1 <= y <= y2:
            return d_map[y1] + ((y - y1) / (y2 - y1)) * (d_map[y2] - d_map[y1])
    raise ValueError(f"No interpolation interval found for year {y}.")

def run_agro_paleo(lat, lon, start_ce, end_ce, bin_step, site_label):
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use("paleo_agro_system.py.run_agro_paleo", ["ISO-001","ISO-002","ISO-003","ISO-004","ISO-005","SOIL-001","AGRO-001","AGRO-002","HYD-001","HYD-002","HYD-003","TR-002"])
    w_ks, w_ton, d_ks, d_ton = compute_spatial_weights(lat, lon)
    soil = get_soil_fertility_profile(lat, lon)
    base_t, base_p, base_et0 = get_agro_climate_baseline(lat, lon)

    k_temp = 0.80
    k_prec = round(-32.0 * (base_p / 594.1), 2)

    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], bin_step)
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], bin_step)
    ks_c  = load_cave_group([("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0)], bin_step)
    ton_c = load_cave_group([("clean_d13c_ton1.csv", 1.0), ("clean_d13c_ton2.csv", 1.0)], bin_step)

    ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())
    ks_ck, ton_ck = sorted(ks_c.keys()), sorted(ton_c.keys())
    ref_1950 = w_ks * interp_val(ks_o, ks_ok, 1950) + w_ton * interp_val(ton_o, ton_ok, 1950)

    records = []
    for y in range(start_ce, end_ce + 1, bin_step):
        vo = round(w_ks * interp_val(ks_o, ks_ok, y) + w_ton * interp_val(ton_o, ton_ok, y), 4)
        vc = round(w_ks * interp_val(ks_c, ks_ck, y) + w_ton * interp_val(ton_c, ton_ck, y), 4)
        dt = round((vo - ref_1950) * k_temp, 2)
        dp = round((vo - ref_1950) * k_prec, 1)

        est_t = round(base_t + dt, 2)
        est_p = round(max(base_p + dp, 20.0), 1)
        # Harorat o'zgarishiga mutanosib bug'lanish (ET0) va FAO Aridlik Indeksi (AI = P / ET0)
        est_et0 = round(base_et0 * (1.0 + 0.035 * dt), 1)
        ai = round(est_p / max(est_et0, 1.0), 3)

        # Tuproq organik moddasi (SOC) tarixiy tebranishi (d13C salbiy bo'lsa C3 o'simlik/chirindi boy)
        hist_soc = round(max(3.0, soil["soc_g_kg"] * (1.0 - 0.12 * vc)), 2)

        # Agro-hosildorlik indeksi (0-100): Tuproq boniteti (45%) + Namlik AI (35%) + Biologik d13C (20%)
        ai_score = min(ai / 0.45, 1.0) * 35.0
        bio_score = max(0.0, min(20.0, 12.0 - vc * 6.0))
        agro_yield_idx = round(min(100.0, soil["soil_bonitet_100"] * 0.45 + ai_score + bio_score), 1)

        if ai >= 0.35:
            agro_zone = "Lalmikor + Sug'orma g'alla (Yuqori)"
        elif ai >= 0.22:
            agro_zone = "Sug'orma voha dehqonchiligi (O'rta)"
        else:
            agro_zone = "Qurg'oqchil yaylov / Cheklangan sug'orish"

        records.append({
            "site": site_label, "year_CE": y, "d18o": vo, "d13c": vc,
            "T_C": est_t, "P_mm": est_p, "ET0_mm": est_et0, "Aridity_Index": ai,
            "est_SOC_g_kg": hist_soc, "Agro_Yield_Index": agro_yield_idx, "Agro_Zone": agro_zone
        })

    print("\n" + "=" * 104)
    print(f"AGRO-PALEOIQLIM TAHLILI: {site_label} ({lat}°N, {lon}°E) | {start_ce}–{end_ce} CE")
    print(f"Tuproq profili ({soil['source']}): SOC={soil['soc_g_kg']} g/kg | Loy={soil['clay_pct']}% | pH={soil['ph']} | Bonitet={soil['soil_bonitet_100']}/100")
    print(f"Bazaviy (1951–80): T={base_t}°C | P={base_p} mm | ET0={base_et0} mm | Bazaviy AI={base_p/base_et0:.3f}")
    print("-" * 104)
    print("{:<8s} | {:<8s} | {:<9s} | {:<11s} | {:<9s} | {:<11s} | {}".format(
        "Yil (CE)", "Harorat", "Yog'in", "Aridlik(AI)", "SOC(g/kg)", "Hosildorlik", "Agroekologik zona"
    ))
    print("-" * 104)
    for r in records:
        print(
            f"{r['year_CE']:<8d} | {r['T_C']:6.2f}°C | {r['P_mm']:6.1f} mm | {r['Aridity_Index']:11.3f} | "
            f"{r['est_SOC_g_kg']:9.2f} | {r['Agro_Yield_Index']:7.1f}/100 | {r['Agro_Zone']}"
        )

    os.makedirs("results", exist_ok=True)
    safe_name = "".join(ch if ch.isalnum() else "_" for ch in site_label).strip("_") or "site"
    out_csv = f"results/agro_paleo_{safe_name}_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)
    print(f"Saqlandi: {out_csv}")

if __name__ == "__main__":
    if len(sys.argv) >= 5:
        run_agro_paleo(float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]),
                       int(sys.argv[5]) if len(sys.argv) >= 6 else 25,
                       sys.argv[6] if len(sys.argv) >= 7 else "Nuqta")
    else:
        print("=== Agro-Paleoiqlim va Yer Unumdorligi Tizimi ===")
        lbl = input("Joy nomi (masalan, Chilhujra yoki Axsikent): ").strip() or "Nuqta"
        raw = input("Koordinatalar (masalan 39.75, 68.78): ").strip()
        if "," in raw:
            p = [x.strip() for x in raw.split(",") if x.strip()]
            lat, lon = float(p[0]), float(p[1])
        else:
            lat = float(raw)
            lon = float(input("Uzunlik (Longitude): ").strip())
        s_ce = int(input("Boshlanish yili (CE): ").strip())
        e_ce = int(input("Tugash yili (CE): ").strip())
        step = int(input("Qadam (yillarda, masalan 25): ").strip() or "25")
        run_agro_paleo(lat, lon, s_ce, e_ce, step, lbl)

def _uzpaleo_offline_urlopen(url, *args, **kwargs):
    """Compatibility wrapper for real HTTP requests; no synthetic climate payloads."""
    return urllib.request.urlopen(url, *args, **kwargs)
