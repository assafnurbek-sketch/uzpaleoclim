import csv
import sys

input_file = sys.argv[1] if len(sys.argv) > 1 else "real_input_template.csv"

with open(input_file, "r", newline="") as f:
    rows = sorted(csv.DictReader(f), key=lambda r: float(r["age_bp"]), reverse=True)

vals = [float(r["proxy_val"]) for r in rows]
co2s = [float(r["co2_ppm"]) for r in rows]

# 1. Histogramma (5 bin)
low, high = min(vals), max(vals)
bins = 5
step = (high - low) / bins if high > low else 1.0
counts = [0] * bins
for v in vals:
    idx = min(bins - 1, max(0, int((v - low) / step)))
    counts[idx] += 1
base_bins = [round(c / len(vals), 4) for c in counts]

# 2. Trend va CO2 nisbati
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

with open("pipeline_output.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=out_rows[0].keys())
    writer.writeheader()
    writer.writerows(out_rows)

print(f"Manba: {input_file} ({len(rows)} qator) -> Saqlandi: pipeline_output.csv")
for r in out_rows:
    if r["step"] == "T+3":
        print(f"{r['scenario']:6s} (T+3) | pred_proxy={r['pred_proxy']} | bin_5={r['bin_5']}")
