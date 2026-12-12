"""Legacy output disabled until registered formulas pass scientific validation."""
from uzpac.science.formula_policy import require_scientific_formula_use


import csv

with open("climate_with_ghg.csv", "r", newline="") as f:
    rows = list(csv.DictReader(f))

avgs = [float(r["avg"]) for r in rows]
ratios = [float(r["co2_ratio"]) for r in rows]

# Har bir qadamda avg o'zgarishi va CO2 nisbatini solishtirish
deltas = [round(avgs[i] - avgs[i - 1], 4) for i in range(1, len(avgs))]
mean_delta = sum(deltas) / len(deltas) if deltas else 0.0

# Shartli kelajak ssenariysi: CO2 nisbati 1.15 bo'lsa, avg qanday o'zgarishi mumkin?
future_ratio = 1.15
last_ratio = ratios[-1]
last_avg = avgs[-1]
scaled_delta = mean_delta * (future_ratio / last_ratio) if last_ratio else mean_delta
predicted_next_avg = round(last_avg + scaled_delta, 4)

print("Oxirgi davr avg:", last_avg, "| Oxirgi CO2 ratio:", last_ratio)
print("O'rtacha o'zgarish (delta):", round(mean_delta, 4))
print(f"Ssenariy (ratio={future_ratio}) uchun bazaviy avg bashorati: {predicted_next_avg}")


require_scientific_formula_use(["SCEN-001"])
