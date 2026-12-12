import csv
import math
from collections import defaultdict

from uzpac.science.formula_policy import require_scientific_formula_use
require_scientific_formula_use("build_dual_ssp_dashboard.py", ["HOL-001","GHG-005","GHG-006"])

CO2_DATA_PATH = "data/external_sources/co2_reconstruction.csv"
SSP_DATA_PATH = "data/external_sources/ssp_scenarios.csv"


def load_co2_anchors(path=CO2_DATA_PATH):
    anchors = []
    with open(path, "r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"age_bp", "co2_ppm", "source", "citation"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("CO2 reconstruction must provide age_bp, co2_ppm, source and citation.")
        for row in reader:
            age = float(row["age_bp"])
            concentration = float(row["co2_ppm"])
            if not math.isfinite(age) or not math.isfinite(concentration) or concentration <= 0:
                raise ValueError("CO2 reconstruction contains invalid values.")
            if not row["source"].strip() or not row["citation"].strip():
                raise ValueError("Every CO2 record requires source and citation metadata.")
            anchors.append((age, concentration))
    anchors.sort(reverse=True)
    if len(anchors) < 3:
        raise ValueError("At least three sourced CO2 reconstruction points are required.")
    return anchors


def load_ssp_scenarios(path=SSP_DATA_PATH):
    scenarios = defaultdict(list)
    with open(path, "r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"scenario", "year", "co2_ppm", "source", "citation"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("SSP input must include scenario, year, co2_ppm, source and citation.")
        for row in reader:
            year = int(row["year"])
            concentration = float(row["co2_ppm"])
            if year < 2025 or not math.isfinite(concentration) or concentration <= 0:
                raise ValueError("SSP input contains invalid year or CO2 concentration.")
            if not row["source"].strip() or not row["citation"].strip():
                raise ValueError("Every SSP record requires source and citation metadata.")
            scenarios[row["scenario"].strip()].append((year, concentration))
    if len(scenarios) < 2 or any(len(values) < 2 for values in scenarios.values()):
        raise ValueError("At least two cited SSP scenarios with two or more time points are required.")
    return {name: sorted(values) for name, values in scenarios.items()}


def interp_co2(age_bp, anchors=None):
    anchors = anchors if anchors is not None else load_co2_anchors()
    if age_bp > anchors[0][0] or age_bp < anchors[-1][0]:
        raise ValueError(
            f"CO2 reconstruction coverage is {anchors[-1][0]}..{anchors[0][0]} BP; "
            f"requested {age_bp} BP is outside coverage."
        )
    for i in range(len(anchors) - 1):
        a1, c1 = anchors[i]
        a2, c2 = anchors[i + 1]
        if a1 >= age_bp >= a2:
            return c1 + ((a1 - age_bp) / (a1 - a2)) * (c2 - c1)
    raise ValueError(f"No CO2 interpolation interval found for age {age_bp} BP.")

def build_composite(sources, out_csv):
    bins = defaultdict(list)
    for fn, scale in sources:
        site_rows = []
        with open(fn, "r", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                age_yr = float(r["age_bp"]) * scale
                val = float(r["proxy_val"])
                if age_yr <= 11700.0:
                    site_rows.append((age_yr, val))
        if not site_rows:
            continue
        mean_v = sum(v for _, v in site_rows) / len(site_rows)
        for age_yr, val in site_rows:
            b = int(round(age_yr / 100.0) * 100)
            bins[b].append(val - mean_v)

    rows = []
    for b in sorted(bins.keys(), reverse=True):
        val = round(sum(bins[b]) / len(bins[b]), 4)
        rows.append({"age_bp": float(b), "val": val, "co2": interp_co2(b)})

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["age_bp", "proxy_val"])
        w.writeheader()
        for r in rows:
            w.writerow({"age_bp": r["age_bp"], "proxy_val": r["val"]})
    return rows

def fit_ridge(X, Y, lam=1e-3):
    A = [[0.0] * 3 for _ in range(3)]
    b = [0.0] * 3
    for x, y in zip(X, Y):
        for r in range(3):
            b[r] += x[r] * y
            for c in range(3):
                A[r][c] += x[r] * x[c]
    A[1][1] += lam
    A[2][2] += lam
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
    return aug[0][3], aug[1][3], aug[2][3]

def run_model(label, rows):
    X, Y = [], []
    for i in range(1, len(rows)):
        forcing = math.log(rows[i]["co2"] / 280.0)
        X.append([1.0, rows[i - 1]["val"], forcing])
        Y.append(rows[i]["val"])

    if len(X) < 10:
        raise ValueError("SSP proxy model requires at least 10 aligned observations.")
    # Chronological 80/20 holdout; no empty test slice.
    split = max(5, min(len(X) - 2, int(len(X) * 0.8)))
    tw0, tw1, tw2 = fit_ridge(X[:split], Y[:split])
    test_preds = [tw0 + tw1 * x[1] + tw2 * x[2] for x in X[split:]]
    test_rmse = math.sqrt(sum((y - p) ** 2 for y, p in zip(Y[split:], test_preds)) / len(test_preds))

    # 100% ma'lumotda yakuniy model
    w0, w1, w2 = fit_ridge(X, Y)
    preds = [w0 + w1 * x[1] + w2 * x[2] for x in X]
    y_mean = sum(Y) / len(Y)
    r2 = 1.0 - (sum((y - p) ** 2 for y, p in zip(Y, preds)) / sum((y - y_mean) ** 2 for y in Y))

    # 25 yillik qadam (100 yillik qadamning 0.25 ulushi) bilan SSP bashorati
    last_val = rows[-1]["val"]
    forecasts = {}
    for name, steps in load_ssp_scenarios().items():
        cur = last_val
        seq = []
        for year, co2_ppm in steps:
            forcing = math.log(co2_ppm / 280.0)
            target_100 = w0 + w1 * cur + w2 * forcing
            cur = round(cur + 0.25 * (target_100 - cur), 4)
            seq.append((year, co2_ppm, cur))
        forecasts[name] = seq

    print(f"=== {label} ({len(rows)} qadam) | R²={r2:.3f} | Test RMSE(20%)={test_rmse:.4f} ===")
    for name, seq in forecasts.items():
        s_str = " | ".join(f"{yr}: {val:+.3f}" for yr, _, val in seq)
        print(f"  {name:18s} -> {s_str}")
    return {"label": label, "rows": rows, "Y": Y, "preds": preds, "r2": r2, "test_rmse": test_rmse, "last_val": last_val, "forecasts": forecasts}

def render_row_svg(res, y_offset):
    rows, Y, preds = res["rows"], res["Y"], res["preds"]
    lx, ly, lw, lh = 75, y_offset + 50, 385, 270
    rx, ry, rw, rh = 535, y_offset + 50, 385, 270
    colors = {"SSP1-2.6 (Past)": "#2563eb", "SSP2-4.5 (O'rta)": "#f59e0b", "SSP5-8.5 (Yuqori)": "#dc2626"}

    a_min, a_max = min(r["age_bp"] for r in rows), max(r["age_bp"] for r in rows)
    v_min, v_max = min(min(Y), min(preds)), max(max(Y), max(preds))
    a_span, v_span = (a_max - a_min) or 1.0, (v_max - v_min) or 1.0

    real_pts, fit_pts = [], []
    for i in range(1, len(rows)):
        x = lx + ((a_max - rows[i]["age_bp"]) / a_span) * lw
        yr = ly + lh - ((Y[i - 1] - v_min) / v_span) * lh
        yp = ly + lh - ((preds[i - 1] - v_min) / v_span) * lh
        real_pts.append(f"{x:.1f},{yr:.1f}")
        fit_pts.append(f"{x:.1f},{yp:.1f}")

    all_f = [res["last_val"]] + [v for seq in res["forecasts"].values() for _, _, v in seq]
    f_min, f_max = min(all_f), max(all_f)
    pad = (f_max - f_min) * 0.2 or 0.05
    f_min -= pad
    f_max += pad
    f_span = f_max - f_min

    out = [
        f'<text x="{lx+lw/2}" y="{y_offset+28}" text-anchor="middle" font-size="14" font-weight="600">{res["label"]} Fit (R²={res["r2"]:.3f}, Test RMSE={res["test_rmse"]:.3f})</text>',
        f'<text x="{rx+rw/2}" y="{y_offset+28}" text-anchor="middle" font-size="14" font-weight="600">{res["label"]} IPCC SSP (25-yillik masshtab)</text>',
    ]
    for i in range(5):
        gy = ly + lh * i / 4
        gv = v_max - v_span * i / 4
        out.append(f'<line x1="{lx}" y1="{gy:.1f}" x2="{lx+lw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
        out.append(f'<text x="{lx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.2f}</text>')
    out.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="none" stroke="#9ca3af"/>')
    out.append(f'<polyline fill="none" stroke="#94a3b8" stroke-width="1.5" points="{" ".join(real_pts)}"/>')
    out.append(f'<polyline fill="none" stroke="#0284c7" stroke-width="1.8" points="{" ".join(fit_pts)}"/>')
    out.append(f'<text x="{lx}" y="{ly+lh+18}" font-size="11" fill="#4b5563">{a_max:.0f} BP</text>')
    out.append(f'<text x="{lx+lw}" y="{ly+lh+18}" text-anchor="end" font-size="11" fill="#4b5563">{a_min:.0f} BP</text>')

    for i in range(5):
        gy = ry + rh * i / 4
        gv = f_max - f_span * i / 4
        out.append(f'<line x1="{rx}" y1="{gy:.1f}" x2="{rx+rw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
        out.append(f'<text x="{rx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.2f}</text>')
    out.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="#9ca3af"/>')

    xs = [rx + 35, rx + 140, rx + 245, rx + 350]
    for x, lbl in zip(xs, ["Hozir", "2050", "2075", "2100"]):
        out.append(f'<text x="{x:.1f}" y="{ry+rh+18}" text-anchor="middle" font-size="11">{lbl}</text>')

    for idx, (name, seq) in enumerate(res["forecasts"].items()):
        c = colors[name]
        vals = [res["last_val"]] + [v for _, _, v in seq]
        pts = [(x, ry + rh - ((v - f_min) / f_span) * rh) for x, v in zip(xs, vals)]
        out.append(f'<polyline fill="none" stroke="{c}" stroke-width="2.2" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}"/>')
        for x, y in pts:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{c}"/>')
        ly_leg = ry + 18 + idx * 18
        out.append(f'<line x1="{rx+12}" y1="{ly_leg}" x2="{rx+30}" y2="{ly_leg}" stroke="{c}" stroke-width="2.5"/>')
        out.append(f'<text x="{rx+36}" y="{ly_leg+4}" font-size="11">{name} (2100: {vals[-1]:+.2f})</text>')
    return "\n".join(out)

d18o_rows = build_composite([
    ("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0),
    ("clean_ton1.csv", 1.0),     ("clean_ton2.csv", 1.0),
], "regional_holocene_d18o.csv")

d13c_rows = build_composite([
    ("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0),
    ("clean_d13c_ton1.csv", 1.0),     ("clean_d13c_ton2.csv", 1.0),
], "regional_holocene_d13c.csv")

res_o = run_model("d18O (Namlik/Harorat)", d18o_rows)
res_c = run_model("d13C (Qurg'oqchilik/O'simlik)", d13c_rows)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="980" height="760" viewBox="0 0 980 760" style="background:#fff;font-family:system-ui,sans-serif;">
{render_row_svg(res_o, 10)}
<line x1="40" y1="380" x2="940" y2="380" stroke="#e5e7eb" stroke-dasharray="4,4"/>
{render_row_svg(res_c, 390)}
</svg>'''

html = f'''<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>Markaziy Osiyo Paleoiqlim Dashboard</title></head>
<body style="margin:24px;background:#f9fafb;display:flex;justify-content:center;">
<div style="background:#fff;padding:18px;border-radius:10px;box-shadow:0 2px 10px rgba(0,0,0,0.08);">{svg}</div>
</body></html>'''

with open("dual_isotope_ssp_dashboard.html", "w", encoding="utf-8") as f:
    f.write(html)
print("Saqlandi: dual_isotope_ssp_dashboard.html")
