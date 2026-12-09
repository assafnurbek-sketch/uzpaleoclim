import csv
import math
import random

random.seed(42)
n = 600
ages = [11700 * (1 - i / (n - 1)) for i in range(n)]
vals = [math.sin(i * 0.05) + random.gauss(0, 0.3) for i in range(n)]

low = min(vals)
high = max(vals)
bins = 5
step = (high - low) / bins

def make_hist(sub_vals):
    counts = [0] * bins
    for v in sub_vals:
        idx = int((v - low) / step)
        if idx == bins:
            idx -= 1
        counts[idx] += 1
    total = len(sub_vals)
    return [round(c / total, 3) for c in counts] if total else [0.0] * bins

rows = []
for start_age in range(11700, 0, -2000):
    end_age = max(0, start_age - 2000)
    sub = [v for a, v in zip(ages, vals) if end_age <= a <= start_age]
    vec = make_hist(sub)
    avg = round(sum(sub) / len(sub), 3)
    rows.append({
        "start_bp": start_age,
        "end_bp": end_age,
        "n_samples": len(sub),
        "avg": avg,
        "bin_1": vec[0],
        "bin_2": vec[1],
        "bin_3": vec[2],
        "bin_4": vec[3],
        "bin_5": vec[4],
    })

with open("holocene_features.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("Saqlandi: holocene_features.csv, qatorlar soni:", len(rows))
