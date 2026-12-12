import csv
import math

from uzpac.science.formula_policy import require_scientific_formula_use
require_scientific_formula_use("train_co2_ssp_model.py", ["GHG-005","GHG-006"])

# 1. Haqiqiy Golotsen va zamonaviy CO2 (ppm) tayanch nuqtalari (EPICA Dome C / Law Dome / Mauna Loa)
CO2_ANCHORS = [
    (11700, 265.0),
    (10000, 263.0),
    (8000,  260.0),
    (6000,  265.0),
    (4000,  273.0),
    (2000,  279.0),
    (500,   282.0),
    (100,   285.0),  # ~1850
    (0,     311.0),  # 1950
    (-50,   369.0),  # 2000
    (-100,  390.0),  # ~2008-2015 (Tonnel'naya oxirgi nuqtasi -58 BP)
]

def interp_co2(age_bp):
    if age_bp >= CO2_ANCHORS[0][0]:
        return CO2_ANCHORS[0][1]
    if age_bp <= CO2_ANCHORS[-1][0]:
        return CO2_ANCHORS[-1][1]
    for i in range(len(CO2_ANCHORS) - 1):
        a1, c1 = CO2_ANCHORS[i]
        a2, c2 = CO2_ANCHORS[i + 1]
        if a1 >= age_bp >= a2:
            t = (a1 - age_bp) / (a1 - a2)
            return c1 + t * (c2 - c1)
    return 280.0

