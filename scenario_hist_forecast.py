import csv

from uzpac.science.formula_policy import require_scientific_formula_use
require_scientific_formula_use("scenario_hist_forecast.py", ["SCEN-001","GHG-006"])

with open("climate_with_ghg.csv", "r", newline="") as f:
    rows = list(csv.DictReader(f))

bins_cols = ["bin_1", "bin_2", "bin_3", "bin_4", "bin_5"]
last_row = rows[-1]
last_ratio = float(last_row["co2_ratio"]) if float(last_row["co2_ratio"]) else 1.0

# Har bir bin bo'yicha oxirgi va o'rtacha ulushni hisoblash
last_bins = [float(last_row[c]) for c in bins_cols]
mean_bins = [
    sum(float(r[c]) for r in rows) / len(rows)
    for c in bins_cols
]

scenarios = {
    "Past (ratio=1.05)": 1.05,
    "O'rta (ratio=1.15)": 1.15,
    "Yuqori (ratio=1.30)": 1.30,
}

for name, r_val in scenarios.items():
    weight = r_val / last_ratio
    raw_vec = [
        max(0.0, last_bins[i] + (mean_bins[i] - last_bins[i]) * 0.2 * weight)
        for i in range(5)
    ]
    total = sum(raw_vec) or 1.0
    norm_vec = [round(x / total, 3) for x in raw_vec]
    print(f"{name:22s} -> hist: {norm_vec}")
