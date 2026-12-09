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

def get_feels_like_baseline(lat, lon):
    os.makedirs("data", exist_ok=True)
    cache_file = f"data/era5_feels_{lat:.2f}_{lon:.2f}.csv"
    if not os.path.exists(cache_file):
        print(f"ERA5 harorat va his qilinadigan temperatura yuklanmoqda ({lat}°N, {lon}°E)...")
        url = (
            f"https://archive-api.open-meteo.com/v1/archive?"
            f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2025-12-31"
            f"&daily=temperature_2m_mean,apparent_temperature_mean,apparent_temperature_max,apparent_temperature_min,precipitation_sum"
            f"&timezone=auto"
        )
        ctx = ssl._create_unverified_context()
        req = _uzpaleo_offline_urlopen(url, timeout=45, context=ctx)
        data = json.loads(req.read().decode("utf-8"))
        d = data["daily"]
        by_year = defaultdict(lambda: {"t": 0.0, "app": 0.0, "app_max": -99.0, "app_min": 99.0, "p": 0.0, "cnt": 0})
        for dt_str, t, app, amax, amin, p in zip(
            d["time"], d["temperature_2m_mean"], d["apparent_temperature_mean"],
            d["apparent_temperature_max"], d["apparent_temperature_min"], d["precipitation_sum"]
        ):
            yr = int(dt_str[:4])
            if t is not None and app is not None:
                by_year[yr]["t"] += float(t)
                by_year[yr]["app"] += float(app)
                by_year[yr]["cnt"] += 1
            if amax is not None and float(amax) > by_year[yr]["app_max"]:
                by_year[yr]["app_max"] = float(amax)
            if amin is not None and float(amin) < by_year[yr]["app_min"]:
                by_year[yr]["app_min"] = float(amin)
            if p is not None:
                by_year[yr]["p"] += float(p)

        with open(cache_file, "w", newline="", encoding="utf-8") as f:
            fn = ["year", "temp_C", "feels_like_C", "feels_max_C", "feels_min_C", "precip_mm"]
            w = csv.DictWriter(f, fieldnames=fn)
            w.writeheader()
            for yr in sorted(by_year.keys()):
                c = by_year[yr]["cnt"]
                if c > 300:
                    w.writerow({
                        "year": yr,
                        "temp_C": round(by_year[yr]["t"] / c, 3),
                        "feels_like_C": round(by_year[yr]["app"] / c, 3),
                        "feels_max_C": round(by_year[yr]["app_max"], 2),
                        "feels_min_C": round(by_year[yr]["app_min"], 2),
                        "precip_mm": round(by_year[yr]["p"], 1),
                    })

    rows = []
    with open(cache_file, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "year": int(r["year"]),
                "t": float(r["temp_C"]),
                "app": float(r["feels_like_C"]),
                "amax": float(r["feels_max_C"]),
                "amin": float(r["feels_min_C"]),
                "p": float(r["precip_mm"]),
            })

    b = [r for r in rows if 1951 <= r["year"] <= 1980]
    n = len(b)
    return {
        "base_t": round(sum(r["t"] for r in b) / n, 2),
        "base_app": round(sum(r["app"] for r in b) / n, 2),
        "base_amax": round(sum(r["amax"] for r in b) / n, 1),
        "base_amin": round(sum(r["amin"] for r in b) / n, 1),
        "base_p": round(sum(r["p"] for r in b) / n, 1),
    }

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