# 2. Ma'lumotlarni o'qish (qadimgidan zamonga qarab)
rows = []
with open("regional_holocene_d18o.csv", "r", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        age = float(r["age_bp"])
        val = float(r["proxy_val"])
        rows.append({"age_bp": age, "d18o": val, "co2": interp_co2(age)})

rows.sort(key=lambda r: r["age_bp"], reverse=True)

# 3. Xususiyatlar (features): [1, oldingi d18O, ln(CO2/280)] -> maqsad: joriy d18O
X, Y = [], []
for i in range(1, len(rows)):
    forcing = math.log(rows[i]["co2"] / 280.0)
    X.append([1.0, rows[i - 1]["d18o"], forcing])
    Y.append(rows[i]["d18o"])

# 3x3 Ridge regressiya yechimi: (X^T X + lambda*I) w = X^T Y
lam = 1e-3
A = [[0.0] * 3 for _ in range(3)]
b = [0.0] * 3
for x, y in zip(X, Y):
    for r in range(3):
        b[r] += x[r] * y
        for c in range(3):
            A[r][c] += x[r] * x[c]
A[1][1] += lam
A[2][2] += lam

# Gauss usuli bilan yechish
aug = [A[i] + [b[i]] for i in range(3)]
for i in range(3):
    piv = aug[i][i]
    for j in range(i, 4):
        aug[i][j] /= piv
    for k in range(3):
        if k != i:
            f_val = aug[k][i]
            for j in range(i, 4):
                aug[k][j] -= f_val * aug[i][j]
w0, w1, w2 = aug[0][3], aug[1][3], aug[2][3]

# Model aniqligi (R^2 va RMSE)
preds = [w0 + w1 * x[1] + w2 * x[2] for x in X]
y_mean = sum(Y) / len(Y)
ss_res = sum((y - p) ** 2 for y, p in zip(Y, preds))
ss_tot = sum((y - y_mean) ** 2 for y in Y)
r2 = 1.0 - (ss_res / ss_tot)
rmse = math.sqrt(ss_res / len(Y))

print(f"Model o'qitildi ({len(Y)} qadam) | R^2 = {r2:.4f} | RMSE = {rmse:.4f}")
print(f"Koeffitsiyentlar: intercept={w0:.4f}, lag_d18O={w1:.4f}, CO2_forcing={w2:.4f}")
print("-" * 66)

# 4. IPCC SSP ssenariylari (2050, 2075, 2100 yillar uchun CO2 ppm)
ssp_scenarios = {
    "SSP1-2.6 (Past)":   [(2050, 445), (2075, 440), (2100, 430)],
    "SSP2-4.5 (O'rta)":  [(2050, 500), (2075, 550), (2100, 585)],
    "SSP5-8.5 (Yuqori)": [(2050, 560), (2075, 750), (2100, 1050)],
}

last_val = rows[-1]["d18o"]
out_rows = []
print(f"{'Ssenariy':18s} | {'Yil':4s} | {'CO2(ppm)':8s} | {'Bashorat d18O'}")
print("-" * 66)

for name, steps in ssp_scenarios.items():
    cur = last_val
    for year, co2_ppm in steps:
        forcing = math.log(co2_ppm / 280.0)
        cur = round(w0 + w1 * cur + w2 * forcing, 4)
        out_rows.append({"scenario": name, "year": year, "co2_ppm": co2_ppm, "pred_d18o": cur})
        print(f"{name:18s} | {year:<4d} | {co2_ppm:<8d} | {cur:+.4f}")

with open("ssp_forecast.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["scenario", "year", "co2_ppm", "pred_d18o"])
    writer.writeheader()
    writer.writerows(out_rows)

# 5. HTML/SVG grafik yaratish
colors = {"SSP1-2.6 (Past)": "#2563eb", "SSP2-4.5 (O'rta)": "#f59e0b", "SSP5-8.5 (Yuqori)": "#dc2626"}
by_sc = {k: [r["pred_d18o"] for r in out_rows if r["scenario"] == k] for k in ssp_scenarios}
all_f = [r["pred_d18o"] for r in out_rows] + [last_val]
f_min, f_max = min(all_f), max(all_f)
pad = (f_max - f_min) * 0.15 or 0.05
f_min -= pad
f_max += pad
f_span = f_max - f_min

W, H = 960, 420
lx, ly, lw, lh = 75, 55, 380, 290
rx, ry, rw, rh = 535, 55, 380, 290

# Chap grafik: Haqiqiy vs Model (fit)
a_min, a_max = min(r["age_bp"] for r in rows), max(r["age_bp"] for r in rows)
v_min = min(min(Y), min(preds))
v_max = max(max(Y), max(preds))
a_span, v_span = (a_max - a_min) or 1.0, (v_max - v_min) or 1.0

real_pts, fit_pts = [], []
for i in range(1, len(rows)):
    x = lx + ((a_max - rows[i]["age_bp"]) / a_span) * lw
    yr = ly + lh - ((Y[i - 1] - v_min) / v_span) * lh
    yp = ly + lh - ((preds[i - 1] - v_min) / v_span) * lh
    real_pts.append(f"{x:.1f},{yr:.1f}")
    fit_pts.append(f"{x:.1f},{yp:.1f}")

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#fff;font-family:system-ui,sans-serif;">',
    f'<text x="{lx+lw/2}" y="28" text-anchor="middle" font-size="14" font-weight="600">Haqiqiy d18O vs ML Model (R²={r2:.3f})</text>',
    f'<text x="{rx+rw/2}" y="28" text-anchor="middle" font-size="14" font-weight="600">IPCC SSP CO2 Bashorati (2025–2100)</text>',
]

for i in range(5):
    gy = ly + lh * i / 4
    gv = v_max - v_span * i / 4
    svg.append(f'<line x1="{lx}" y1="{gy:.1f}" x2="{lx+lw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{lx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.2f}</text>')
svg.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="none" stroke="#9ca3af"/>')
svg.append(f'<polyline fill="none" stroke="#94a3b8" stroke-width="1.5" points="{" ".join(real_pts)}"/>')
svg.append(f'<polyline fill="none" stroke="#0284c7" stroke-width="1.8" points="{" ".join(fit_pts)}"/>')
svg.append(f'<text x="{lx}" y="{ly+lh+18}" font-size="11" fill="#4b5563">{a_max:.0f} BP</text>')
svg.append(f'<text x="{lx+lw}" y="{ly+lh+18}" text-anchor="end" font-size="11" fill="#4b5563">{a_min:.0f} BP</text>')
svg.append(f'<line x1="{lx+12}" y1="{ly+16}" x2="{lx+30}" y2="{ly+16}" stroke="#94a3b8" stroke-width="2"/>')
svg.append(f'<text x="{lx+35}" y="{ly+20}" font-size="11">Haqiqiy</text>')
svg.append(f'<line x1="{lx+12}" y1="{ly+34}" x2="{lx+30}" y2="{ly+34}" stroke="#0284c7" stroke-width="2"/>')
svg.append(f'<text x="{lx+35}" y="{ly+38}" font-size="11">ML Fit</text>')

for i in range(5):
    gy = ry + rh * i / 4
    gv = f_max - f_span * i / 4
    svg.append(f'<line x1="{rx}" y1="{gy:.1f}" x2="{rx+rw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
    svg.append(f'<text x="{rx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.2f}</text>')
svg.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="#9ca3af"/>')

xs = [rx + 35, rx + 140, rx + 245, rx + 350]
for x, yr_lbl in zip(xs, ["Hozir", "2050", "2075", "2100"]):
    svg.append(f'<text x="{x:.1f}" y="{ry+rh+18}" text-anchor="middle" font-size="11">{yr_lbl}</text>')

for idx, (name, vals) in enumerate(by_sc.items()):
    c = colors[name]
    seq = [last_val] + vals
    pts = [(x, ry + rh - ((v - f_min) / f_span) * rh) for x, v in zip(xs, seq)]
    svg.append(f'<polyline fill="none" stroke="{c}" stroke-width="2.2" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
    for x, y in pts:
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{c}"/>')
    ly_leg = ry + 18 + idx * 18
    svg.append(f'<line x1="{rx+12}" y1="{ly_leg}" x2="{rx+30}" y2="{ly_leg}" stroke="{c}" stroke-width="2.5"/>')
    svg.append(f'<text x="{rx+36}" y="{ly_leg+4}" font-size="11">{name} (2100: {vals[-1]:+.2f})</text>')

svg.append("</svg>")
html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>IPCC SSP Paleoiqlim ML</title></head>
<body style="margin:24px;background:#f9fafb;display:flex;justify-content:center;">
<div style="background:#fff;padding:16px;border-radius:10px;box-shadow:0 2px 10px rgba(0,0,0,0.08);">
{"".join(svg)}
</div></body></html>"""

with open("ssp_forecast_chart.html", "w", encoding="utf-8") as f:
    f.write(html)
print("Saqlandi: ssp_forecast.csv va ssp_forecast_chart.html")
