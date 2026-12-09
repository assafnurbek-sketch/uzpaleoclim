import csv
import subprocess

sources = [
    ("ks06a", "clean_ks06a.csv"),
    ("ks08", "clean_ks08.csv"),
    ("ton1", "clean_ton1.csv"),
    ("ton2", "clean_ton2.csv"),
]

merged = []
for site, fn in sources:
    with open(fn, "r", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            merged.append({
                "age_bp": float(r["age_bp"]),
                "proxy_val": float(r["proxy_val"]),
                "site": site,
            })

# Qadimgidan zamonga qarab (katta age_bp dan kichik age_bp ga) tartiblash
merged.sort(key=lambda x: x["age_bp"], reverse=True)

with open("merged_regional_d18o.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["age_bp", "proxy_val", "site"])
    writer.writeheader()
    for row in merged:
        writer.writerow(row)

print(f"Birlashtirildi: merged_regional_d18o.csv ({len(merged)} ta umumiy qator)")
subprocess.run(["python3", "uz_paleo_forecast.py", "merged_regional_d18o.csv"], check=True)