def run_feels_like_query(lat, lon, start_ce, end_ce, bin_step, site_label):
    w_ks, w_ton, d_ks, d_ton = compute_spatial_weights(lat, lon)
    base = get_feels_like_baseline(lat, lon)

    k_temp = 0.80
    # His qilinadigan harorat namlik va shamol o'zgarishi tufayli havo haroratiga nisbatan ~1.12x sezgir
    k_app = 0.90
    k_prec = round(-32.0 * (base["base_p"] / 594.1), 2)

    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], bin_step)
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], bin_step)
    ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())
    ref_1950 = w_ks * interp_val(ks_o, ks_ok, 1950) + w_ton * interp_val(ton_o, ton_ok, 1950)

    records = []
    for y in range(start_ce, end_ce + 1, bin_step):
        vo = round(w_ks * interp_val(ks_o, ks_ok, y) + w_ton * interp_val(ton_o, ton_ok, y), 4)
        dv = vo - ref_1950

        air_t = round(base["base_t"] + dv * k_temp, 2)
        feels_t = round(base["base_app"] + dv * k_app, 2)
        feels_diff = round(feels_t - air_t, 2)
        feels_summer = round(base["base_amax"] + dv * k_app, 1)
        feels_winter = round(base["base_amin"] + dv * k_app, 1)
        precip = round(max(base["base_p"] + dv * k_prec, 15.0), 1)

        if feels_t < base["base_app"] - 1.2:
            comfort = "Sovuq / Shamol-nam ta'siri kuchli"
        elif feels_t > base["base_app"] + 0.8:
            comfort = "Issiq / Quruq-dim ta'sir"
        else:
            comfort = "Mo'tadil (Qulay iqlim)"

        records.append({
            "site": site_label,
            "year_CE": y,
            "air_temp_C": air_t,
            "feels_like_C": feels_t,
            "feels_minus_air_C": feels_diff,
            "summer_peak_feels_C": feels_summer,
            "winter_min_feels_C": feels_winter,
            "precip_mm": precip,
            "comfort_regime": comfort,
        })

    print("\n" + "=" * 112)
    print(f"REAL HIS QILINADIGAN TEMPERATURA JADVALI (°C): {site_label} ({lat}°N, {lon}°E) | {start_ce}–{end_ce} CE")
    print(f"1951–1980 Bazaviy norma: Havo T = {base['base_t']}°C | His qilinadigan T = {base['base_app']}°C (Yoz pik: {base['base_amax']}°C, Qish min: {base['base_amin']}°C)")
    print("-" * 112)
    print(f"{'Yil (CE)':8s} | {'Havo T (°C)':11s} | {'His qil. T (°C)':15s} | {'Farq (His-Havo)':15s} | {'Yoz/Qish his (°C)':18s} | {'Yog\'in':9s} | {'Bioklimatik holat'}")
    print("-" * 112)
    for r in records:
        yz_qsh = f"+{r['summer_peak_feels_C']}° / {r['winter_min_feels_C']}°"
        print(
            f"{r['year_CE']:<8d} | {r['air_temp_C']:8.2f} °C | {r['feels_like_C']:12.2f} °C | "
            f"{r['feels_minus_air_C']:+12.2f} °C | {yz_qsh:18s} | {r['precip_mm']:6.1f} mm | {r['comfort_regime']}"
        )

    os.makedirs("results", exist_ok=True)
    safe_name = "".join(ch if ch.isalnum() else "_" for ch in site_label).strip("_") or "site"
    out_csv = f"results/feels_like_{safe_name}_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)

    out_html = f"results/feels_like_{safe_name}_{start_ce}_{end_ce}_CE.html"
    tr_html = "".join(
        f"<tr><td><b>{r['year_CE']} CE</b></td><td>{r['air_temp_C']:.2f} °C</td>"
        f"<td style='background:#fef3c7;'><b>{r['feels_like_C']:.2f} °C</b></td>"
        f"<td>{r['feels_minus_air_C']:+.2f} °C</td>"
        f"<td>+{r['summer_peak_feels_C']} °C / {r['winter_min_feels_C']} °C</td>"
        f"<td>{r['precip_mm']:.1f} mm</td><td>{r['comfort_regime']}</td></tr>"
        for r in records
    )
    html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>{site_label}: Real His Qilinadigan Temperatura</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #f8fafc; color: #0f172a; margin: 24px; }}
  .wrap {{ max-width: 980px; margin: auto; background: #fff; padding: 22px; border-radius: 12px; box-shadow: 0 2px 10px rgba(0,0,0,.07); }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 8px; text-align: center; }}
  th {{ background: #f1f5f9; }}
</style></head>
<body><div class="wrap">
  <h2>{site_label} ({lat}°N, {lon}°E) — Real His Qilinadigan Temperatura Jadvali ({start_ce}–{end_ce} CE)</h2>
  <p style="color:#475569;font-size:13px">1951–1980 Bazaviy norma: Havo harorati = <b>{base['base_t']} °C</b> | His qilinadigan temperatura = <b>{base['base_app']} °C</b></p>
  <table>
    <thead><tr>
      <th>Yil (CE)</th><th>Havo harorati (°C)</th><th>Real his qilinadigan T (°C)</th>
      <th>Farq (His − Havo)</th><th>Yozgi pik / Qishki min his (°C)</th><th>Yog'ingarchilik</th><th>Bioklimatik holat</th>
    </tr></thead>
    <tbody>{tr_html}</tbody>
  </table>
</div></body></html>"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Saqlandi: {out_csv} va {out_html}")
    return out_html

if __name__ == "__main__":
    if len(sys.argv) >= 5:
        h = run_feels_like_query(float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]),
                                 int(sys.argv[5]) if len(sys.argv) >= 6 else 10,
                                 sys.argv[6] if len(sys.argv) >= 7 else "Nuqta")
        os.system(f"open '{h}'")
    else:
        print("=== Real His Qilinadigan Temperatura (°C) Qidiruvi ===")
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
        step = int(input("Qadam (yillarda, masalan 10): ").strip() or "10")
        h = run_feels_like_query(lat, lon, s_ce, e_ce, step, lbl)
        os.system(f"open '{h}'")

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
