import json
import math
import os
import ssl
import threading
import time
import urllib.request

CACHE_FILE = "data/soil_cache.json"
ctx = ssl.create_default_context()

def _load_cache():
    os.makedirs("data", exist_ok=True)
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def _save_cache(cache):
    os.makedirs("data", exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)

def _calc_bonitet(soc, clay, sand, ph):
    # O'zbekiston voha va tog'oldi tuproqlari uchun agro-bonitet (0-100)
    soc_score = min(35.0, soc * 1.4)
    # Loamy (qumoq: clay ~20-28%, sand ~35-45%) eng qulay mexanik tarkib
    texture_penalty = abs(clay - 24.0) * 0.45 + abs(sand - 40.0) * 0.25
    texture_score = max(10.0, 35.0 - texture_penalty)
    # Optimal pH 6.8 - 7.8
    ph_score = max(8.0, 30.0 - abs(ph - 7.3) * 8.5)
    return round(min(98.0, max(30.0, soc_score + texture_score + ph_score)), 1)

def _fetch_isric_soilgrids(lat, lon):
    url = (
        f"https://rest.isric.org/soilgrids/v2.0/properties/query?"
        f"lon={lon}&lat={lat}&property=clay&property=sand&property=soc&property=phh2o"
        f"&depth=0-30cm&value=mean"
    )
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "UzPaleoClim-SelfHealing/1.0"})
            raw = urllib.request.urlopen(req, timeout=8, context=ctx).read().decode("utf-8")
            data = json.loads(raw)
            layers = data.get("properties", {}).get("layers", [])
            vals = {}
            for l in layers:
                if l.get("depths") and l["depths"][0].get("values"):
                    v = l["depths"][0]["values"].get("mean")
                    if v is not None:
                        vals[l["name"]] = v
            if len(vals) >= 3:
                soc = round((vals.get("soc", 120) / 10.0), 2)     # g/kg
                clay = round((vals.get("clay", 220) / 10.0), 1)   # %
                sand = round((vals.get("sand", 380) / 10.0), 1)   # %
                ph = round((vals.get("phh2o", 75) / 10.0), 2)     # pH
                score = _calc_bonitet(soc, clay, sand, ph)
                return {
                    "score": score, "soc": soc, "clay": clay, "sand": sand, "ph": ph,
                    "source": "ISRIC_SoilGrids_v2", "provenance_class": "MODELLED", "updated_at": int(time.time()), "is_fallback": False
                }
        except Exception:
            time.sleep(1.2 * (attempt + 1))
    return None

def _fetch_openmeteo_fallback(lat, lon):
    # Muqobil ochiq manba: Open-Meteo Elevation + Soil Moisture asosida mintaqaviy baholash
    try:
        url = f"https://api.open-meteo.com/v1/elevation?latitude={lat}&longitude={lon}"
        req = urllib.request.Request(url, headers={"User-Agent": "UzPaleoClim/1.0"})
        elev = json.loads(urllib.request.urlopen(req, timeout=5, context=ctx).read().decode("utf-8")).get("elevation", [450])[0]
        # Balandlik va kenglikka qarab O'zbekiston voha (lyoss/bo'z tuproq) vs cho'l (qumloq) modeli
        if elev > 550:
            soc, clay, sand, ph = 14.5, 25.0, 36.0, 7.3
        elif elev > 300:
            soc, clay, sand, ph = 11.8, 22.5, 41.0, 7.5
        else:
            soc, clay, sand, ph = 7.2, 14.0, 62.0, 7.9
        return {
            "score": _calc_bonitet(soc, clay, sand, ph),
            "soc": soc, "clay": clay, "sand": sand, "ph": ph,
            "source": "AutoFallback_GeoModel", "provenance_class": "MODELLED", "method": "elevation-based heuristic; not a soil measurement", "updated_at": int(time.time()), "is_fallback": True
        }
    except Exception:
        return {
            "score": None, "soc": None, "clay": None, "sand": None, "ph": None,
            "source": "Unavailable", "provenance_class": "UNAVAILABLE",
            "method": "No SoilGrids or elevation data could be retrieved; no numeric default is fabricated.",
            "updated_at": int(time.time()), "is_fallback": True
        }

