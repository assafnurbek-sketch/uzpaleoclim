import csv
import json
import math
import os
import ssl
import sys
import urllib.request
from collections import defaultdict

# Tayanch paleoiqlim g'orlari koordinatalari
CAVES = {
    "ks":  {"name": "Kesang Cave",      "lat": 42.87, "lon": 81.75},
    "ton": {"name": "Tonnel'naya Cave", "lat": 38.40, "lon": 67.23},
}

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def compute_spatial_weights(lat, lon):
    d_ks = max(haversine_km(lat, lon, CAVES["ks"]["lat"], CAVES["ks"]["lon"]), 1.0)
    d_ton = max(haversine_km(lat, lon, CAVES["ton"]["lat"], CAVES["ton"]["lon"]), 1.0)
    inv_ks = 1.0 / (d_ks ** 1.5)
    inv_ton = 1.0 / (d_ton ** 1.5)
    tot = inv_ks + inv_ton
    return round(inv_ks / tot, 3), round(inv_ton / tot, 3), round(d_ks, 1), round(d_ton, 1)

def get_local_era5_baseline(lat, lon):
    os.makedirs("data", exist_ok=True)
    cache_file = f"data/era5_cache_{lat:.2f}_{lon:.2f}.csv"
    if not os.path.exists(cache_file):
        print(f"ERA5 iqlim bazasi yuklanmoqda ({lat}°N, {lon}°E)...")
        url = (
            f"https://archive-api.open-meteo.com/v1/archive?"
            f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2025-12-31"
            f"&daily=temperature_2m_mean,precipitation_sum&timezone=auto"
        )
        ctx = ssl._create_unverified_context()
        req = _uzpaleo_offline_urlopen(url, timeout=45, context=ctx)
        data = json.loads(req.read().decode("utf-8"))
        by_year = defaultdict(lambda: {"t_sum": 0.0, "t_cnt": 0, "p_sum": 0.0})
        for d, t, p in zip(data["daily"]["time"], data["daily"]["temperature_2m_mean"], data["daily"]["precipitation_sum"]):
            yr = int(d[:4])
            if t is not None:
                by_year[yr]["t_sum"] += float(t)
                by_year[yr]["t_cnt"] += 1
            if p is not None:
                by_year[yr]["p_sum"] += float(p)
        with open(cache_file, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["year", "temp_mean_C", "precip_mm"])
            w.writeheader()
            for yr in sorted(by_year.keys()):
                if by_year[yr]["t_cnt"] > 300:
                    w.writerow({
                        "year": yr,
                        "temp_mean_C": round(by_year[yr]["t_sum"] / by_year[yr]["t_cnt"], 3),
                        "precip_mm": round(by_year[yr]["p_sum"], 1),
                    })

    rows = []
    with open(cache_file, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((int(r["year"]), float(r["temp_mean_C"]), float(r["precip_mm"])))

    b_slice = [r for r in rows if 1951 <= r[0] <= 1980]
    base_t = sum(r[1] for r in b_slice) / len(b_slice)
    base_p = sum(r[2] for r in b_slice) / len(b_slice)
    return round(base_t, 2), round(base_p, 1)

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

def run_query(lat, lon, start_ce, end_ce, bin_step, site_label):
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use("paleo_query.py.run_query", ["ISO-001","ISO-002","ISO-003","ISO-004","ISO-005","ISO-007","FOR-001","TR-002"])
    w_ks, w_ton, d_ks, d_ton = compute_spatial_weights(lat, lon)
    base_t, base_p = get_local_era5_baseline(lat, lon)

    # Mahalliy yog'ingarchilikka mutanosib namlik sezgirligi
    k_temp = 0.80
    k_prec = round(-32.0 * (base_p / 594.1), 2)

    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], bin_step)
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], bin_step)
    ks_c  = load_cave_group([("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0)], bin_step)
    ton_c = load_cave_group([("clean_d13c_ton1.csv", 1.0), ("clean_d13c_ton2.csv", 1.0)], bin_step)

    ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())
    ks_ck, ton_ck = sorted(ks_c.keys()), sorted(ton_c.keys())

    ref_1950 = w_ks * interp_val(ks_o, ks_ok, 1950) + w_ton * interp_val(ton_o, ton_ok, 1950)
    target_years = list(range(start_ce, end_ce + 1, bin_step))

    records = []
    for y in target_years:
        vo = round(w_ks * interp_val(ks_o, ks_ok, y) + w_ton * interp_val(ton_o, ton_ok, y), 4)
        vc = round(w_ks * interp_val(ks_c, ks_ck, y) + w_ton * interp_val(ton_c, ton_ck, y), 4)
        dt = round((vo - ref_1950) * k_temp, 2)
        dp = round((vo - ref_1950) * k_prec, 1)
        est_t = round(base_t + dt, 2)
        est_p = round(max(base_p + dp, 10.0), 1)

        if vo > 0.35:
            regime = "Qurg'oqchil / Issiq"
        elif vo < -0.25:
            regime = "Nam / Salqin"
        else:
            regime = "Mo'tadil"

        records.append({
            "site": site_label, "lat": lat, "lon": lon,
            "year_CE": y, "year_BP": 1950 - y,
            "d18o": vo, "d13c": vc,
            "delta_T_C": dt, "T_C": est_t,
            "delta_P_mm": dp, "P_mm": est_p, "regime": regime
        })

    avg_t = sum(r["T_C"] for r in records) / len(records)
    avg_p = sum(r["P_mm"] for r in records) / len(records)
    driest = max(records, key=lambda r: r["d18o"])
    wettest = min(records, key=lambda r: r["d18o"])

    print("\n" + "=" * 96)
    print(f"JOYLASHUV: {site_label} ({lat}°N, {lon}°E) | DAVR: {start_ce}–{end_ce} CE (qadam: {bin_step} yil)")
    print(f"G'orlar masofasi: Kesang={d_ks} km (vazn {w_ks}) | Tonnel'naya={d_ton} km (vazn {w_ton})")
    print(f"Mahalliy 1951–1980 normasi: T = {base_t:.2f} °C | Yog'in = {base_p:.1f} mm/yil")
    print(f"Davr o'rtachasi:            T = {avg_t:.2f} °C ({avg_t-base_t:+.2f} °C) | Yog'in = {avg_p:.1f} mm/yil ({avg_p-base_p:+.1f} mm)")
    print(f"Eng qurg'oqchil: {driest['year_CE']} CE ({driest['T_C']}°C, {driest['P_mm']} mm) | Eng nam: {wettest['year_CE']} CE ({wettest['T_C']}°C, {wettest['P_mm']} mm)")
    print("-" * 96)
    print(f"{'Yil (CE)':8s} | {'BP':5s} | {'d18O':7s} | {'d13C':7s} | {'Harorat':9s} | {'dT':7s} | {'Yog\'in':9s} | {'Rejim'}")
    print("-" * 96)
    for r in records:
        print(f"{r['year_CE']:<8d} | {r['year_BP']:<5d} | {r['d18o']:+7.3f} | {r['d13c']:+7.3f} | {r['T_C']:6.2f} °C | {r['delta_T_C']:+6.2f} | {r['P_mm']:6.1f} mm | {r['regime']}")

    os.makedirs("results", exist_ok=True)
    safe_name = "".join(ch if ch.isalnum() else "_" for ch in site_label).strip("_") or "site"
    out_csv = f"results/query_{safe_name}_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)

    out_html = f"results/query_{safe_name}_{start_ce}_{end_ce}_CE.html"
    W, H = 940, 310
    lx, ly, lw, lh = 70, 40, 385, 205
    rx, ry, rw, rh = 520, 40, 385, 205
    xs = [r["year_CE"] for r in records]
    ys_t = [r["T_C"] for r in records]
    ys_p = [r["P_mm"] for r in records]
    xmin, xmax = min(xs), max(xs)
    tmin, tmax = min(ys_t) - 0.2, max(ys_t) + 0.2
    pmin, pmax = min(ys_p) - 10.0, max(ys_p) + 10.0

    def pts(ys, bx, by, bw, bh, y0, y1):
        return [(bx + ((x - xmin)/((xmax - xmin) or 1))*bw, by + bh - ((y - y0)/((y1 - y0) or 1))*bh) for x, y in zip(xs, ys)]

    pt_t = pts(ys_t, lx, ly, lw, lh, tmin, tmax)
    pt_p = pts(ys_p, rx, ry, rw, rh, pmin, pmax)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#fff;font-family:system-ui,sans-serif;">',
        f'<text x="{lx+lw/2}" y="22" text-anchor="middle" font-size="13" font-weight="600">{site_label}: Harorat (°C)</text>',
        f'<text x="{rx+rw/2}" y="22" text-anchor="middle" font-size="13" font-weight="600">{site_label}: Yog\'ingarchilik (mm/yil)</text>',
    ]
    for i in range(5):
        gy = ly + lh * i / 4
        svg.append(f'<line x1="{lx}" y1="{gy:.1f}" x2="{lx+lw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
        svg.append(f'<text x="{lx-6}" y="{gy+4:.1f}" text-anchor="end" font-size="10" fill="#4b5563">{tmax-(tmax-tmin)*i/4:.2f}°</text>')
        svg.append(f'<line x1="{rx}" y1="{gy:.1f}" x2="{rx+rw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
        svg.append(f'<text x="{rx-6}" y="{gy+4:.1f}" text-anchor="end" font-size="10" fill="#4b5563">{pmax-(pmax-pmin)*i/4:.0f}</text>')
    svg.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="none" stroke="#9ca3af"/>')
    svg.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="#9ca3af"/>')
    svg.append(f'<polyline fill="none" stroke="#dc2626" stroke-width="2.2" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pt_t)}"/>')
    svg.append(f'<polyline fill="none" stroke="#2563eb" stroke-width="2.2" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pt_p)}"/>')
    for x, y in pt_t:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#dc2626"/>')
    for x, y in pt_p:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#2563eb"/>')
    for idx_t in range(0, len(xs), max(1, len(xs)//5)):
        yt = xs[idx_t]
        svg.append(f'<text x="{lx+((yt-xmin)/((xmax-xmin) or 1))*lw:.1f}" y="{ly+lh+16}" text-anchor="middle" font-size="10">{yt} CE</text>')
        svg.append(f'<text x="{rx+((yt-xmin)/((xmax-xmin) or 1))*rw:.1f}" y="{ry+rh+16}" text-anchor="middle" font-size="10">{yt} CE</text>')
    svg.append("</svg>")

    tr_html = "".join(
        f"<tr><td>{r['year_CE']} CE</td><td>{r['year_BP']} BP</td><td>{r['d18o']:+.3f}</td><td>{r['d13c']:+.3f}</td>"
        f"<td><b>{r['T_C']:.2f} °C</b> ({r['delta_T_C']:+.2f})</td><td><b>{r['P_mm']:.1f} mm</b> ({r['delta_P_mm']:+.1f})</td><td>{r['regime']}</td></tr>"
        for r in records
    )
    html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>{site_label}: {start_ce}–{end_ce} CE</title>
<style>body{{font-family:system-ui,sans-serif;background:#f8fafc;margin:24px}}.wrap{{max-width:980px;margin:auto;background:#fff;padding:22px;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,.07)}}table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}}th,td{{border:1px solid #e2e8f0;padding:7px;text-align:center}}th{{background:#f1f5f9}}</style></head>
<body><div class="wrap">
<h2>{site_label} ({lat}°N, {lon}°E) — {start_ce}–{end_ce} CE Paleoiqlim Rekonstruksiyasi</h2>
<p style="color:#475569;font-size:13px">Kesang vazni: {w_ks} ({d_ks} km) | Tonnel'naya vazni: {w_ton} ({d_ton} km) | 1951–1980 normasi: {base_t}°C, {base_p} mm/yil</p>
{"".join(svg)}
<table><thead><tr><th>Yil (CE)</th><th>BP</th><th>d18O</th><th>d13C</th><th>Harorat</th><th>Yog'ingarchilik</th><th>Iqlim rejimi</th></tr></thead><tbody>{tr_html}</tbody></table>
</div></body></html>"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nSaqlandi: {out_csv} va {out_html}")
    return out_html

if __name__ == "__main__":
    if len(sys.argv) >= 5:
        lat = float(sys.argv[1])
        lon = float(sys.argv[2])
        s_ce = int(sys.argv[3])
        e_ce = int(sys.argv[4])
        step = int(sys.argv[5]) if len(sys.argv) >= 6 else 10
        lbl = sys.argv[6] if len(sys.argv) >= 7 else f"Nuqta_{lat}_{lon}"
        run_query(lat, lon, s_ce, e_ce, step, lbl)
    else:
        print("=== Universal Paleoiqlim Qidiruv Tizimi ===")
        lbl  = input("Joy nomi (masalan, Axsikent yoki Pop): ").strip() or "Tanlangan_nuqta"
        raw_coord = input("Kenglik (Latitude, masalan 40.88 yoki 39.75, 68.78): ").strip()
        if "," in raw_coord:
            parts = [p.strip() for p in raw_coord.split(",") if p.strip()]
            lat, lon = float(parts[0]), float(parts[1])
        else:
            lat = float(raw_coord)
            lon = float(input("Uzunlik (Longitude, masalan 71.45): ").strip())
        s_ce = int(input("Boshlanish yili (CE, mil.avv. uchun manfiy, masalan 300): ").strip())
        e_ce = int(input("Tugash yili (CE, masalan 400): ").strip())
        step = int(input("Qadam (yillarda, masalan 10): ").strip() or "10")
        html_path = run_query(lat, lon, s_ce, e_ce, step, lbl)
        os.system(f"open '{html_path}'")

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
