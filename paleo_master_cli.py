from integrate_all_external_sources import load_guliya_ice, load_solar_tsi, get_glofas_baseline, evaluate_crops, interp_series
import csv
import json
import math
import os
import ssl
import sys
import urllib.request
from collections import defaultdict

PROXIES = {
    "ks":  {"name": "Kesang Cave",      "lat": 42.87, "lon": 81.75},
    "ton": {"name": "Tonnel'naya Cave", "lat": 38.40, "lon": 67.23},
    "iss": {"name": "Issiqko'l Basin",  "lat": 42.45, "lon": 77.25},
}

NATURAL_FORCING = [
    (-200, 0.02, 0.10), (1, 0.01, 0.25), (150, 0.02, 0.30), (250, 0.08, -0.20),
    (300, 0.03, -0.10), (330, 0.02, 0.15), (350, 0.11, -0.35), (370, 0.07, -0.25),
    (400, 0.03, -0.05), (450, 0.09, -0.30), (536, 0.45, -0.85), (550, 0.22, -0.65),
    (600, 0.04, -0.10), (800, 0.02, 0.20), (950, 0.01, 0.45), (1100, 0.02, 0.40),
    (1257, 0.55, -0.50), (1450, 0.14, -0.75), (1650, 0.12, -0.95), (1815, 0.48, -0.45),
    (1950, 0.02, 0.20),
]

def interp_forcing(yr):
    if yr <= NATURAL_FORCING[0][0]:
        return NATURAL_FORCING[0][1:]
    if yr >= NATURAL_FORCING[-1][0]:
        return NATURAL_FORCING[-1][1:]
    for i in range(len(NATURAL_FORCING) - 1):
        y1, v1, s1 = NATURAL_FORCING[i]
        y2, v2, s2 = NATURAL_FORCING[i + 1]
        if y1 <= yr <= y2:
            t = (yr - y1) / (y2 - y1)
            return round(v1 + t * (v2 - v1), 3), round(s1 + t * (s2 - s1), 3)
    return 0.02, 0.0

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def compute_weights(lat, lon):
    d_ks = max(haversine_km(lat, lon, PROXIES["ks"]["lat"], PROXIES["ks"]["lon"]), 1.0)
    d_ton = max(haversine_km(lat, lon, PROXIES["ton"]["lat"], PROXIES["ton"]["lon"]), 1.0)
    d_iss = max(haversine_km(lat, lon, PROXIES["iss"]["lat"], PROXIES["iss"]["lon"]), 1.0)
    w1, w2, w3 = 1.0 / (d_ks ** 1.5), 1.0 / (d_ton ** 1.5), 0.65 / (d_iss ** 1.5)
    s = w1 + w2 + w3
    return round(w1 / s, 3), round(w2 / s, 3), round(w3 / s, 3)

