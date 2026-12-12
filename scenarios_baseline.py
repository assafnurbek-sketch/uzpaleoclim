import csv

from uzpac.science.formula_policy import require_scientific_formula_use
require_scientific_formula_use("scenarios_baseline.py", ["SCEN-001","GHG-006"])

with open("climate_with_ghg.csv", "r", newline="") as f:
    rows = list(csv.DictReader(f))

avgs = [float(r["avg"]) for r in rows]
ratios = [float(r["co2_ratio"]) for r in rows]

deltas = [avgs[i] - avgs[i - 1] for i in range(1, len(avgs))]
mean_delta = sum(deltas) / len(deltas) if deltas else 0.0

last_avg = avgs[-1]
last_ratio = ratios[-1] if ratios[-1] else 1.0

scenarios = {
    "Past (ratio=1.05)": 1.05,
    "O'rta (ratio=1.15)": 1.15,
    "Yuqori (ratio=1.30)": 1.30,
}

print(f"Boshlang'ich nuqta: avg={last_avg}, last_ratio={last_ratio}, mean_delta={mean_delta:+.4f}")
for name, r_val in scenarios.items():
    pred = round(last_avg + mean_delta * (r_val / last_ratio), 4)
    print(f"{name:22s} -> bashorat avg: {pred}")
