import csv
import sys
import math
from collections import defaultdict

from uzpac.science.formula_policy import require_scientific_formula_use
require_scientific_formula_use("reconstruct_historical_era.py", ["ISO-001","ISO-002","ISO-003","ISO-004","ISO-005","TR-002","FOR-001"])

# Kalibratsiya parametrlari (ERA5 1951-1980 bazasi va d18O sezgirligi)
BASE_TEMP_C = 13.06
BASE_PRECIP_MM = 594.1
K_TEMP_PER_D18O = 0.80     # +1 permil d18O -> +0.80 °C
K_PREC_PER_D18O = -32.0    # +1 permil d18O -> -32.0 mm/yil

# Buyruq qatoridan yillarni olish (standart: IV asr -> 300 dan 400 gacha)
start_ce = int(sys.argv[1]) if len(sys.argv) > 1 else 300
end_ce   = int(sys.argv[2]) if len(sys.argv) > 2 else 400
bin_step = int(sys.argv[3]) if len(sys.argv) > 3 else 10  # 10 yillik qadam

# CE (milodiy yil) <-> BP (1950-yildan oldingi yil) o'girish
# Eslatma: CE = 1950 - BP  =>  BP = 1950 - CE
def ce_to_bp(ce_year):
    return 1950 - ce_year

def bp_to_ce(bp_year):
    return 1950 - bp_year