def get_soil_profile(lat, lon):
    os.makedirs("data", exist_ok=True)
    cache_soil = f"data/soilgrids_{lat:.2f}_{lon:.2f}.json"
    expected_source = "ISRIC_SoilGrids_v2"
    profile = None

    if os.path.isfile(cache_soil):
        try:
            with open(cache_soil, "r", encoding="utf-8") as f:
                cached = json.load(f)
            metadata = cached.get("_metadata", {}) if isinstance(cached, dict) else {}
            if (
                metadata.get("source") == expected_source
                and metadata.get("provenance_class") == "MODELLED"
                and metadata.get("synthetic") is False
            ):
                profile = cached
        except (OSError, ValueError, TypeError):
            profile = None

    if profile is None:
        url = (
            f"https://rest.isric.org/soilgrids/v2.0/properties/query?"
            f"lon={lon}&lat={lat}&property=soc&property=clay&property=phh2o"
            f"&depth=0-5cm&depth=5-15cm&depth=15-30cm&value=mean"
        )
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "UzPaC-Paleoclimate-Platform/1.0"}
            )
            with urllib.request.urlopen(
                request, timeout=20, context=ssl.create_default_context()
            ) as response:
                raw = json.loads(response.read().decode("utf-8"))

            parsed = {}
            for layer in raw.get("properties", {}).get("layers", []):
                values = [
                    depth.get("values", {}).get("mean")
                    for depth in layer.get("depths", [])
                    if depth.get("values", {}).get("mean") is not None
                ]
                if values:
                    parsed[layer["name"]] = sum(float(value) for value in values) / len(values)

            required = ("soc", "clay", "phh2o")
            if any(name not in parsed for name in required):
                raise ValueError("SoilGrids response does not contain SOC, clay and pH estimates.")

            profile = {
                "soc_g_kg": round(parsed["soc"] / 10.0, 2),
                "clay_pct": round(parsed["clay"] / 10.0, 1),
                "ph": round(parsed["phh2o"] / 10.0, 2),
                "source": expected_source,
                "provenance_class": "MODELLED",
                "_metadata": {
                    "source": expected_source,
                    "provenance_class": "MODELLED",
                    "depth_intervals": ["0-5cm", "5-15cm", "15-30cm"],
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "synthetic": False,
                    "note": "Contemporary gridded soil estimate; not a direct observation of ancient soil."
                }
            }
            with open(cache_soil, "w", encoding="utf-8") as f:
                json.dump(profile, f, ensure_ascii=False, indent=2)
        except Exception:
            profile = None

    if profile is None:
        return {
            "soc_g_kg": None, "clay_pct": None, "ph": None, "bonitet": None,
            "source": "Unavailable", "provenance_class": "UNAVAILABLE",
            "method": "No verified SoilGrids profile available; no default soil values were fabricated."
        }

    soc, clay, ph = profile.get("soc_g_kg"), profile.get("clay_pct"), profile.get("ph")
    if soc is None or clay is None or ph is None:
        return {
            "soc_g_kg": soc, "clay_pct": clay, "ph": ph, "bonitet": None,
            "source": "Unavailable", "provenance_class": "UNAVAILABLE"
        }

    soc_s = min(float(soc) / 25.0, 1.0) * 45.0
    clay_s = max(0.0, (1.0 - abs(float(clay) - 25.0) / 35.0) * 30.0)
    ph_s = max(0.0, 1.0 - abs(float(ph) - 7.3) / 2.5) * 25.0
    profile["bonitet"] = round(max(15.0, min(100.0, soc_s + clay_s + ph_s)), 1)
    profile.setdefault("source", expected_source)
    profile.setdefault("provenance_class", "MODELLED")
    return profile

