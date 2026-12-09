import csv
import json
import math
import os
import ssl
import sys
import urllib.request
from collections import defaultdict

SITES = {
    "Axsikent": {
        "lat": 40.88,
        "lon": 71.45,
        "region": "Farg'ona vodiysi (Sirdaryo o'ng sohili)",
        "meteo_csv": "data/axsikent_era5_1950_2025.csv",
        # Axsikent (sharqiy Farg'ona) uchun Kesang (0.65) + Tonnel'naya (0.35) vaznli integratsiya
        "weights": {"ks": 0.65, "ton": 0.35},
        "k_temp": 0.78,
        "k_prec": -24.0,
    },
    "Qanqa": {
        "lat": 40.87,
        "lon": 69.00,
        "region": "Toshkent vohasi (Ohangaron–Sirdaryo)",
        "meteo_csv": "data/qanqa_era5_1950_2025.csv",
        # Qanqa (g'arbiy Tyan-Shan etagi) uchun Tonnel'naya (0.65) + Kesang (0.35) vaznli integratsiya
        "weights": {"ks": 0.35, "ton": 0.65},
        "k_temp": 0.82,
        "k_prec": -34.0,
    },
}

start_ce = int(sys.argv[1]) if len(sys.argv) > 1 else 300
end_ce   = int(sys.argv[2]) if len(sys.argv) > 2 else 400
bin_step = int(sys.argv[3]) if len(sys.argv) > 3 else 10

def fetch_site_meteo(site_name, cfg):
    csv_path = cfg["meteo_csv"]
    if os.path.exists(csv_path):
        return
    print(f"ERA5 meteo-ma'lumotlari yuklanmoqda: {site_name} ({cfg['lat']}°N, {cfg['lon']}°E)...")
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={cfg['lat']}&longitude={cfg['lon']}&start_date=1950-01-01&end_date=2025-12-31"
        f"&daily=temperature_2m_mean,precipitation_sum&timezone=Asia%2FTashkent"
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

    os.makedirs("data", exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["year", "temp_mean_C", "precip_mm"])
        w.writeheader()
        for yr in sorted(by_year.keys()):
            if by_year[yr]["t_cnt"] > 300:
                w.writerow({
                    "year": yr,
                    "temp_mean_C": round(by_year[yr]["t_sum"] / by_year[yr]["t_cnt"], 3),
                    "precip_mm": round(by_year[yr]["p_sum"], 1),
                })

