import csv

from uzpac.science.formula_policy import require_scientific_formula_use
require_scientific_formula_use("build_final_dashboard.py", ["GHG-003","GHG-006"])

# 1. Bazaviy yilni 2024 (3 manbali to'liq yil) ga moslab 2100 jadvalini yangilash
cons_rows = []
with open("results/uzb_consensus_ghg_1990_2025.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        cons_rows.append(r)

row_2024 = next(r for r in cons_rows if r["year"] == "2024")
base_uz = float(row_2024["consensus_uzb_ghg_MtCO2e"])
base_ca = float(row_2024["ca_total_ghg_MtCO2e"])

ssp_scale = {"SSP1-2.6 (Past)": 0.72, "SSP2-4.5 (O'rta)": 1.18, "SSP5-8.5 (Yuqori)": 1.85}
proj_rows = []
with open("results/multigas_ssp_projections.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        sc = r["scenario"]
        yr = int(r["year"])
        frac = (yr - 2024) / (2100 - 2024)
        mult = 1.0 + (ssp_scale[sc] - 1.0) * frac
        row_out = dict(r)
        row_out["base_year"] = 2024
        row_out["est_uzb_consensus_ghg_MtCO2e"] = round(base_uz * mult, 1)
        row_out["est_ca_ghg_MtCO2e"] = round(base_ca * mult, 1)
        proj_rows.append(row_out)

with open("results/uzb_paleo_ghg_integrated_2100.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=proj_rows[0].keys())
    w.writeheader()
    w.writerows(proj_rows)

# 2. Yagona HTML Dashboard yaratish
years = [int(r["year"]) for r in cons_rows if r["year"] != "2025"]
owid_v = [float(r["owid_ghg_MtCO2e"]) for r in cons_rows if r["year"] != "2025"]
prim_v = [float(r["primap_ghg_MtCO2e"]) for r in cons_rows if r["year"] != "2025"]
edga_v = [float(r["edgar_ghg_MtCO2e"]) for r in cons_rows if r["year"] != "2025"]
cons_v = [float(r["consensus_uzb_ghg_MtCO2e"]) for r in cons_rows if r["year"] != "2025"]

# SVG 1: Uchala GHG manbasi taqqoslanishi (1990-2024)
W, H = 980, 340
lx, ly, lw, lh = 75, 45, 400, 230
rx, ry, rw, rh = 540, 45, 390, 230

y_min, y_max = 135.0, 235.0
y_span = y_max - y_min
x_min, x_max = min(years), max(years)
x_span = x_max - x_min

def pts_from(vals):
    return " ".join(
        f"{lx + ((yr - x_min)/x_span)*lw:.1f},{ly + lh - ((v - y_min)/y_span)*lh:.1f}"
        for yr, v in zip(years, vals)
    )

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#fff;font-family:system-ui,sans-serif;">',
    f'<text x="{lx+lw/2}" y="25" text-anchor="middle" font-size="14" font-weight="600">O\'zbekiston GHG: EDGAR vs OWID vs PRIMAP (1990–2024)</text>',
    f'<text x="{rx+rw/2}" y="25" text-anchor="middle" font-size="14" font-weight="600">2100-yilga O\'zbekiston GHG prognozi (Mt CO2e)</text>',
]

for i in range(6):
    gy = ly + lh * i / 5
    gv = y_max - y_span * i / 5
    svg.append(f'<line x1="{lx}" y1="{gy:.1f}" x2="{lx+lw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{lx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.0f}</text>')
svg.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="none" stroke="#9ca3af"/>')

series = [
    ("EDGAR", edga_v, "#dc2626", "1.6"),
    ("OWID", owid_v, "#2563eb", "1.6"),
    ("PRIMAP-hist", prim_v, "#10b981", "1.6"),
    ("Konsensus", cons_v, "#111827", "2.5"),
]
for idx, (lbl, vals, col, sw) in enumerate(series):
    svg.append(f'<polyline fill="none" stroke="{col}" stroke-width="{sw}" points="{pts_from(vals)}"/>')
    ly_l = ly + 16 + idx * 17
    svg.append(f'<line x1="{lx+12}" y1="{ly_l}" x2="{lx+30}" y2="{ly_l}" stroke="{col}" stroke-width="{sw}"/>')
    svg.append(f'<text x="{lx+36}" y="{ly_l+4}" font-size="11">{lbl} ({vals[-1]:.1f})</text>')

for yr_tick in [1990, 2000, 2010, 2020, 2024]:
    xt = lx + ((yr_tick - x_min) / x_span) * lw
    svg.append(f'<text x="{xt:.1f}" y="{ly+lh+18}" text-anchor="middle" font-size="11" fill="#4b5563">{yr_tick}</text>')

# SVG 2: SSP 2024-2100 O'zbekiston GHG prognozi
p_min, p_max = 130.0, 400.0
p_span = p_max - p_min
for i in range(6):
    gy = ry + rh * i / 5
    gv = p_max - p_span * i / 5
    svg.append(f'<line x1="{rx}" y1="{gy:.1f}" x2="{rx+rw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{rx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.0f}</text>')
svg.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="#9ca3af"/>')

xs = [rx + 35, rx + 140, rx + 245, rx + 355]
for x, lbl in zip(xs, ["2024", "2050", "2075", "2100"]):
    svg.append(f'<text x="{x:.1f}" y="{ry+rh+18}" text-anchor="middle" font-size="11">{lbl}</text>')

sc_colors = {"SSP1-2.6 (Past)": "#2563eb", "SSP2-4.5 (O'rta)": "#f59e0b", "SSP5-8.5 (Yuqori)": "#dc2626"}
for idx, (sc, col) in enumerate(sc_colors.items()):
    vals = [base_uz] + [float(r["est_uzb_consensus_ghg_MtCO2e"]) for r in proj_rows if r["scenario"] == sc]
    pts = [(x, ry + rh - ((v - p_min) / p_span) * rh) for x, v in zip(xs, vals)]
    svg.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.3" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
    for x, y in pts:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{col}"/>')
    ly_l = ry + 16 + idx * 17
    svg.append(f'<line x1="{rx+12}" y1="{ly_l}" x2="{rx+30}" y2="{ly_l}" stroke="{col}" stroke-width="2.5"/>')
    svg.append(f'<text x="{rx+36}" y="{ly_l+4}" font-size="11">{sc} -> {vals[-1]:.1f} Mt</text>')

svg.append("</svg>")

# Jadval qatorlari
tr_html = ""
for r in proj_rows:
    tr_html += f"""<tr>
      <td>{r['scenario']}</td><td>{r['year']}</td><td>{r['CO2_ppm']}</td><td>{r['CH4_ppb']}</td>
      <td><b>{r['CO2e_ppm']}</b></td><td>{r['RF_total_Wm2']}</td>
      <td><b>{r['est_uzb_consensus_ghg_MtCO2e']}</b></td><td>{r['est_ca_ghg_MtCO2e']}</td>
      <td>{r['pred_d18o']}</td><td>{r['pred_d13c']}</td>
    </tr>"""

html = f"""<!doctype html>
<html lang="uz"><head><meta charset="utf-8"><title>O'zbekiston Paleoiqlim + GHG Tizimi</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #f8fafc; color: #0f172a; margin: 24px; }}
  .wrap {{ max-width: 1020px; margin: 0 auto; background: #fff; padding: 24px; border-radius: 12px; box-shadow: 0 2px 12px rgba(0,0,0,0.07); }}
  h1 {{ font-size: 20px; margin: 0 0 6px; }}
  p.sub {{ color: #475569; font-size: 13px; margin: 0 0 18px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 18px; font-size: 13px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 8px 10px; text-align: center; }}
  th {{ background: #f1f5f9; font-weight: 600; }}
  td:first-child, th:first-child {{ text-align: left; }}
</style></head>
<body><div class="wrap">
  <h1>O'zbekiston va Markaziy Osiyo: Paleoiqlim + GHG Emissiya Integratsiyasi</h1>
  <p class="sub">Kesang & Tonnel'naya speleotemlari (Golotsen) + OWID / PRIMAP-hist / EDGAR (1990–2024) + IPCC AR6 SSP prognozi</p>
  {"".join(svg)}
  <table>
    <thead><tr>
      <th>Ssenariy</th><th>Yil</th><th>CO2 (ppm)</th><th>CH4 (ppb)</th>
      <th>CO2e (ppm)</th><th>RF (W/m²)</th>
      <th>UZB GHG (MtCO2e)</th><th>CA GHG (MtCO2e)</th>
      <th>d18O anom.</th><th>d13C anom.</th>
    </tr></thead>
    <tbody>{tr_html}</tbody>
  </table>
</div></body></html>"""

with open("results/final_uzb_paleo_ghg_dashboard.html", "w", encoding="utf-8") as f:
    f.write(html)
print("Yaratildi: results/final_uzb_paleo_ghg_dashboard.html")