def get_era5_full(lat, lon):
    os.makedirs("data", exist_ok=True)
    cache_file = f"data/era5_master_{lat:.2f}_{lon:.2f}.csv"

    metadata_file = cache_file + ".meta.json"

    def read_rows():
        rows = []
        metadata = {}
        if os.path.isfile(metadata_file):
            try:
                with open(metadata_file, "r", encoding="utf-8") as meta_fp:
                    metadata = json.load(meta_fp)
            except (OSError, ValueError):
                metadata = {}
        if (
            metadata.get("source") == "open-meteo-archive-api"
            and metadata.get("synthetic") is False
            and os.path.isfile(cache_file)
        ):
            with open(cache_file, "r", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    try:
                        rows.append((
                            int(r["year"]), float(r["temp_C"]), float(r["feels_C"]),
                            float(r["precip_mm"]), float(r["et0_mm"])
                        ))
                    except (KeyError, TypeError, ValueError):
                        continue
        return rows

    rows = read_rows()
    if not rows:
        print(f"Open-Meteo archive (daily observations) yuklanmoqda ({lat}°N, {lon}°E)...")
        url = (
            f"https://archive-api.open-meteo.com/v1/archive?"
            f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2025-12-31"
            f"&daily=temperature_2m_mean,apparent_temperature_mean,precipitation_sum,et0_fao_evapotranspiration&timezone=auto"
        )
        daily = _pm_safe_era5_daily(url, lat, lon)
        required = (
            "time", "temperature_2m_mean", "apparent_temperature_mean",
            "precipitation_sum", "et0_fao_evapotranspiration"
        )
        if any(key not in daily for key in required):
            raise RuntimeError("Archive API response is missing one or more required daily variables.")

        by_y = defaultdict(lambda: {"t": 0.0, "app": 0.0, "p": 0.0, "et0": 0.0, "c": 0, "pc": 0})
        series = [daily[key] for key in required]
        if len({len(values) for values in series}) != 1:
            raise RuntimeError("Archive API daily arrays have inconsistent lengths.")

        for dt_s, t, app, p, et in zip(*series):
            if not dt_s:
                continue
            yr = int(str(dt_s)[:4])
            if t is not None and app is not None:
                by_y[yr]["t"] += float(t)
                by_y[yr]["app"] += float(app)
                by_y[yr]["c"] += 1
            if p is not None:
                by_y[yr]["p"] += float(p)
                by_y[yr]["pc"] += 1
            if et is not None:
                by_y[yr]["et0"] += float(et)

        with open(cache_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["year", "temp_C", "feels_C", "precip_mm", "et0_mm"])
            writer.writeheader()
            for yr in sorted(by_y):
                rec = by_y[yr]
                if rec["c"] >= 300 and rec["pc"] >= 300:
                    writer.writerow({
                        "year": yr,
                        "temp_C": round(rec["t"] / rec["c"], 3),
                        "feels_C": round(rec["app"] / rec["c"], 3),
                        "precip_mm": round(rec["p"], 1),
                        "et0_mm": round(rec["et0"], 1),
                    })
        with open(metadata_file, "w", encoding="utf-8") as meta_fp:
            json.dump({
                "source": "open-meteo-archive-api",
                "provenance_class": "MODELLED",
                "product": "gridded daily historical archive aggregated to annual records",
                "latitude": float(lat),
                "longitude": float(lon),
                "synthetic": False,
                "calibration_baseline": "1951-1980",
            }, meta_fp, ensure_ascii=False, indent=2)
        rows = read_rows()

    baseline = [r for r in rows if 1951 <= r[0] <= 1980]
    if not baseline:
        raise RuntimeError(
            f"No valid 1951-1980 daily-derived annual baseline for {lat:.3f}, {lon:.3f}. "
            "The application will not substitute synthetic climate values."
        )
    n = len(baseline)
    return (
        round(sum(r[1] for r in baseline) / n, 2),
        round(sum(r[2] for r in baseline) / n, 2),
        round(sum(r[3] for r in baseline) / n, 1),
        round(sum(r[4] for r in baseline) / n, 1),
    )

def load_cave_group(sources, step_yr):
    if step_yr <= 0:
        raise ValueError("step_yr must be a positive integer.")
    bins = defaultdict(list)
    for fn, scale in sources:
        if not os.path.isfile(fn):
            continue
        s_rows = []
        with open(fn, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                try:
                    age_bp = float(r["age_bp"]) * float(scale)
                    proxy_val = float(r["proxy_val"])
                except (KeyError, TypeError, ValueError):
                    continue
                if math.isfinite(age_bp) and math.isfinite(proxy_val) and 0.0 <= age_bp <= 11700.0:
                    s_rows.append((age_bp, proxy_val))
        if not s_rows:
            continue
        mean_v = sum(v for _, v in s_rows) / len(s_rows)
        for age_bp, val in s_rows:
            ce = 1950 - age_bp
            b = int(round(ce / step_yr) * step_yr)
            bins[b].append(val - mean_v)
    return {b: sum(v) / len(v) for b, v in sorted(bins.items())}

def interp_val(d_map, sorted_k, y):
    if not d_map or not sorted_k:
        return 0.0
    if y in d_map:
        return d_map[y]
    if y <= sorted_k[0]:
        return d_map[sorted_k[0]]
    if y >= sorted_k[-1]:
        return d_map[sorted_k[-1]]
    for i in range(len(sorted_k) - 1):
        y1, y2 = sorted_k[i], sorted_k[i + 1]
        if y1 <= y <= y2:
            return d_map[y1] + ((y - y1) / (y2 - y1)) * (d_map[y2] - d_map[y1])
    return 0.0

def load_treerings():
    tr = {}
    if os.path.exists("data/kyrg_treering_master.csv"):
        with open("data/kyrg_treering_master.csv", "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                tr[int(r["year_CE"])] = float(r["treering_z"])
    return tr

def run_master_analysis(lat, lon, start_ce, end_ce, step_yr, label):
    w_ks, w_ton, w_iss = compute_weights(lat, lon)
    soil = get_soil_profile(lat, lon)
    base_t, base_app, base_p, base_et0 = get_era5_full(lat, lon)

    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], step_yr)
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], step_yr)
    ks_c  = load_cave_group([("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0)], step_yr)
    ton_c = load_cave_group([("clean_d13c_ton1.csv", 1.0), ("clean_d13c_ton2.csv", 1.0)], step_yr)
    tr_map = load_treerings()
    guliya_map = load_guliya_ice()
    solar_map = load_solar_tsi()
    base_q = get_glofas_baseline(lat, lon)

    ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())
    ks_ck, ton_ck = sorted(ks_c.keys()), sorted(ton_c.keys())
    ref_o = (w_ks + 0.5 * w_iss) * interp_val(ks_o, ks_ok, 1950) + (w_ton + 0.5 * w_iss) * interp_val(ton_o, ton_ok, 1950)
    k_prec = round(-32.0 * (base_p / 594.1), 2)

    records = []
    for y in range(start_ce, end_ce + 1, step_yr):
        vo_ks, vo_ton = interp_val(ks_o, ks_ok, y), interp_val(ton_o, ton_ok, y)
        vc_ks, vc_ton = interp_val(ks_c, ks_ck, y), interp_val(ton_c, ton_ck, y)

        lake_p = 0.6 * vo_ks + 0.4 * vo_ton - 0.15 * vc_ks
        d18o = round(w_ks * vo_ks + w_ton * vo_ton + w_iss * lake_p, 4)
        d13c = round((w_ks + 0.5 * w_iss) * vc_ks + (w_ton + 0.5 * w_iss) * vc_ton, 4)

        half = max(1, step_yr // 2)
        tr_vals = [tr_map[yr] for yr in range(y - half, y + half + 1) if yr in tr_map]
        tr_z = round(sum(tr_vals) / len(tr_vals), 3) if tr_vals else None

        volc_aod, _ = interp_forcing(y)
        solar_tsi = interp_series(solar_map, y) if solar_map else interp_forcing(y)[1]
        gul_anom = interp_series(guliya_map, y) if guliya_map else 0.0

        dv = d18o - ref_o
        dt_volc = -1.65 * (volc_aod - 0.02)
        dt_sol = 0.35 * solar_tsi
        dt_gul = 0.12 * gul_anom
        tr_t_adj = (0.28 * tr_z) if tr_z is not None else 0.0
        tr_p_adj = (22.0 * tr_z * (base_p / 594.1)) if tr_z is not None else 0.0

        air_t = round(base_t + dv * 0.75 + dt_volc + dt_sol + dt_gul + tr_t_adj, 2)
        feels_t = round(base_app + dv * 0.85 + dt_volc * 1.15 + dt_sol + dt_gul + tr_t_adj * 1.1, 2)
        precip = round(max(base_p + dv * k_prec - 40.0 * (volc_aod - 0.02) + tr_p_adj, 20.0), 1)
        river_q = round(max(1.0, base_q * (precip / max(base_p, 1.0)) * (1.0 + 0.03 * gul_anom)), 1)
        w_sc, b_sc, r_sc, g_sc, best_crop = evaluate_crops(air_t, precip, river_q, base_q)

        et0 = round(base_et0 * (1.0 + 0.035 * (air_t - base_t)), 1)
        ai = round(precip / max(et0, 1.0), 3)
        ai_score = min(ai / 0.45, 1.0) * 35.0
        bio_score = max(0.0, min(20.0, 12.0 - d13c * 6.0))
        agro_idx = (
            round(min(100.0, soil["bonitet"] * 0.45 + ai_score + bio_score), 1)
            if soil.get("bonitet") is not None else None
        )

        if volc_aod >= 0.12:
            status = "Vulqon sovishi"
        elif d18o > 0.35:
            status = "Qurg'oqchil faza"
        elif d18o < -0.25:
            status = "Namgarchilik fazasi"
        else:
            status = "Mo'tadil iqlim"

        records.append({
            "site": label, "lat": lat, "lon": lon, "year_CE": y,
            "d18o": d18o, "d13c": d13c, "treering_Z": tr_z if tr_z is not None else "",
            "air_T_C": air_t, "feels_like_C": feels_t,
            "precip_mm": precip, "river_Q_m3s": river_q, "aridity_idx": ai, "best_crop": best_crop,
            "agro_yield_100": agro_idx, "status": status
        })

    print("\n" + "=" * 116)
    print(f"YAKUNIY PALEOIQLIM + AGRO + BIOKLIMAT HISOBOTI: {label} ({lat}°N, {lon}°E) | {start_ce}–{end_ce} CE")
    print(f"Tuproq boniteti: {soil['bonitet']}/100 (SOC={soil['soc_g_kg']} g/kg, pH={soil['ph']}) | Bazaviy: T={base_t}°C, His={base_app}°C, P={base_p} mm")
    print("-" * 116)
    print(f"{'Yil':6s} | {'Havo T':8s} | {'His qil. T':10s} | {'Yog‘in':8s} | {'Daryo Q':9s} | {'Hosildorlik':11s} | {'Eng mos ekin':16s} | {'Holat'}")
    print("-" * 116)
    for r in records:
        tz_s = f"{r['treering_Z']:+.2f}" if r["treering_Z"] != "" else "—"
        print(
            f"{r['year_CE']:<6d} | {r['air_T_C']:6.2f}°C | {r['feels_like_C']:8.2f}°C | {r['precip_mm']:5.0f} mm | "
            f"{r['river_Q_m3s']:6.1f} m3 | {r['agro_yield_100']:7.1f}/100 | {r['best_crop']:16s} | {r['status']}"
        )

    os.makedirs("results", exist_ok=True)
    safe = "".join(ch if ch.isalnum() else "_" for ch in label).strip("_") or "site"
    out_csv = f"results/MASTER_{safe}_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)

    # QGIS uchun GeoJSON eksport
    out_geo = f"results/MASTER_{safe}_{start_ce}_{end_ce}_CE.geojson"
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": r,
            }
            for r in records
        ],
    }
    with open(out_geo, "w", encoding="utf-8") as f:
        json.dump(geojson, f, indent=2)

    # HTML jadval eksport
    out_html = f"results/MASTER_{safe}_{start_ce}_{end_ce}_CE.html"
    tr_html = "".join(
        f"<tr><td><b>{r['year_CE']} CE</b></td><td>{r['air_T_C']:.2f} °C</td>"
        f"<td style='background:#fef3c7;'><b>{r['feels_like_C']:.2f} °C</b></td>"
        f"<td>{r['precip_mm']:.1f} mm</td><td>{r['aridity_idx']:.3f}</td>"
        f"<td>{r['river_Q_m3s']:.1f} m³/s</td>"
        f"<td><b>{r['agro_yield_100']:.1f}/100</b></td><td>{r['best_crop']}</td>"
        f"<td>{r['status']}</td></tr>"
        for r in records
    )
    html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>{label}: Master Paleoiqlim Hisoboti</title>
