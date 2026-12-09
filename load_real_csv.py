import csv

# Namuna sifatida haqiqiy formatdagi input fayl yaratish (keyin o'zingizning fayl bilan almashtirasiz)
sample_rows = [
    {"age_bp": 11000, "proxy_val": 0.12, "co2_ppm": 261.0},
    {"age_bp": 9500,  "proxy_val": 0.28, "co2_ppm": 264.5},
    {"age_bp": 7500,  "proxy_val": 0.19, "co2_ppm": 268.0},
    {"age_bp": 5500,  "proxy_val": -0.05, "co2_ppm": 272.0},
    {"age_bp": 4200,  "proxy_val": -0.34, "co2_ppm": 276.5},
    {"age_bp": 2500,  "proxy_val": -0.11, "co2_ppm": 280.0},
    {"age_bp": 500,   "proxy_val": 0.08, "co2_ppm": 284.0},
    {"age_bp": 0,     "proxy_val": 0.31, "co2_ppm": 380.0},
]

with open("real_input_template.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["age_bp", "proxy_val", "co2_ppm"])
    writer.writeheader()
    writer.writerows(sample_rows)

# Faylni o'qib, CO2 nisbatini hisoblash
with open("real_input_template.csv", "r", newline="") as f:
    data = sorted(csv.DictReader(f), key=lambda r: float(r["age_bp"]), reverse=True)

prev_co2 = None
for r in data:
    co2 = float(r["co2_ppm"])
    ratio = round(co2 / prev_co2, 4) if prev_co2 else 1.0
    prev_co2 = co2
    print(f"Age={int(float(r['age_bp'])):5d} BP | proxy={float(r['proxy_val']):+.2f} | CO2={co2:5.1f} | ratio={ratio}")
