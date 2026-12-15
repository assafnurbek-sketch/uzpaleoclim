import os
import re
import urllib.request

BASE_URL = "https://www.ncei.noaa.gov/pub/data/paleo/treering/chronologies/asia/"

print("NOAA Osiyo dendroxronologiya katalogi skanerlanmoqda...")
html = urllib.request.urlopen(BASE_URL, timeout=30).read().decode("utf-8", errors="ignore")

# Markaziy Osiyo (Qirg'iziston, Tojikiston, O'zbekiston, Qozog'iston, Tyan-Shan) prefikslari
prefixes = ("kyrg", "taj", "uzb", "kaz", "tien", "pamir", "alta")
files = sorted(set(re.findall(r'href="([a-z0-9_-]+-noaa\.txt)"', html, re.IGNORECASE)))
ca_files = [f for f in files if f.lower().startswith(prefixes)]

print(f"Topilgan Markaziy Osiyo xronologiya fayllari ({len(ca_files)} ta):")
for fn in ca_files[:15]:
    out_path = os.path.join("data/treerings", fn)
    if not os.path.exists(out_path):
        urllib.request.urlretrieve(BASE_URL + fn, out_path)
    # Fayl sarlavhasidan joylashuv va yillar oralig'ini o'qish
    site_info, years_info = "", ""
    with open(out_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("#") and ("Site_Name:" in line or "Northernmost_Latitude:" in line or "Earliest_Year:" in line or "Most_Recent_Year:" in line):
                site_info += line.strip("# \n") + " | "
            if not line.startswith("#") and line.strip():
                break
    print(f"  -> {fn}: {site_info[:110]}")
