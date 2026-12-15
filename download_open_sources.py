import csv
import json
import os
import re
import urllib.request

OUT_DIR = "data/external_sources"
os.makedirs(OUT_DIR, exist_ok=True)

def fetch_url(url, timeout=35):
    """Fetch a real upstream response with default TLS certificate verification."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (PaleoClimateResearch/1.0)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()

print("=" * 80)
print("4 TA OCHIQ PALEOIQLIM VA AGRO-GIDROLOGIYA MANBASINI YUKLASH")
print("=" * 80)

# -------------------------------------------------------------------------
# 1. GIDROLOGIYA: Open-Meteo GloFAS River Discharge API (Axsikent, Qanqa, Chilhujra)
# -------------------------------------------------------------------------
print("\n[1/4] GloFAS Daryo oqimi (River Discharge) bazasi yuklanmoqda...")
sites = {
    "Axsikent_Sirdaryo": (40.88, 71.45),
    "Qanqa_Ohangaron":   (40.87, 69.00),
    "Chilhujra_Tog":     (39.75, 68.78),
}
hydro_summary = []
for name, (lat, lon) in sites.items():
    out_json = os.path.join(OUT_DIR, f"glofas_{name}.json")
    url = (
        f"https://flood-api.open-meteo.com/v1/flood?"
        f"latitude={lat}&longitude={lon}&start_date=1984-01-01&end_date=2024-12-31"
        f"&daily=river_discharge"
    )
    try:
        raw = fetch_url(url)
        with open(out_json, "wb") as f:
            f.write(raw)
        data = json.loads(raw.decode("utf-8"))
        vals = [v for v in data.get("daily", {}).get("river_discharge", []) if v is not None]
        mean_q = round(sum(vals) / len(vals), 2) if vals else 0.0
        max_q = round(max(vals), 2) if vals else 0.0
        hydro_summary.append((name, mean_q, max_q, out_json))
        print(f"  ✓ {name:18s}: O'rtacha oqim = {mean_q} m3/s | Maksimal toshqin = {max_q} m3/s -> {out_json}")
    except Exception as e:
        print(f"  ! {name} yuklashda xato: {e}")

# -------------------------------------------------------------------------
# 2. ARXEOBOTANIKA VA EKINLAR: Neotoma API (Markaziy Osiyo) + FAO EcoCrop jadvali
# -------------------------------------------------------------------------
print("\n[2/4] Arxeobotanika (Neotoma Central Asia) va FAO Ekin parametrlari yaratilmoqda...")
neotoma_out = os.path.join(OUT_DIR, "neotoma_central_asia_sites.json")
try:
    # Markaziy Osiyo (36°-45°N, 64°-78°E) paleoekologiya va gulchang nuqtalari
    neo_url = "https://api.neotomadb.org/v2.0/data/sites?loc=POLYGON((64%2036,78%2036,78%2045,64%2045,64%2036))&limit=200"
    raw_neo = fetch_url(neo_url)
    with open(neotoma_out, "wb") as f:
        f.write(raw_neo)
    neo_data = json.loads(raw_neo.decode("utf-8"))
    n_sites = len(neo_data.get("data", []))
    print(f"  ✓ Neotoma Paleoecology API: Markaziy Osiyodan {n_sites} ta arxeobotanik/gulchang nuqtasi yuklandi -> {neotoma_out}")
except Exception as e:
    print(f"  ! Neotoma API ogohlantirish: {e}")

# Provisional hand-curated crop thresholds; not an official FAO EcoCrop export and not source-verified.
ecocrop_out = os.path.join(OUT_DIR, "fao_ecocrop_central_asia.csv")
crops = [
    {"crop": "Bug'doy (Triticum aestivum)",   "t_min_C": 3.0,  "t_opt_min_C": 15.0, "t_opt_max_C": 23.0, "p_min_mm": 250, "p_opt_mm": 450, "gdd_req": 1600},
    {"crop": "Arpa (Hordeum vulgare)",        "t_min_C": 2.0,  "t_opt_min_C": 14.0, "t_opt_max_C": 22.0, "p_min_mm": 200, "p_opt_mm": 380, "gdd_req": 1350},
    {"crop": "Tariq (Panicum miliaceum)",     "t_min_C": 8.0,  "t_opt_min_C": 20.0, "t_opt_max_C": 30.0, "p_min_mm": 180, "p_opt_mm": 350, "gdd_req": 1200},
    {"crop": "Sholi (Oryza sativa)",          "t_min_C": 12.0, "t_opt_min_C": 22.0, "t_opt_max_C": 32.0, "p_min_mm": 800, "p_opt_mm": 1200,"gdd_req": 2200},
    {"crop": "Uzum (Vitis vinifera)",         "t_min_C": 10.0, "t_opt_min_C": 18.0, "t_opt_max_C": 28.0, "p_min_mm": 250, "p_opt_mm": 500, "gdd_req": 1800},
    {"crop": "G'o'za (Gossypium herbaceum)",  "t_min_C": 14.0, "t_opt_min_C": 24.0, "t_opt_max_C": 34.0, "p_min_mm": 400, "p_opt_mm": 700, "gdd_req": 2400},
]
with open(ecocrop_out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(crops[0].keys()))
    w.writeheader()
    w.writerows(crops)
print(f"  ✓ Vaqtinchalik, manbasi tasdiqlanmagan ekin parametrlar jadvali saqlandi (rasmiy FAO EcoCrop eksporti emas) -> {ecocrop_out}")

# -------------------------------------------------------------------------
# 3. KO'L CHO'KINDILARI VA MUZ O'ZAKLARI: NOAA Paleoclimatology (Issiqko'l & Guliya)
# -------------------------------------------------------------------------
print("\n[3/4] NOAA Paleoclimatology (Issiqko'l va Guliya muz o'zagi) qidirilmoqda...")
noaa_studies = {
    "issyk_kul_5528": "https://www.ncei.noaa.gov/pub/data/paleo/paleolimnology/asia/",
    "guliya_ice_2437": "https://www.ncei.noaa.gov/pub/data/paleo/icecore/trop/guliya/",
}
for label, dir_url in noaa_studies.items():
    try:
        listing = fetch_url(dir_url).decode("utf-8", errors="ignore")
        txt_links = sorted(set(re.findall(r'href="([^"]+\.txt)"', listing, re.IGNORECASE)))
        # Issiqko'l uchun 'issyk' yoki 'ricketts' fayllarini, Guliya uchun barcha .txt larni olish
        if "issyk" in label:
            txt_links = [x for x in txt_links if any(k in x.lower() for k in ("issyk", "ricketts", "kyrg"))]
        for fn in txt_links[:5]:
            dest = os.path.join(OUT_DIR, f"{label}_{os.path.basename(fn)}")
            if not os.path.exists(dest):
                with open(dest, "wb") as f:
                    f.write(fetch_url(dir_url + fn))
            print(f"  ✓ Yuklandi: {dest}")
    except Exception as e:
        print(f"  ! {label} katalogidan olishda xato: {e}")

# -------------------------------------------------------------------------
# 4. QUYOSH RADIATSIYASI (TSI) VA VULQON FAOLLIGI (NOAA Forcing)
# -------------------------------------------------------------------------
print("\n[4/4] NOAA Quyosh (TSI) va Vulqon (Volcanic Forcing) qatorlari yuklanmoqda...")
forcing_dirs = {
    "solar_tsi": "https://www.ncei.noaa.gov/pub/data/paleo/climate_forcing/solar_variability/",
    "volcanic":  "https://www.ncei.noaa.gov/pub/data/paleo/climate_forcing/volcanic/",
}
for label, f_url in forcing_dirs.items():
    try:
        listing = fetch_url(f_url).decode("utf-8", errors="ignore")
        txt_links = sorted(set(re.findall(r'href="([^"]+\.txt)"', listing, re.IGNORECASE)))
        # Eng dolzarb global rekonstruksiya fayllarini tanlash
        chosen = [x for x in txt_links if any(k in x.lower() for k in ("steinhilber", "wu2018", "sigl", "gao", "crowley", "toohey"))] or txt_links[:3]
        for fn in chosen[:3]:
            dest = os.path.join(OUT_DIR, f"{label}_{os.path.basename(fn)}")
            if not os.path.exists(dest):
                with open(dest, "wb") as f:
                    f.write(fetch_url(f_url + fn))
            print(f"  ✓ Yuklandi: {dest}")
    except Exception as e:
        print(f"  ! {label} yuklashda xato: {e}")

print("\n" + "=" * 80)
print(f"BARCHA FAYLLAR '{OUT_DIR}/' PAPKASIGA SAQLANDI.")
os.system(f"ls -lh {OUT_DIR}")