<style>body{{font-family:system-ui,sans-serif;background:#f8fafc;margin:24px}}.wrap{{max-width:1020px;margin:auto;background:#fff;padding:22px;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,.07)}}table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}}th,td{{border:1px solid #e2e8f0;padding:8px;text-align:center}}th{{background:#f1f5f9}}</style></head>
<body><div class="wrap">
<h2>{label} ({lat}°N, {lon}°E) — {start_ce}–{end_ce} CE Master Paleoiqlim va Agroekologiya Hisoboti</h2>
<p style="color:#475569;font-size:13px">Tuproq boniteti: <b>{soil['bonitet']}/100</b> | 1951–1980 normasi: Havo T = <b>{base_t}°C</b>, His qilinadigan T = <b>{base_app}°C</b>, Yog'in = <b>{base_p} mm/yil</b></p>
<table><thead><tr><th>Yil (CE)</th><th>Havo T (°C)</th><th>Real his qilinadigan T (°C)</th><th>Yog'ingarchilik</th><th>Aridlik (AI)</th><th>Daryo oqimi</th><th>Hosildorlik</th><th>Eng mos ekin</th><th>Iqlim holati</th></tr></thead><tbody>{tr_html}</tbody></table>
</div></body></html>"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\nEksport qilindi:\n  1. CSV:     {out_csv}\n  2. HTML:    {out_html}\n  3. GeoJSON: {out_geo} (QGIS uchun)")
    return out_html

if __name__ == "__main__":
    if len(sys.argv) >= 5:
        h = run_master_analysis(float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]),
                                int(sys.argv[5]) if len(sys.argv) >= 6 else 10,
                                sys.argv[6] if len(sys.argv) >= 7 else "Nuqta")
        os.system(f"open '{h}'")
    else:
        print("=== YAGONA PALEOIQLIM VA AGROEKOLOGIYA TIZIMI ===")
        lbl = input("Joy nomi (masalan, Chilhujra, Axsikent, Qanqa): ").strip() or "Nuqta"
        raw = input("Koordinatalar (masalan 39.75, 68.78): ").strip()
        if "," in raw:
            p = [x.strip() for x in raw.split(",") if x.strip()]
            lat, lon = float(p[0]), float(p[1])
        else:
            lat = float(raw)
            lon = float(input("Uzunlik (Longitude): ").strip())
        s_ce = int(input("Boshlanish yili (CE, mil.avv. uchun manfiy): ").strip())
        e_ce = int(input("Tugash yili (CE): ").strip())
        step = int(input("Qadam (yillarda, masalan 10): ").strip() or "10")
        h = run_master_analysis(lat, lon, s_ce, e_ce, step, lbl)
        os.system(f"open '{h}'")

