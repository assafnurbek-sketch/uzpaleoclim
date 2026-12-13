"""Legacy output disabled until registered formulas pass scientific validation."""
from uzpac.science.formula_policy import require_scientific_formula_use


import csv
import sys

# Foydalanish: python3 uz_paleo_forecast.py [fayl.csv] [yosh_ustuni] [qiymat_ustuni] [co2_ustuni]
input_file = sys.argv[1] if len(sys.argv) > 1 else "real_input_template.csv"
age_col = sys.argv[2] if len(sys.argv) > 2 else "age_bp"
val_col = sys.argv[3] if len(sys.argv) > 3 else "proxy_val"
co2_col = sys.argv[4] if len(sys.argv) > 4 else "co2_ppm"

with open(input_file, "r", newline="") as f:
    raw_rows = [
        r for r in csv.DictReader(f)
        if r.get(age_col) not in (None, "", "NA") and r.get(val_col) not in (None, "", "NA")
    ]

rows = sorted(raw_rows, key=lambda r: float(r[age_col]), reverse=True)
vals = [float(r[val_col]) for r in rows]

# Agar CSV faylda CO2 ustuni bo'lmasa, standart Golotsen-zamonaviy o'sish chizig'i qo'llaniladi
if co2_col in rows[0] and rows[0][co2_col] not in (None, "", "NA"):
    co2s = [float(r[co2_col]) for r in rows]
else:
    n = len(rows)
    co2s = [round(260.0 + (120.0 * (i / max(1, n - 1)) ** 3), 2) for i in range(n)]

# 1. 5 ustunli histogramma (ehtimollik zichligi)
low, high = min(vals), max(vals)
bins = 5
step = (high - low) / bins if high > low else 1.0
counts = [0] * bins
for v in vals:
    idx = min(bins - 1, max(0, int((v - low) / step)))
    counts[idx] += 1
base_bins = [round(c / len(vals), 4) for c in counts]

# 2. Tarixiy siljish (delta) va oxirgi CO2 o'sish nisbati
deltas = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
mean_delta = sum(deltas) / len(deltas) if deltas else 0.0
last_val = vals[-1]
last_ratio = (co2s[-1] / co2s[-2]) if len(co2s) >= 2 and co2s[-2] else 1.0

scenarios = {"past": 1.05, "medium": 1.15, "high": 1.30}
out_rows = []

for name, r_val in scenarios.items():
    cur_val = last_val
    cur_bins = list(base_bins)
    weight = r_val / last_ratio
    for s in range(1, 4):
        cur_val = round(cur_val + mean_delta * weight, 4)
        shifted = [max(0.0, cur_bins[i] + (0.02 * (i - 2) * weight)) for i in range(5)]
        total = sum(shifted) or 1.0
        cur_bins = [round(x / total, 4) for x in shifted]
        out_rows.append({
            "scenario": name,
            "step": f"T+{s}",
            "co2_ratio": r_val,
            "pred_proxy": cur_val,
            "bin_1": cur_bins[0],
            "bin_2": cur_bins[1],
            "bin_3": cur_bins[2],
            "bin_4": cur_bins[3],
            "bin_5": cur_bins[4],
        })

with open("final_forecast.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=out_rows[0].keys())
    writer.writeheader()
    writer.writerows(out_rows)

print(f"Fayl: {input_file} | Qatorlar: {len(rows)} | Boshlang'ich oxirgi qiymat: {last_val}")
print("-" * 68)
print(f"{'Ssenariy':10s} | {'Qadam':5s} | {'CO2_ratio':9s} | {'Bashorat':10s} | {'Bin_1..Bin_5'}")
print("-" * 68)
for r in out_rows:
    b_str = f"[{r['bin_1']}, {r['bin_2']}, {r['bin_3']}, {r['bin_4']}, {r['bin_5']}]"
    print(f"{r['scenario']:10s} | {r['step']:5s} | {str(r['co2_ratio']):9s} | {str(r['pred_proxy']):10s} | {b_str}")


require_scientific_formula_use(["SCEN-001","GHG-005"])