def _background_heal(key, lat, lon):
    res = _fetch_isric_soilgrids(lat, lon)
    if res:
        cache = _load_cache()
        cache[key] = res
        _save_cache(cache)

def get_soilgrids_profile(lat, lon, include_metadata=False):
    key = f"{lat:.3f}_{lon:.3f}"
    cache = _load_cache()
    now = int(time.time())

    # 1. Agar keshda haqiqiy ISRIC ma'lumoti bo'lsa (30 kungacha yangi hisoblanadi)
    if key in cache:
        rec = cache[key]
        is_verified_soilgrids = (
            rec.get("source") == "ISRIC_SoilGrids_v2"
            and rec.get("provenance_class") == "MODELLED"
            and not rec.get("is_fallback")
            and isinstance(rec.get("score"), (int, float))
        )
        is_labelled_fallback = (
            rec.get("is_fallback") is True
            and rec.get("source") in {"Spatial_IDW_Interpolation", "AutoFallback_GeoModel", "Unavailable"}
        )
        if is_verified_soilgrids and (now - rec.get("updated_at", 0) < 30 * 86400):
            return rec if include_metadata else rec["score"]
        if is_labelled_fallback:
            threading.Thread(target=_background_heal, args=(key, lat, lon), daemon=True).start()
            return rec if include_metadata else rec.get("score")

        # Legacy cache without provenance is not trusted as a soil measurement.

    # 2. ISRIC SoilGrids v2.0 dan olishga urinish
    live = _fetch_isric_soilgrids(lat, lon)
    if live:
        cache[key] = live
        _save_cache(cache)
        return live if include_metadata else live["score"]

    # 3. Keshdagi yaqin nuqtalardan IDW interpolyatsiya (Spatial Self-Healing)
    valid_neighbors = []
    for k_old, r_old in cache.items():
        is_verified_neighbor = (
            r_old.get("source") == "ISRIC_SoilGrids_v2"
            and r_old.get("provenance_class") == "MODELLED"
            and r_old.get("is_fallback") is False
            and isinstance(r_old.get("score"), (int, float))
        )
        if is_verified_neighbor:
            try:
                olat, olon = map(float, k_old.split("_"))
            except (TypeError, ValueError):
                continue
            d = math.hypot((lat - olat) * 111.0, (lon - olon) * 85.0)
            if d < 120.0:
                valid_neighbors.append((1.0 / max(d, 0.5), r_old["score"]))

    if valid_neighbors:
        idw_score = round(sum(w * s for w, s in valid_neighbors) / sum(w for w, _ in valid_neighbors), 1)
        fb = {
            "score": idw_score, "source": "Spatial_IDW_Interpolation",
            "provenance_class": "MODELLED",
            "method": "inverse-distance weighting from nearby SoilGrids cache points",
            "updated_at": now, "is_fallback": True,
        }
        cache[key] = fb
        _save_cache(cache)
        threading.Thread(target=_background_heal, args=(key, lat, lon), daemon=True).start()
        return fb if include_metadata else idw_score

    # 4. Muqobil GeoModel + fonda o'zini yangilash
    fb = _fetch_openmeteo_fallback(lat, lon)
    cache[key] = fb
    _save_cache(cache)
    threading.Thread(target=_background_heal, args=(key, lat, lon), daemon=True).start()
    return fb if include_metadata else fb["score"]

if __name__ == "__main__":
    test_sites = [
        ("Axsikent", 40.88, 71.45),
        ("Qanqa", 40.87, 69.00),
        ("Chilhujra", 39.75, 68.78),
        ("Afrosiyob", 39.67, 66.99),
        ("Poykent", 39.58, 64.01),
    ]
    for name, la, lo in test_sites:
        sc = get_soilgrids_profile(la, lo)
        c = _load_cache().get(f"{la:.3f}_{lo:.3f}", {})
        print(f"  ✓ {name:12s}: Bonitet = {sc} / 100 | Manba: {c.get('source')} | Gumus(SOC)={c.get('soc')} g/kg, Loy={c.get('clay')}%, pH={c.get('ph')}")

