import csv
import subprocess

datasets = [
    ("d18O (merged)", "merged_regional_d18o.csv"),
    ("d13C (merged)", "merged_regional_d13c.csv"),
]

print(f"{'Ko\'rsatkich':16s} | {'Past(T+3)':9s} | {'Med(T+3)':9s} | {'High(T+3)':9s} | {'High_bin5'}")
print("-" * 64)

for label, fn in datasets:
    subprocess.run(["python3", "uz_paleo_forecast.py", fn], check=True, stdout=subprocess.DEVNULL)
    with open("final_forecast.csv", "r", newline="", encoding="utf-8") as f:
        t3_rows = {r["scenario"]: r for r in csv.DictReader(f) if r["step"] == "T+3"}
    print(
        f"{label:16s} | "
        f"{t3_rows['past']['pred_proxy']:9s} | "
        f"{t3_rows['medium']['pred_proxy']:9s} | "
        f"{t3_rows['high']['pred_proxy']:9s} | "
        f"{t3_rows['high']['bin_5']}"
    )
