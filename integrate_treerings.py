import csv

from uzpac.science.formula_policy import require_scientific_formula_use

import glob
import math
import os
from collections import defaultdict


require_scientific_formula_use(["TR-001", "TR-002"])

rwl_files = sorted(glob.glob("data/treerings/*-rwl-noaa.txt"))
year_z_series = defaultdict(list)
summary = []

for path in rwl_files:
    fn = os.path.basename(path)
    lat, lon, site = 0.0, 0.0, fn
    rows = []
    header = None

    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if s.startswith("#"):
                if "Northernmost_Latitude:" in s:
                    lat = float(s.split(":", 1)[1].strip())
                elif "Easternmost_Longitude:" in s:
                    lon = float(s.split(":", 1)[1].strip())
                elif "Site_Name:" in s:
                    site = s.split(":", 1)[1].strip()
                continue
            parts = s.split("\t")
            if header is None:
                header = parts
                continue
            try:
                yr = int(float(parts[0]))
            except ValueError:
                continue
            vals = []
            for cell in parts[1:]:
                try:
                    v = float(cell)
                    if v > 0 and v < 900:  # -999 yoki 999 NA qiymatlarni chiqarib tashlash
                        vals.append(v)
                except ValueError:
                    pass
            if vals:
                rows.append((yr, sum(vals) / len(vals)))

    if len(rows) < 20:
        continue

    # Har bir daraxt qatorini Z-ballga keltirish (yoshga bog'liq trendni yumshatish bilan)
    mean_v = sum(v for _, v in rows) / len(rows)
    std_v = math.sqrt(sum((v - mean_v) ** 2 for _, v in rows) / len(rows)) or 1.0
    for yr, v in rows:
        year_z_series[yr].append((v - mean_v) / std_v)

    yrs = [r[0] for r in rows]
    summary.append((fn, min(yrs), max(yrs), len(yrs), lat, lon, site))

print("{:<23s} | {:<15s} | {:<8s} | {}".format("Fayl", "Yillar oralig'i", "Uzunligi", "Joy nomi"))
print("-" * 82)
for fn, y0, y1, n, lat, lon, site in summary:
    print(f"{fn:23s} | {y0:>6d} – {y1:<6d} | {n:4d} yil | {site[:32]}")

# Umumiy Tyan-Shan / Farg'ona master xronologiyasini saqlash
master_rows = []
for yr in sorted(year_z_series.keys()):
    arr = year_z_series[yr]
    master_rows.append({
        "year_CE": yr,
        "treering_z": round(sum(arr) / len(arr), 4),
        "n_sites": len(arr),
    })

os.makedirs("data", exist_ok=True)
with open("data/kyrg_treering_master.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["year_CE", "treering_z", "n_sites"])
    w.writeheader()
    w.writerows(master_rows)

print(f"\nSaqlandi: data/kyrg_treering_master.csv ({master_rows[0]['year_CE']}–{master_rows[-1]['year_CE']} CE, jami {len(master_rows)} yil)")
