import csv

with open("holocene_features.csv", "r", newline="") as f:
    rows = list(csv.DictReader(f))

# Golotsen davri uchun shartli CO2 (ppm) ko'rsatkichlari (qadimgidan zamonga qarab)
ghg_vals = [260.0, 265.0, 270.0, 278.0, 285.0, 360.0]

prev_co2 = None
out_rows = []
for i, r in enumerate(rows):
    co2 = ghg_vals[i] if i < len(ghg_vals) else 400.0
    ratio = round(co2 / prev_co2, 4) if prev_co2 else 1.0
    prev_co2 = co2

    new_r = dict(r)
    new_r["co2_ppm"] = co2
    new_r["co2_ratio"] = ratio
    out_rows.append(new_r)

with open("climate_with_ghg.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=out_rows[0].keys())
    writer.writeheader()
    writer.writerows(out_rows)

print("Yangi fayl tayyor: climate_with_ghg.csv")
for r in out_rows:
    print(f"{r['start_bp']}-{r['end_bp']} BP | avg={r['avg']} | CO2={r['co2_ppm']} | ratio={r['co2_ratio']}")
