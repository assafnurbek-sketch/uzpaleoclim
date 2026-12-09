import csv

ages, proxies = [], []
with open("regional_holocene_d18o.csv", "r", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        ages.append(float(r["age_bp"]))
        proxies.append(float(r["proxy_val"]))

tail_ages = ages[-500:] if len(ages) > 500 else ages
tail_vals = proxies[-500:] if len(proxies) > 500 else proxies

scenarios = {"past": [], "medium": [], "high": []}
with open("final_forecast.csv", "r", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        sc = r["scenario"]
        if sc in scenarios:
            scenarios[sc].append(float(r["pred_proxy"]))

def make_svg():
    W, H = 1040, 420
    # Chap grafik (Tarixiy d18O)
    lx, ly, lw, lh = 75, 50, 400, 300
    a_min, a_max = min(tail_ages), max(tail_ages)
    v_min, v_max = min(tail_vals), max(tail_vals)
    a_span = (a_max - a_min) or 1.0
    v_span = (v_max - v_min) or 1.0

    hist_pts = []
    for a, v in zip(tail_ages, tail_vals):
        x = lx + ((a_max - a) / a_span) * lw
        y = ly + lh - ((v - v_min) / v_span) * lh
        hist_pts.append(f"{x:.1f},{y:.1f}")

    # O'ng grafik (3 qadamli ssenariy)
    rx, ry, rw, rh = 585, 50, 400, 300
    all_f = [v for vals in scenarios.values() for v in vals]
    f_min, f_max = min(all_f), max(all_f)
    pad = (f_max - f_min) * 0.2 or 0.0005
    f_min -= pad
    f_max += pad
    f_span = (f_max - f_min) or 1.0

    colors = {"past": "#2563eb", "medium": "#f59e0b", "high": "#dc2626"}
    step_labels = ["T+1", "T+2", "T+3"]

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#fff;font-family:system-ui,sans-serif;">',
        # Sarlavhalar
        f'<text x="{lx + lw/2}" y="28" text-anchor="middle" font-size="15" font-weight="600">Golotsen d18O anomaliyasi (100 yillik qadamlar)</text>',
        f'<text x="{rx + rw/2}" y="28" text-anchor="middle" font-size="15" font-weight="600">3 qadamli ssenariy bashorati (d18O)</text>',
    ]

    # Chap grafik o'qlari va to'r
    for i in range(5):
        gy = ly + (lh * i / 4)
        gv = v_max - (v_span * i / 4)
        svg.append(f'<line x1="{lx}" y1="{gy:.1f}" x2="{lx+lw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
        svg.append(f'<text x="{lx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.2f}</text>')
    svg.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" fill="none" stroke="#9ca3af"/>')
    svg.append(f'<polyline fill="none" stroke="#0284c7" stroke-width="1.5" points="{" ".join(hist_pts)}"/>')
    svg.append(f'<text x="{lx}" y="{ly+lh+18}" font-size="11" fill="#4b5563">{a_max:.0f} BP</text>')
    svg.append(f'<text x="{lx+lw}" y="{ly+lh+18}" text-anchor="end" font-size="11" fill="#4b5563">{a_min:.0f} BP</text>')
    svg.append(f'<text x="{lx+lw/2}" y="{ly+lh+38}" text-anchor="middle" font-size="12">Age (cal yr BP)</text>')

    # O'ng grafik o'qlari va to'r
    for i in range(5):
        gy = ry + (rh * i / 4)
        gv = f_max - (f_span * i / 4)
        svg.append(f'<line x1="{rx}" y1="{gy:.1f}" x2="{rx+rw}" y2="{gy:.1f}" stroke="#e5e7eb"/>')
        svg.append(f'<text x="{rx-8}" y="{gy+4:.1f}" text-anchor="end" font-size="11" fill="#4b5563">{gv:.4f}</text>')
    svg.append(f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" fill="none" stroke="#9ca3af"/>')

    xs = [rx + 50, rx + rw/2, rx + rw - 50]
    for x, lbl in zip(xs, step_labels):
        svg.append(f'<text x="{x:.1f}" y="{ry+rh+18}" text-anchor="middle" font-size="12">{lbl}</text>')
    svg.append(f'<text x="{rx+rw/2}" y="{ry+rh+38}" text-anchor="middle" font-size="12">Kelajak qadam</text>')

    # Ssenariy chiziqlari
    for idx, (name, vals) in enumerate(scenarios.items()):
        c = colors[name]
        pts = []
        for x, v in zip(xs, vals):
            y = ry + rh - ((v - f_min) / f_span) * rh
            pts.append((x, y, v))
        pt_str = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts)
        svg.append(f'<polyline fill="none" stroke="{c}" stroke-width="2.2" points="{pt_str}"/>')
        for x, y, v in pts:
            svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{c}"/>')
        # Legenda
        ly_leg = ry + 18 + idx * 18
        svg.append(f'<line x1="{rx+14}" y1="{ly_leg}" x2="{rx+34}" y2="{ly_leg}" stroke="{c}" stroke-width="2.5"/>')
        svg.append(f'<text x="{rx+40}" y="{ly_leg+4}" font-size="12" fill="#111827">{name} (T+3: {vals[-1]:.4f})</text>')

    svg.append("</svg>")
    return "\n".join(svg)

html = f"""<!doctype html>
<html lang="uz">
<head><meta charset="utf-8"><title>Paleoiqlim bashorati</title></head>
<body style="margin:24px;background:#f9fafb;display:flex;justify-content:center;">
<div style="background:#fff;padding:16px;border-radius:10px;box-shadow:0 2px 10px rgba(0,0,0,0.08);">
{make_svg()}
</div>
</body>
</html>"""

with open("paleo_forecast_chart.html", "w", encoding="utf-8") as f:
    f.write(html)

print("Saqlandi: paleo_forecast_chart.html")
