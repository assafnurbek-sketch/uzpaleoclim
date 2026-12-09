import csv

# 1. 1950-2025 meteo qatorini o'qish
meteo = []
with open("data/uzb_meteo_1950_2025.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        meteo.append((int(r["year"]), float(r["temp_mean_C"]), float(r["precip_mm"])))

# 2. Kalibrlangan 2050-2100 prognozni o'qish
cal_rows = []
with open("results/uzb_calibrated_temp_precip_2100.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        cal_rows.append(r)

# 3. GHG integratsiya jadvalidan CH4, N2O, RF va d13C ni olish
ghg_map = {}
with open("results/uzb_paleo_ghg_integrated_2100.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        ghg_map[(r["scenario"], r["year"])] = r

W, H = 980, 320
lx, ly, lw, lh = 75, 45, 400, 215
rx, ry, rw, rh = 540, 45, 390, 215

yrs = [m[0] for m in meteo]
temps = [m[1] for m in meteo]
x_min, x_max = min(yrs), max(yrs)
t_min, t_max = min(temps) - 0.3, max(temps) + 0.3

# 5 yillik sirpanuvchi o'rtacha (trend chizig'i)
smooth_t = []
for i in range(len(temps)):
    w_slice = temps[max(0, i - 2):min(len(temps), i + 3)]
    smooth_t.append(sum(w_slice) / len(w_slice))

def to_pts(xs, ys, bx, by, bw, bh, xmin, xmax, ymin, ymax):
    return " ".join(
        f"{bx + ((x - xmin)/(xmax - xmin))*bw:.1f},{by + bh - ((y - ymin)/(ymax - ymin))*bh:.1f}"
        for x, y in zip(xs, ys)
    )

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#fff;font-family:system-ui,sans-serif;">',
    f'<text x="{lx+lw/2}" y="25" text-anchor="middle" font-size="14" font-weight="600">O\'zbekiston instrumental harorati (1950–2025, ERA5)</text>',
    f'<text x="{rx+rw/2}" y="25" text-anchor="middle" font-size="14" font-weight="600">2100-yilga harorat prognozi (°C, SSP ssenariylari)</text>',
]

for i in range(5):
    gy = ly + lh * i / 4
    gv = t_max - (t_max - t_min) * i / 4
    svg.append(f'<line x1="{lx}" y1="{gy:.1f}" x2="{lx+lw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{lx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.1f}°</text>')
svg.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="none" stroke="#9ca3af"/>')
svg.append(f'<polyline fill="none" stroke="#93c5fd" stroke-width="1.3" points="{to_pts(yrs, temps, lx, ly, lw, lh, x_min, x_max, t_min, t_max)}"/>')
svg.append(f'<polyline fill="none" stroke="#1d4ed8" stroke-width="2.3" points="{to_pts(yrs, smooth_t, lx, ly, lw, lh, x_min, x_max, t_min, t_max)}"/>')

for yt in [1950, 1970, 1990, 2010, 2025]:
    xt = lx + ((yt - x_min) / (x_max - x_min)) * lw
    svg.append(f'<text x="{xt:.1f}" y="{ly+lh+18}" text-anchor="middle" font-size="11" fill="#4b5563">{yt}</text>')

# O'ng grafik: 2015-2025 o'rtachasi (15.22°C) -> 2050 -> 2075 -> 2100
p_min, p_max = 14.5, 18.0
for i in range(6):
    gy = ry + rh * i / 5
    gv = p_max - (p_max - p_min) * i / 5
    svg.append(f'<line x1="{rx}" y1="{gy:.1f}" x2="{rx+rw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{rx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.1f}°</text>')
svg.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="#9ca3af"/>')

xs = [rx + 35, rx + 140, rx + 245, rx + 355]
for x, lbl in zip(xs, ["Hozir", "2050", "2075", "2100"]):
    svg.append(f'<text x="{x:.1f}" y="{ry+rh+18}" text-anchor="middle" font-size="11">{lbl}</text>')

sc_colors = {"SSP1-2.6 (Past)": "#2563eb", "SSP2-4.5 (O'rta)": "#f59e0b", "SSP5-8.5 (Yuqori)": "#dc2626"}
for idx, (sc, col) in enumerate(sc_colors.items()):
    vals = [15.22] + [float(r["projected_mean_T_C"]) for r in cal_rows if r["scenario"] == sc]
    pts = [(x, ry + rh - ((v - p_min) / (p_max - p_min)) * rh) for x, v in zip(xs, vals)]
    svg.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.3" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
    for x, y in pts:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{col}"/>')
    ly_l = ry + 16 + idx * 17
    svg.append(f'<line x1="{rx+12}" y1="{ly_l}" x2="{rx+30}" y2="{ly_l}" stroke="{col}" stroke-width="2.5"/>')
    svg.append(f'<text x="{rx+36}" y="{ly_l+4}" font-size="11">{sc}: {vals[-1]:.2f}°C</text>')

svg.append("</svg>")

rows_html = ""
for r in cal_rows:
    g = ghg_map.get((r["scenario"], r["year"]), {})
    rows_html += f"""<tr>
      <td>{r['scenario']}</td><td>{r['year']}</td><td>{r['CO2e_ppm']}</td>
      <td>{r['est_uzb_ghg_MtCO2e']}</td><td>{r['pred_d18o']}</td><td>{g.get('pred_d13c', '')}</td>
      <td><b>{r['delta_T_vs_1951_1980_C']} °C</b></td><td><b>{r['projected_mean_T_C']} °C</b></td>
      <td>{r['projected_precip_mm']} mm ({r['precip_change_pct']}%)</td>
    </tr>"""

html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>O'zbekiston Paleoiqlim + GHG AI Hisoboti</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #f8fafc; color: #0f172a; margin: 24px; }}
  .wrap {{ max-width: 1020px; margin: 0 auto; background: #fff; padding: 24px; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.07); }}
  h1 {{ font-size: 20px; margin: 0 0 6px; }}
  p.sub {{ color: #475569; font-size: 13px; margin: 0 0 18px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 18px; font-size: 13px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 8px 9px; text-align: center; }}
  th {{ background: #f1f5f9; font-weight: 600; }}
  td:first-child, th:first-child {{ text-align: left; }}
</style></head>
<body><div class="wrap">
  <h1>O'zbekiston iqlim o'zgarishi AI modeli: Paleoiqlim + GHG + Instrumental kalibratsiya</h1>
  <p class="sub">Kesang & Tonnel'naya speleotemlari + OWID/PRIMAP/EDGAR (1990–2025) + ERA5 Meteo (1950–2025, bazaviy norma: 13.06 °C, 594.1 mm)</p>
  {"".join(svg)}
  <table>
    <thead><tr>
      <th>Ssenariy</th><th>Yil</th><th>CO2e (ppm)</th><th>UZB GHG (MtCO2e)</th>
      <th>d18O</th><th>d13C</th><th>dT (vs 1951–80)</th><th>Prognoz T (°C)</th><th>Yog'ingarchilik</th>
    </tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
</div></body></html>"""

with open("results/complete_uzb_climate_ai_report.html", "w", encoding="utf-8") as f:
    f.write(html)
print("Saqlandi: results/complete_uzb_climate_ai_report.html")
