import os
import re
import urllib.request

BASE_URL = "https://www.ncei.noaa.gov/pub/data/paleo/treering/measurements/asia/"

print("Qirg'iziston (kyrg) va Tojikiston (taj) daraxt halqasi ma'lumotlari skanerlanmoqda...")
html = urllib.request.urlopen(BASE_URL, timeout=30).read().decode("utf-8", errors="ignore")

files = sorted(set(re.findall(r'href="((?:kyrg|taj)[0-9a-z_-]*-rwl-noaa\.txt)"', html, re.IGNORECASE)))
print(f"Jami {len(files)} ta -rwl-noaa.txt fayli topildi.\n")

for fn in files:
    out_path = os.path.join("data/treerings", fn)
    if not os.path.exists(out_path):
        data = urllib.request.urlopen(BASE_URL + fn, timeout=30).read()
        with open(out_path, "wb") as f:
            f.write(data)

    meta = {}
    with open(out_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if not line.startswith("#"):
                break
            for key in ("Site_Name", "Northernmost_Latitude", "Easternmost_Longitude", "Earliest_Year", "Most_Recent_Year"):
                if f"{key}:" in line:
                    meta[key] = line.split(":", 1)[1].strip()

    earliest = meta.get("Earliest_Year", "?")
    recent = meta.get("Most_Recent_Year", "?")
    lat = meta.get("Northernmost_Latitude", "?")
    lon = meta.get("Easternmost_Longitude", "?")
    name = meta.get("Site_Name", fn)
    print(f"{fn:24s} | Yillar: {earliest:>6s} – {recent:<6s} | Joylashuv: ({lat}, {lon}) | {name[:38]}")
