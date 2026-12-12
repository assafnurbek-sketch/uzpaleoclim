"""Legacy output disabled until registered formulas pass scientific validation."""
from uzpac.science.formula_policy import require_scientific_formula_use


import csv
import subprocess
from collections import defaultdict

# (nomi, fayl, yoshni yilga o'tkazish koeffitsiyenti)
sources = [
    ("ks06a", "clean_ks06a.csv", 1000.0),
    ("ks08",  "clean_ks08.csv",  1000.0),
    ("ton1",  "clean_ton1.csv",  1.0),
    ("ton2",  "clean_ton2.csv",  1.0),
]

bins = defaultdict(list)

for site, fn, scale in sources:
    site_rows = []
    with open(fn, "r", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            age_yr = float(r["age_bp"]) * scale
            val = float(r["proxy_val"])
            if age_yr <= 11700.0:
                site_rows.append((age_yr, val))
    if not site_rows:
        continue
    mean_val = sum(v for _, v in site_rows) / len(site_rows)
    for age_yr, val in site_rows:
        b = int(round(age_yr / 100.0) * 100)
        bins[b].append(val - mean_val)

composite = []
for b in sorted(bins.keys(), reverse=True):
    avg_anom = round(sum(bins[b]) / len(bins[b]), 4)
    composite.append({"age_bp": b, "proxy_val": avg_anom})

with open("regional_holocene_d18o.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["age_bp", "proxy_val"])
    writer.writeheader()
    writer.writerows(composite)

print(f"Yaratildi: regional_holocene_d18o.csv ({len(composite)} ta 100 yillik qadam)")
subprocess.run(["python3", "uz_paleo_forecast.py", "regional_holocene_d18o.csv"], check=True)


require_scientific_formula_use(["HOL-001"])