def load_highres_series(sources, step_yr):
    bins = defaultdict(list)
    for fn, scale in sources:
        site_rows = []
        with open(fn, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                age_bp = float(r["age_bp"]) * scale
                val = float(r["proxy_val"])
                if age_bp <= 11700.0:
                    site_rows.append((age_bp, val))
        if not site_rows:
            continue
        mean_v = sum(v for _, v in site_rows) / len(site_rows)
        for age_bp, val in site_rows:
            ce = bp_to_ce(age_bp)
            b = int(round(ce / step_yr) * step_yr)
            bins[b].append(val - mean_v)

    series = {}
    for b in sorted(bins.keys()):
        series[b] = round(sum(bins[b]) / len(bins[b]), 4)
    return series

# Ikkala izotopni yuqori aniqlikda yuklash
d18o_ce = load_highres_series([
    ("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0),
    ("clean_ton1.csv", 1.0),     ("clean_ton2.csv", 1.0),
], bin_step)

d13c_ce = load_highres_series([
    ("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0),
    ("clean_d13c_ton1.csv", 1.0),     ("clean_d13c_ton2.csv", 1.0),
], bin_step)

# Golotsen bo'yicha standart og'ish (Z-score uchun)
all_o = list(d18o_ce.values())
mean_o = sum(all_o) / len(all_o)
std_o = math.sqrt(sum((x - mean_o) ** 2 for x in all_o) / len(all_o)) or 1.0

# Tanlangan tarixiy davr bo'yicha nuqtalarni ajratish (bo'sh qadamlarni interpolyatsiya bilan to'ldirish)
target_years = list(range(start_ce, end_ce + 1, bin_step))
avail_o_yrs = sorted(d18o_ce.keys())
avail_c_yrs = sorted(d13c_ce.keys())

def interp_dict(d_map, sorted_keys, y):
    if y in d_map:
        return d_map[y], True
    if y <= sorted_keys[0]:
        return d_map[sorted_keys[0]], False
    if y >= sorted_keys[-1]:
        return d_map[sorted_keys[-1]], False
    for i in range(len(sorted_keys) - 1):
        y1, y2 = sorted_keys[i], sorted_keys[i + 1]
        if y1 <= y <= y2:
            v = d_map[y1] + ((y - y1) / (y2 - y1)) * (d_map[y2] - d_map[y1])
            return round(v, 4), False
    return 0.0, False

# Zamonaviy (1950 CE) tayanch anomaliyasi
ref_1950_o, _ = interp_dict(d18o_ce, avail_o_yrs, 1950)

era_records = []
for y in target_years:
    vo, exact_o = interp_dict(d18o_ce, avail_o_yrs, y)
    vc, _       = interp_dict(d13c_ce, avail_c_yrs, y)

    # 1951-1980 normasiga nisbatan harorat va yog'ingarchilik rekonstruksiyasi
    dt = round((vo - ref_1950_o) * K_TEMP_PER_D18O, 2)
    est_t = round(BASE_TEMP_C + dt, 2)
    dp = round((vo - ref_1950_o) * K_PREC_PER_D18O, 1)
    est_p = round(BASE_PRECIP_MM + dp, 1)
    z_score = round((vo - mean_o) / std_o, 2)

    # Iqlim holati klassifikatsiyasi
    if z_score > 0.75:
        regime = "Qurg'oqchil / Issiq"
    elif z_score < -0.50:
        regime = "Nam / Salqin"
    else:
        regime = "Mo'tadil (Normal)"

    era_records.append({
        "year_CE": y,
        "year_BP": ce_to_bp(y),
        "d18o_anom": vo,
        "d13c_anom": vc,
        "z_score_holocene": z_score,
        "delta_T_vs_1951_80_C": dt,
        "reconstructed_T_C": est_t,
        "reconstructed_precip_mm": est_p,
        "climate_regime": regime,
        "data_source": "To'g'ridan-to'g'ri" if exact_o else "Interpolyatsiya",
    })

# Umumiy statistika
avg_t = sum(r["reconstructed_T_C"] for r in era_records) / len(era_records)
avg_p = sum(r["reconstructed_precip_mm"] for r in era_records) / len(era_records)
driest = max(era_records, key=lambda r: r["d18o_anom"])
wettest = min(era_records, key=lambda r: r["d18o_anom"])

print("=" * 98)
print(f"TARIXIY DAVR PALEOIQLIM REKONSTRUKSIYASI: {start_ce}–{end_ce} CE (qadam: {bin_step} yil)")
print("=" * 98)
print(f"Davr o'rtacha harorati:      {avg_t:.2f} °C (1951–1980 normasiga nisbatan {avg_t - BASE_TEMP_C:+.2f} °C)")
print(f"Davr o'rtacha yog'in miqdori: {avg_p:.1f} mm/yil (1951–1980 normasiga nisbatan {avg_p - BASE_PRECIP_MM:+.1f} mm)")
print(f"Eng qurg'oqchil / issiq nuqta: {driest['year_CE']} CE (d18O={driest['d18o_anom']:+.3f}, T={driest['reconstructed_T_C']}°C, P={driest['reconstructed_precip_mm']} mm)")
print(f"Eng nam / salqin nuqta:       {wettest['year_CE']} CE (d18O={wettest['d18o_anom']:+.3f}, T={wettest['reconstructed_T_C']}°C, P={wettest['reconstructed_precip_mm']} mm)")
print("-" * 98)
print(f"{'Yil (CE)':8s} | {'BP':5s} | {'d18O':7s} | {'d13C':7s} | {'Z-ball':6s} | {'Harorat':8s} | {'Yog\'in':9s} | {'Rejim':19s} | {'Manba'}")
print("-" * 98)
for r in era_records:
    print(f"{r['year_CE']:<8d} | {r['year_BP']:<5d} | {r['d18o_anom']:+7.3f} | {r['d13c_anom']:+7.3f} | {r['z_score_holocene']:+6.2f} | {r['reconstructed_T_C']:6.2f}°C | {r['reconstructed_precip_mm']:6.1f} mm | {r['climate_regime']:19s} | {r['data_source']}")

# CSV eksport
out_csv = f"results/paleo_reconstruction_{start_ce}_{end_ce}_CE.csv"
with open(out_csv, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=era_records[0].keys())
    w.writeheader()
    w.writerows(era_records)

# HTML grafik yaratish
W, H = 960, 340
lx, ly, lw, lh = 75, 45, 400, 225
rx, ry, rw, rh = 540, 45, 385, 225

xs_y = [r["year_CE"] for r in era_records]
ys_t = [r["reconstructed_T_C"] for r in era_records]
ys_p = [r["reconstructed_precip_mm"] for r in era_records]

xmin, xmax = min(xs_y), max(xs_y)
tmin, tmax = min(ys_t) - 0.25, max(ys_t) + 0.25
pmin, pmax = min(ys_p) - 12.0, max(ys_p) + 12.0

def make_pts(xs, ys, bx, by, bw, bh, x0, x1, y0, y1):
    return [(bx + ((x - x0)/((x1 - x0) or 1))*bw, by + bh - ((y - y0)/((y1 - y0) or 1))*bh) for x, y in zip(xs, ys)]

pts_t = make_pts(xs_y, ys_t, lx, ly, lw, lh, xmin, xmax, tmin, tmax)
pts_p = make_pts(xs_y, ys_p, rx, ry, rw, rh, xmin, xmax, pmin, pmax)

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#fff;font-family:system-ui,sans-serif;">',
    f'<text x="{lx+lw/2}" y="25" text-anchor="middle" font-size="14" font-weight="600">Rekonstruksiya qilingan harorat (°C): {start_ce}–{end_ce} CE</text>',
    f'<text x="{rx+rw/2}" y="25" text-anchor="middle" font-size="14" font-weight="600">Rekonstruksiya qilingan yog\'ingarchilik (mm/yil): {start_ce}–{end_ce} CE</text>',
]

for i in range(5):
    gy = ly + lh * i / 4
    gv = tmax - (tmax - tmin) * i / 4
    svg.append(f'<line x1="{lx}" y1="{gy:.1f}" x2="{lx+lw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{lx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.2f}°</text>')
svg.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="none" stroke="#9ca3af"/>')
svg.append(f'<polyline fill="none" stroke="#dc2626" stroke-width="2.2" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts_t)}"/>')
for x, y in pts_t:
    svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#dc2626"/>')

for i in range(5):
    gy = ry + rh * i / 4
    gv = pmax - (pmax - pmin) * i / 4
    svg.append(f'<line x1="{rx}" y1="{gy:.1f}" x2="{rx+rw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{rx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.0f}</text>')
svg.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="#9ca3af"/>')
svg.append(f'<polyline fill="none" stroke="#2563eb" stroke-width="2.2" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts_p)}"/>')
for x, y in pts_p:
    svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#2563eb"/>')

for idx_tick in range(0, len(xs_y), max(1, len(xs_y)//5)):
    yt = xs_y[idx_tick]
    xt1 = lx + ((yt - xmin)/((xmax - xmin) or 1))*lw
    xt2 = rx + ((yt - xmin)/((xmax - xmin) or 1))*rw
    svg.append(f'<text x="{xt1:.1f}" y="{ly+lh+18}" text-anchor="middle" font-size="11" fill="#4b5563">{yt} CE</text>')
    svg.append(f'<text x="{xt2:.1f}" y="{ry+rh+18}" text-anchor="middle" font-size="11" fill="#4b5563">{yt} CE</text>')

svg.append("</svg>")

tr_rows = "".join(
    f"<tr><td>{r['year_CE']} CE</td><td>{r['year_BP']} BP</td><td>{r['d18o_anom']:+.3f}</td>"
    f"<td>{r['d13c_anom']:+.3f}</td><td>{r['z_score_holocene']:+.2f}</td>"
    f"<td><b>{r['reconstructed_T_C']:.2f} °C</b></td><td><b>{r['reconstructed_precip_mm']:.1f} mm</b></td>"
    f"<td>{r['climate_regime']}</td><td>{r['data_source']}</td></tr>"
    for r in era_records
)

out_html = f"results/paleo_reconstruction_{start_ce}_{end_ce}_CE.html"
html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>Paleoiqlim Rekonstruksiyasi: {start_ce}–{end_ce} CE</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #f8fafc; color: #0f172a; margin: 24px; }}
  .wrap {{ max-width: 1000px; margin: 0 auto; background: #fff; padding: 24px; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.07); }}
  h1 {{ font-size: 20px; margin: 0 0 6px; }}
  p.sub {{ color: #475569; font-size: 13px; margin: 0 0 16px; }}
  .cards {{ display: flex; gap: 12px; margin-bottom: 16px; }}
  .card {{ flex: 1; background: #f1f5f9; padding: 12px; border-radius: 8px; font-size: 13px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 13px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 7px 9px; text-align: center; }}
  th {{ background: #f1f5f9; }}
</style></head>
<body><div class="wrap">
  <h1>Tarixiy Davr Paleoiqlim Rekonstruksiyasi: {start_ce}–{end_ce} CE ({bin_step}-yillik qadam)</h1>
  <p class="sub">Kesang & Tonnel'naya g'orlari izotop qatori asosida 1951–1980 normasiga (13.06 °C, 594.1 mm) kalibrlangan tahlil</p>
  <div class="cards">
    <div class="card"><b>Davr o'rtacha harorati:</b><br>{avg_t:.2f} °C ({avg_t - BASE_TEMP_C:+.2f} °C)</div>
    <div class="card"><b>Davr o'rtacha yog'ini:</b><br>{avg_p:.1f} mm/yil ({avg_p - BASE_PRECIP_MM:+.1f} mm)</div>
    <div class="card"><b>Eng qurg'oqchil nuqta:</b><br>{driest['year_CE']} CE ({driest['reconstructed_T_C']} °C, {driest['reconstructed_precip_mm']} mm)</div>
    <div class="card"><b>Eng nam nuqta:</b><br>{wettest['year_CE']} CE ({wettest['reconstructed_T_C']} °C, {wettest['reconstructed_precip_mm']} mm)</div>
  </div>
  {"".join(svg)}
  <table>
    <thead><tr><th>Yil (CE)</th><th>Yosh (BP)</th><th>d18O</th><th>d13C</th><th>Z-ball</th><th>Harorat</th><th>Yog'ingarchilik</th><th>Iqlim rejimi</th><th>Manba</th></tr></thead>
    <tbody>{tr_rows}</tbody>
  </table>
</div></body></html>"""

with open(out_html, "w", encoding="utf-8") as f:
    f.write(html)

print(f"\nSaqlandi: {out_csv} va {out_html}")
