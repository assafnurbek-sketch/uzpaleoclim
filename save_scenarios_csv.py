import csv

with open("climate_with_ghg.csv", "r", newline="") as f:
    rows = list(csv.DictReader(f))

bins_cols = ["bin_1", "bin_2", "bin_3", "bin_4", "bin_5"]
avgs = [float(r["avg"]) for r in rows]
ratios = [float(r["co2_ratio"]) for r in rows]

deltas = [avgs[i] - avgs[i - 1] for i in range(1, len(avgs))]
mean_delta = sum(deltas) / len(deltas) if deltas else 0.0

last_row = rows[-1]
last_avg = avgs[-1]
last_ratio = ratios[-1] if ratios[-1] else 1.0
last_bins = [float(last_row[c]) for c in bins_cols]
mean_bins = [sum(float(r[c]) for r in rows) / len(rows) for c in bins_cols]

scenarios = [
    ("past", 1.05),
    ("medium", 1.15),
    ("high", 1.30),
]

out_rows = []
for name, r_val in scenarios:
    pred_avg = round(last_avg + mean_delta * (r_val / last_ratio), 4)
    weight = r_val / last_ratio
    raw_vec = [
        max(0.0, last_bins[i] + (mean_bins[i] - last_bins[i]) * 0.2 * weight)
        for i in range(5)
    ]
    total = sum(raw_vec) or 1.0
    norm_vec = [round(x / total, 4) for x in raw_vec]
    out_rows.append({
        "scenario": name,
        "co2_ratio": r_val,
        "pred_avg": pred_avg,
        "bin_1": norm_vec[0],
        "bin_2": norm_vec[1],
        "bin_3": norm_vec[2],
        "bin_4": norm_vec[3],
        "bin_5": norm_vec[4],
    })

with open("scenarios_forecast.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=out_rows[0].keys())
    writer.writeheader()
    writer.writerows(out_rows)

print("Saqlandi: scenarios_forecast.csv")
