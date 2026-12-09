import csv
import subprocess

files = ["clean_ks06a.csv", "clean_ks08.csv", "clean_ton1.csv", "clean_ton2.csv"]
summary_rows = []

for fn in files:
    subprocess.run(["python3", "uz_paleo_forecast.py", fn], check=True, stdout=subprocess.DEVNULL)
    with open("final_forecast.csv", "r", newline="") as f:
        f_rows = [r for r in csv.DictReader(f) if r["step"] == "T+3"]
    by_sc = {r["scenario"]: r for r in f_rows}
    summary_rows.append({
        "dataset": fn,
        "past_T3": by_sc["past"]["pred_proxy"],
        "med_T3": by_sc["medium"]["pred_proxy"],
        "high_T3": by_sc["high"]["pred_proxy"],
        "high_bin5": by_sc["high"]["bin_5"],
    })

with open("combined_cave_summary.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=summary_rows[0].keys())
    writer.writeheader()
    writer.writerows(summary_rows)

print(f"{'Dataset':18s} | {'Past(T+3)':9s} | {'Med(T+3)':9s} | {'High(T+3)':9s} | {'High_bin5'}")
print("-" * 64)
for r in summary_rows:
    print(f"{r['dataset']:18s} | {r['past_T3']:9s} | {r['med_T3']:9s} | {r['high_T3']:9s} | {r['high_bin5']}")
