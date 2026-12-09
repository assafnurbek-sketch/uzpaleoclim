import csv

with open("scenarios_forecast.csv", "r", newline="") as f:
    rows = list(csv.DictReader(f))

by_name = {r["scenario"]: r for r in rows}
past = by_name["past"]
high = by_name["high"]

diff_avg = round(float(high["pred_avg"]) - float(past["pred_avg"]), 4)
diff_bin5 = round(float(high["bin_5"]) - float(past["bin_5"]), 4)

for r in rows:
    print(f"{r['scenario']:8s} | ratio={r['co2_ratio']:4s} | pred_avg={r['pred_avg']} | bin_5={r['bin_5']}")

print("-" * 55)
print(f"High vs Past pred_avg farqi: {diff_avg:+.4f}")
print(f"High vs Past bin_5 ulush farqi: {diff_bin5:+.4f}")
