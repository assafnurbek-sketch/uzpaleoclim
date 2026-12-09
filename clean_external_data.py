import csv
import sys

if len(sys.argv) < 5:
    print("Foydalanish: python3 clean_external_data.py <input_file> <output_file> <age_col_idx> <val_col_idx>")
    sys.exit(1)

in_file = sys.argv[1]
out_file = sys.argv[2]
age_idx = int(sys.argv[3])
val_idx = int(sys.argv[4])

cleaned = []
with open(in_file, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        parts = line.split("\t") if "\t" in line else line.split(",")
        if len(parts) <= max(age_idx, val_idx):
            continue
        try:
            age = float(parts[age_idx].strip())
            val = float(parts[val_idx].strip())
            if val in (-999.0, -9999.0, 999.0, 9999.0):
                continue
            cleaned.append({"age_bp": age, "proxy_val": val})
        except ValueError:
            continue

cleaned.sort(key=lambda r: r["age_bp"], reverse=True)

with open(out_file, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["age_bp", "proxy_val"])
    writer.writeheader()
    writer.writerows(cleaned)

print(f"Tozalandi: {in_file} -> {out_file} ({len(cleaned)} qator)")