def _pm_safe_era5_daily(url, lat, lon):
    import datetime
    import json
    from urllib.request import Request, urlopen

    os.makedirs("data", exist_ok=True)
    cpath = f"data/era5_archive_daily_{float(lat):.2f}_{float(lon):.2f}.json"
    required = (
        "time", "temperature_2m_mean", "apparent_temperature_mean",
        "precipitation_sum", "et0_fao_evapotranspiration"
    )
    if os.path.isfile(cpath):
        try:
            with open(cpath, "r", encoding="utf-8") as fp:
                cached = json.load(fp)
            if (
                isinstance(cached, dict)
                and cached.get("_metadata", {}).get("source") == "open-meteo-archive-api"
                and all(key in cached for key in required)
                and len(cached["time"]) > 5000
            ):
                return cached
        except (OSError, ValueError, TypeError):
            pass

    request = Request(str(url), headers={"User-Agent": "UzPaC-Paleoclimate-Platform/1.0"})
    try:
        with urlopen(request, timeout=90) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(
            "Open-Meteo archive API could not be reached. No synthetic ERA5 substitute was generated."
        ) from exc

    daily = payload.get("daily") if isinstance(payload, dict) else None
    if not isinstance(daily, dict) or any(key not in daily for key in required):
        raise RuntimeError("Open-Meteo archive API returned an incomplete daily dataset.")
    if len(daily["time"]) <= 5000 or any(len(daily[key]) != len(daily["time"]) for key in required[1:]):
        raise RuntimeError("Open-Meteo archive API returned too few or misaligned daily observations.")

    daily["_metadata"] = {
        "source": "open-meteo-archive-api",
        "provenance_class": "MODELLED",
        "latitude": float(lat),
        "longitude": float(lon),
        "retrieved_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "synthetic": False,
    }
    with open(cpath, "w", encoding="utf-8") as fp:
        json.dump(daily, fp)
    return daily
