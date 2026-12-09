import csv

with open("real_input_template.csv", "r", newline="") as f:
    rows = sorted(csv.DictReader(f), key=lambda r: float(r["age_bp"]), reverse=True)

vals = [float(r["proxy_val"]) for r in rows]
low = min(vals)
high = max(vals)
bins = 5
step = (high - low) / bins if high > low else 1.0

counts = [0] * bins
for v in vals:
    idx = int((v - low) / step)
    if idx >= bins:
        idx = bins - 1
    elif idx < 0:
        idx = 0
    counts[idx] += 1

total = len(vals) or 1
norm_bins = [round(c / total, 4) for c in counts]

out_row = {
    "n_rows": len(vals),
    "min_proxy": round(low, 4),
    "max_proxy": round(high, 4),
    "bin_1": norm_bins[0],
    "bin_2": norm_bins[1],
    "bin_3": norm_bins[2],
    "bin_4": norm_bins[3],
    "bin_5": norm_bins[4],
}

with open("real_bins_summary.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=out_row.keys())
    writer.writeheader()
    writer.writerow(out_row)

print("Saqlandi: real_bins_summary.csv")
print("Taqsimot (bin_1..bin_5):", norm_bins)
