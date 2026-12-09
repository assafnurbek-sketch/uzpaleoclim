import csv

try:
    import matplotlib.pyplot as plt
except ImportError:
    print("matplotlib topilmadi. O'rnatish uchun: pip3 install matplotlib")
    raise SystemExit(1)

ages = []
proxies = []
with open("merged_regional_d18o.csv", "r", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        ages.append(float(r["age_bp"]))
        proxies.append(float(r["proxy_val"]))

# Oxirgi 500 ta qator (eng yaqin davrlar) bo'yicha tarixiy qism
tail_ages = ages[-500:] if len(ages) > 500 else ages
tail_vals = proxies[-500:] if len(proxies) > 500 else proxies

scenarios = {"past": [], "medium": [], "high": []}
with open("final_forecast.csv", "r", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        sc = r["scenario"]
        if sc in scenarios:
            scenarios[sc].append(float(r["pred_proxy"]))

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))

ax1.plot(tail_ages, tail_vals, linewidth=1.2)
ax1.invert_xaxis()
ax1.set_title("Tarixiy d18O (oxirgi qatorlar)")
ax1.set_xlabel("Age (cal yr BP)")
ax1.set_ylabel("d18O")
ax1.grid(True, alpha=0.3)

steps = ["T+1", "T+2", "T+3"]
for name, vals in scenarios.items():
    ax2.plot(steps, vals, marker="o", label=name)

ax2.set_title("3 qadamli ssenariy bashorati (d18O)")
ax2.set_xlabel("Kelajak qadam")
ax2.set_ylabel("Bashorat qiymati")
ax2.legend()
ax2.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig("paleo_forecast_chart.png", dpi=150)
print("Saqlandi: paleo_forecast_chart.png")