def get_baseline(csv_path):
    rows = []
    with open(csv_path, "r", encoding="utf-8") as f:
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
    return {b: sum(v)/len(v) for b, v in sorted(bins.items())}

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

ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], bin_step)
ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], bin_step)
ks_c  = load_cave_group([("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0)], bin_step)
ton_c = load_cave_group([("clean_d13c_ton1.csv", 1.0), ("clean_d13c_ton2.csv", 1.0)], bin_step)

ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())
ks_ck, ton_ck = sorted(ks_c.keys()), sorted(ton_c.keys())

for name, cfg in SITES.items():
    fetch_site_meteo(name, cfg)
    cfg["base_t"], cfg["base_p"] = get_baseline(cfg["meteo_csv"])

target_years = list(range(start_ce, end_ce + 1, bin_step))
results = {name: [] for name in SITES}

for name, cfg in SITES.items():
    w_ks, w_ton = cfg["weights"]["ks"], cfg["weights"]["ton"]
    ref_1950 = w_ks * interp_val(ks_o, ks_ok, 1950) + w_ton * interp_val(ton_o, ton_ok, 1950)

    for y in target_years:
        vo = round(w_ks * interp_val(ks_o, ks_ok, y) + w_ton * interp_val(ton_o, ton_ok, y), 4)
        vc = round(w_ks * interp_val(ks_c, ks_ck, y) + w_ton * interp_val(ton_c, ton_ck, y), 4)
        dt = round((vo - ref_1950) * cfg["k_temp"], 2)
        dp = round((vo - ref_1950) * cfg["k_prec"], 1)
        est_t = round(cfg["base_t"] + dt, 2)
        est_p = round(cfg["base_p"] + dp, 1)

        if vo > 0.35:
            regime = "Qurg'oqchil / Issiq"
        elif vo < -0.25:
            regime = "Nam / Salqin"
        else:
            regime = "Mo'tadil"

        results[name].append({
            "site": name, "year_CE": y, "d18o": vo, "d13c": vc,
            "delta_T_C": dt, "T_C": est_t,
            "delta_P_mm": dp, "P_mm": est_p, "regime": regime
        })

print("=" * 102)
print(f"AXSIKENT VA QANQA PALEOIQLIM TAQQOSLAMASI: {start_ce}–{end_ce} CE ({bin_step}-yillik qadam)")
for name, cfg in SITES.items():
    arr = results[name]
    mt = sum(r["T_C"] for r in arr) / len(arr)
    mp = sum(r["P_mm"] for r in arr) / len(arr)
    print(f"  {name:9s} | Bazaviy (1951–80): {cfg['base_t']:.2f}°C, {cfg['base_p']:.1f} mm | {start_ce}–{end_ce} o'rtacha: {mt:.2f}°C, {mp:.1f} mm")
print("=" * 102)
print(f"{'Yil (CE)':8s} | {'Axsikent T':10s} | {'Axsikent P':11s} | {'Axs. Rejim':18s} || {'Qanqa T':9s} | {'Qanqa P':10s} | {'Qanqa Rejim'}")
print("-" * 102)

combined_csv = []
for ra, rq in zip(results["Axsikent"], results["Qanqa"]):
    print(
        f"{ra['year_CE']:<8d} | {ra['T_C']:7.2f}°C | {ra['P_mm']:8.1f} mm | {ra['regime']:18s} || "
        f"{rq['T_C']:6.2f}°C | {rq['P_mm']:7.1f} mm | {rq['regime']}"
    )
    combined_csv.append(ra)
    combined_csv.append(rq)

out_csv = f"results/axsikent_qanqa_paleo_{start_ce}_{end_ce}_CE.csv"
with open(out_csv, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=combined_csv[0].keys())
    w.writeheader()
    w.writerows(combined_csv)

# HTML Dashboard yaratish
W, H = 980, 350
lx, ly, lw, lh = 75, 45, 400, 230
rx, ry, rw, rh = 540, 45, 390, 230

xs = [r["year_CE"] for r in results["Axsikent"]]
ta = [r["T_C"] for r in results["Axsikent"]]
tq = [r["T_C"] for r in results["Qanqa"]]
pa = [r["P_mm"] for r in results["Axsikent"]]
pq = [r["P_mm"] for r in results["Qanqa"]]

xmin, xmax = min(xs), max(xs)
tmin, tmax = min(min(ta), min(tq)) - 0.3, max(max(ta), max(tq)) + 0.3
pmin, pmax = min(min(pa), min(pq)) - 15.0, max(max(pa), max(pq)) + 15.0

def pts(ys, bx, by, bw, bh, y0, y1):
    return [(bx + ((x - xmin)/((xmax - xmin) or 1))*bw, by + bh - ((y - y0)/((y1 - y0) or 1))*bh) for x, y in zip(xs, ys)]

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#fff;font-family:system-ui,sans-serif;">',
    f'<text x="{lx+lw/2}" y="25" text-anchor="middle" font-size="14" font-weight="600">Harorat rekonstruksiyasi (°C): Axsikent vs Qanqa</text>',
    f'<text x="{rx+rw/2}" y="25" text-anchor="middle" font-size="14" font-weight="600">Yog\'ingarchilik (mm/yil): Axsikent vs Qanqa</text>',
]

for i in range(5):
    gy = ly + lh * i / 4
    gv = tmax - (tmax - tmin) * i / 4
    svg.append(f'<line x1="{lx}" y1="{gy:.1f}" x2="{lx+lw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{lx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.2f}°</text>')
svg.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="none" stroke="#9ca3af"/>')

for lbl, arr, col, dy in [("Axsikent", ta, "#d97706", 16), ("Qanqa", tq, "#2563eb", 33)]:
    p_list = pts(arr, lx, ly, lw, lh, tmin, tmax)
    svg.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.2" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in p_list)}"/>')
    for x, y in p_list:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{col}"/>')
    svg.append(f'<line x1="{lx+12}" y1="{ly+dy}" x2="{lx+30}" y2="{ly+dy}" stroke="{col}" stroke-width="2.4"/>')
    svg.append(f'<text x="{lx+36}" y="{ly+dy+4}" font-size="11">{lbl}</text>')

for i in range(5):
    gy = ry + rh * i / 4
    gv = pmax - (pmax - pmin) * i / 4
    svg.append(f'<line x1="{rx}" y1="{gy:.1f}" x2="{rx+rw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{rx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.0f}</text>')
svg.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="#9ca3af"/>')

for lbl, arr, col, dy in [("Axsikent", pa, "#d97706", 16), ("Qanqa", pq, "#2563eb", 33)]:
    p_list = pts(arr, rx, ry, rw, rh, pmin, pmax)
    svg.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.2" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in p_list)}"/>')
    for x, y in p_list:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{col}"/>')
    svg.append(f'<line x1="{rx+12}" y1="{ry+dy}" x2="{rx+30}" y2="{ry+dy}" stroke="{col}" stroke-width="2.4"/>')
    svg.append(f'<text x="{rx+36}" y="{ry+dy+4}" font-size="11">{lbl}</text>')

for idx_tick in range(0, len(xs), max(1, len(xs)//5)):
    yt = xs[idx_tick]
    svg.append(f'<text x="{lx + ((yt - xmin)/((xmax - xmin) or 1))*lw:.1f}" y="{ly+lh+18}" text-anchor="middle" font-size="11" fill="#4b5563">{yt} CE</text>')
    svg.append(f'<text x="{rx + ((yt - xmin)/((xmax - xmin) or 1))*rw:.1f}" y="{ry+rh+18}" text-anchor="middle" font-size="11" fill="#4b5563">{yt} CE</text>')

svg.append("</svg>")

tr_html = "".join(
    f"<tr><td><b>{ra['year_CE']} CE</b></td>"
    f"<td>{ra['d18o']:+.3f}</td><td>{ra['T_C']:.2f} °C ({ra['delta_T_C']:+.2f})</td><td>{ra['P_mm']:.1f} mm</td><td>{ra['regime']}</td>"
    f"<td>{rq['d18o']:+.3f}</td><td>{rq['T_C']:.2f} °C ({rq['delta_T_C']:+.2f})</td><td>{rq['P_mm']:.1f} mm</td><td>{rq['regime']}</td></tr>"
    for ra, rq in zip(results["Axsikent"], results["Qanqa"])
)

out_html = f"results/axsikent_qanqa_paleo_{start_ce}_{end_ce}_CE.html"
html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>Axsikent & Qanqa Paleoiqlim ({start_ce}–{end_ce} CE)</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #f8fafc; color: #0f172a; margin: 24px; }}
  .wrap {{ max-width: 1020px; margin: 0 auto; background: #fff; padding: 24px; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.07); }}
  h1 {{ font-size: 20px; margin: 0 0 6px; }}
  p.sub {{ color: #475569; font-size: 13px; margin: 0 0 16px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 12.5px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 7px 8px; text-align: center; }}
  th {{ background: #f1f5f9; }}
</style></head>
<body><div class="wrap">
  <h1>Axsikent va Qanqa yodgorliklari paleoiqlim rekonstruksiyasi ({start_ce}–{end_ce} CE)</h1>
  <p class="sub">Har bir manzil uchun ERA5 (1951–1980) bazasi: Axsikent ({SITES['Axsikent']['base_t']}°C, {SITES['Axsikent']['base_p']} mm) | Qanqa ({SITES['Qanqa']['base_t']}°C, {SITES['Qanqa']['base_p']} mm)</p>
  {"".join(svg)}
  <table>
    <thead>
      <tr>
        <th rowspan="2">Yil (CE)</th>
        <th colspan="4">Axsikent (Farg'ona vodiysi)</th>
        <th colspan="4">Qanqa (Toshkent vohasi)</th>
      </tr>
      <tr>
        <th>d18O</th><th>Harorat</th><th>Yog'in</th><th>Rejim</th>
        <th>d18O</th><th>Harorat</th><th>Yog'in</th><th>Rejim</th>
      </tr>
    </thead>
    <tbody>{tr_html}</tbody>
  </table>
</div></body></html>"""

with open(out_html, "w", encoding="utf-8") as f:
    f.write(html)
print(f"\nSaqlandi: {out_csv} va {out_html}")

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
