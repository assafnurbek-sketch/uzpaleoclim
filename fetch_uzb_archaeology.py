import csv
import json
import math
import os
import urllib.parse
import urllib.request


def http_post(url, data_bytes, content_type="application/x-www-form-urlencoded"):
    req = urllib.request.Request(
        url,
        data=data_bytes,
        headers={
            "User-Agent": "UzPaleoClim/1.0 (Archaeological Research Platform)",
            "Content-Type": content_type,
        },
    )
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode("utf-8", errors="ignore")

def http_get(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "UzPaleoClim/1.0 (Archaeological Research Platform)",
            "Accept": "application/sparql-results+json, application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=45) as r:
        return r.read().decode("utf-8", errors="ignore")

def dist_km(lat1, lon1, lat2, lon2):
    return math.hypot((lat1 - lat2) * 111.0, (lon1 - lon2) * 85.0)

sites = []

print("[1/2] OpenStreetMap (Overpass API) dan O'zbekiston arxeologik yodgorliklari yuklanmoqda...")
overpass_query = """
[out:json][timeout:40];
area["ISO3166-1"="UZ"][admin_level=2]->.uz;
(
  node["historic"~"archaeological_site|ruins|tumulus"](area.uz);
  way["historic"~"archaeological_site|ruins|tumulus"](area.uz);
  relation["historic"~"archaeological_site|ruins|tumulus"](area.uz);
);
out center tags;
"""
try:
    raw_osm = http_post("https://overpass-api.de/api/interpreter", ("data=" + urllib.parse.quote(overpass_query)).encode("utf-8"))
    osm_data = json.loads(raw_osm)
    for el in osm_data.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name:uz") or tags.get("name") or tags.get("name:en") or tags.get("name:ru")
        if not name:
            continue
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        if lat is None or lon is None:
            continue
        site_type = tags.get("site_type") or tags.get("historic") or "archaeological_site"
        sites.append({
            "name": name.strip(),
            "lat": round(float(lat), 5),
            "lon": round(float(lon), 5),
            "type": site_type,
            "source": "OpenStreetMap"
        })
    print(f"  ✓ OpenStreetMap dan {len(sites)} ta nomlangan yodgorlik olindi.")
except Exception as e:
    print(f"  ! OpenStreetMap xatosi: {e}")

print("[2/2] Wikidata SPARQL dan O'zbekiston arxeologik yodgorliklari yuklanmoqda...")
sparql = """
SELECT ?item ?itemLabel ?coord WHERE {
  ?item wdt:P17 wd:Q265 .
  ?item wdt:P31/wdt:P279* wd:Q839954 .
  ?item wdt:P625 ?coord .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "uz,en,ru" . }
}
LIMIT 600
"""
try:
    wd_url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(sparql)
    wd_data = json.loads(http_get(wd_url))
    added_wd = 0
    for b in wd_data.get("results", {}).get("bindings", []):
        lbl = b.get("itemLabel", {}).get("value", "").strip()
        wkt = b.get("coord", {}).get("value", "")
        if not lbl or lbl.startswith("Q") or not wkt.startswith("Point("):
            continue
        parts = wkt.replace("Point(", "").replace(")", "").split()
        lon, lat = round(float(parts[0]), 5), round(float(parts[1]), 5)
        # Dublikatlarni 1.5 km radiusda birlashtirish
        if not any(dist_km(lat, lon, s["lat"], s["lon"]) < 1.5 for s in sites):
            sites.append({
                "name": lbl,
                "lat": lat,
                "lon": lon,
                "type": "archaeological_site",
                "source": "Wikidata"
            })
            added_wd += 1
    print(f"  ✓ Wikidata dan qo'shimcha {added_wd} ta noyob yodgorlik qo'shildi.")
except Exception as e:
    print(f"  ! Wikidata xatosi: {e}")

# Tayanch yodgorliklarni birinchi o'ringa qo'yish
core_presets = [
    {"name": "Axsikent (Farg'ona vodiysi)", "lat": 40.88, "lon": 71.45, "type": "shahriston", "source": "Core"},
    {"name": "Qanqa (Toshkent vohasi)",     "lat": 40.87, "lon": 69.00, "type": "shahriston", "source": "Core"},
    {"name": "Chilhujra (Ustrushona)",      "lat": 39.75, "lon": 68.78, "type": "qala",       "source": "Core"},
    {"name": "Afrosiyob (Samarqand)",       "lat": 39.67, "lon": 66.99, "type": "shahriston", "source": "Core"},
    {"name": "Poykent (Buxoro vohasi)",     "lat": 39.58, "lon": 64.01, "type": "shahriston", "source": "Core"},
    {"name": "Dalvarzintepa (Surxondaryo)", "lat": 38.22, "lon": 67.91, "type": "shahriston", "source": "Core"},
    {"name": "Sopollitepa (Sherobod)",      "lat": 37.65, "lon": 66.95, "type": "manzilgoh",  "source": "Core"},
    {"name": "Mizdaxkon (Xorazm)",          "lat": 42.40, "lon": 59.38, "type": "shahriston", "source": "Core"},
]

final_sites = list(core_presets)
for s in sorted(sites, key=lambda x: x["name"]):
    if not any(dist_km(s["lat"], s["lon"], c["lat"], c["lon"]) < 1.5 for c in final_sites):
        final_sites.append(s)

# 1. JSON (Web-Dashboard uchun)
with open("data/uzb_archaeological_sites.json", "w", encoding="utf-8") as f:
    json.dump(final_sites, f, ensure_ascii=False, indent=2)

# 2. CSV
with open("results/UZB_Archaeological_Sites.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["name", "lat", "lon", "type", "source"])
    w.writeheader()
    w.writerows(final_sites)

# 3. GeoJSON (QGIS uchun tayyor qatlam)
geojson = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]},
            "properties": {"name": s["name"], "type": s["type"], "source": s["source"]},
        }
        for s in final_sites
    ],
}
with open("results/UZB_Archaeological_Sites.geojson", "w", encoding="utf-8") as f:
    json.dump(geojson, f, ensure_ascii=False, indent=2)

print(f"\nJAMI SAQLANDI: {len(final_sites)} ta O'zbekiston arxeologik yodgorligi!")
print("  - data/uzb_archaeological_sites.json (Web-Platforma uchun)")
print("  - results/UZB_Archaeological_Sites.csv")
print("  - results/UZB_Archaeological_Sites.geojson (QGIS uchun)")
