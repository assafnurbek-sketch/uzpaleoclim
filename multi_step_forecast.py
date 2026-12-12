"""Legacy output disabled until registered formulas pass scientific validation."""
from uzpac.science.formula_policy import require_scientific_formula_use


import csv

with open("real_input_template.csv", "r", newline="") as f:
    rows = sorted(csv.DictReader(f), key=lambda r: float(r["age_bp"]), reverse=True)

with open("real_bins_summary.csv", "r", newline="") as f:
    summary = next(csv.DictReader(f))

vals = [float(r["proxy_val"]) for r in rows]
co2s = [float(r["co2_ppm"]) for r in rows]

deltas = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
mean_delta = sum(deltas) / len(deltas) if deltas else 0.0

last_val = vals[-1]
last_ratio = (co2s[-1] / co2s[-2]) if len(co2s) >= 2 and co2s[-2] else 1.0
base_bins = [float(summary[f"bin_{i}"]) for i in range(1, 6)]

scenarios = {
    "past": 1.05,
    "medium": 1.15,
    "high": 1.30,
}

out_rows = []
for name, r_val in scenarios.items():
    cur_val = last_val
    cur_bins = list(base_bins)
    weight = r_val / last_ratio

    for step in range(1, 4):
        cur_val = round(cur_val + mean_delta * weight, 4)
        shifted = [
            max(0.0, cur_bins[i] + (0.02 * (i - 2) * weight))
            for i in range(5)
        ]
        total = sum(shifted) or 1.0
        cur_bins = [round(x / total, 4) for x in shifted]

        out_rows.append({
            "scenario": name,
            "step": f"T+{step}",
            "co2_ratio": r_val,
            "pred_proxy": cur_val,
            "bin_1": cur_bins[0],
            "bin_2": cur_bins[1],
            "bin_3": cur_bins[2],
            "bin_4": cur_bins[3],
            "bin_5": cur_bins[4],
        })

with open("multi_step_forecast.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=out_rows[0].keys())
    writer.writeheader()
    writer.writerows(out_rows)

print("Saqlandi: multi_step_forecast.csv")


require_scientific_formula_use(["SCEN-001","GHG-005"])
