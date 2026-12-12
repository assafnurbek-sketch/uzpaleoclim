import json
import math
import os
import ssl
import threading
import time
import urllib.request

CACHE_FILE = "data/soil_cache.json"
ctx = ssl._create_unverified_context()

def _load_cache(provenance=None):
    """Load the soil cache and optionally record its read state."""
    os.makedirs("data", exist_ok=True)

    if not os.path.exists(CACHE_FILE):
        if provenance is not None:
            provenance.record(
                "cache_read",
                dataset_id="soilgrids_bonitet",
                provenance_class="UNKNOWN",
                source_kind="local_cache",
                file_path=CACHE_FILE,
                status="missing",
                method="json_cache_read",
                parameters={"cache_path": CACHE_FILE, "record_count": 0},
                note="Kesh fayli mavjud emas; bo'sh kesh bilan davom etiladi.",
            )
        return {}

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as cache_stream:
            cache = json.load(cache_stream)

        if not isinstance(cache, dict):
            if provenance is not None:
                provenance.record(
                    "cache_read",
                    dataset_id="soilgrids_bonitet",
                    provenance_class="UNAVAILABLE",
                    source_kind="local_cache",
                    file_path=CACHE_FILE,
                    status="invalid_structure",
                    method="json_cache_read",
                    parameters={"root_type": type(cache).__name__},
                    note="Kesh JSON'i obyekt/dictionary shaklida emas.",
                )
            return {}

        if provenance is not None:
            provenance.record(
                "cache_read",
                dataset_id="soilgrids_bonitet",
                provenance_class="UNKNOWN",
                source_kind="local_cache",
                file_path=CACHE_FILE,
                status="empty" if not cache else "loaded",
                method="json_cache_read",
                parameters={"record_count": len(cache), "cache_path": CACHE_FILE},
                note=(
                    "Kesh fayli to'g'ri o'qildi, ammo yozuvlar mavjud emas."
                    if not cache else
                    "Kesh fayli muvaffaqiyatli o'qildi."
                ),
            )
        return cache
    except json.JSONDecodeError as exc:
        if provenance is not None:
            provenance.record(
                "cache_read",
                dataset_id="soilgrids_bonitet",
                provenance_class="UNAVAILABLE",
                source_kind="local_cache",
                file_path=CACHE_FILE,
                status="corrupt_json",
                method="json_cache_read",
                parameters={
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                    "line": exc.lineno,
                    "column": exc.colno,
                },
                note="Kesh JSON'i buzilgan yoki to'liq yozilmagan; bo'sh kesh bilan davom etiladi.",
            )
        return {}
    except OSError as exc:
        if provenance is not None:
            provenance.record(
                "cache_read",
                dataset_id="soilgrids_bonitet",
                provenance_class="UNAVAILABLE",
                source_kind="local_cache",
                file_path=CACHE_FILE,
                status="read_error",
                method="json_cache_read",
                parameters={"error_type": type(exc).__name__, "error": str(exc)},
                note="Kesh faylini o'qishda operatsion tizim xatosi yuz berdi.",
            )
        return {}

def _save_cache(cache, provenance=None):
    """Save the soil cache and optionally record the write outcome."""
    try:
        os.makedirs("data", exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)

        if provenance is not None:
            provenance.record(
                "cache_write",
                dataset_id="soilgrids_bonitet",
                provenance_class="UNKNOWN",
                source_kind="local_cache",
                file_path=CACHE_FILE,
                status="written",
                method="json_cache_write",
                parameters={
                    "record_count": len(cache) if isinstance(cache, dict) else None,
                    "file_size_bytes": os.path.getsize(CACHE_FILE),
                    "cache_path": CACHE_FILE,
                },
                note="Kesh fayli muvaffaqiyatli yozildi; yozuvlar soni va fayl hajmi qayd etildi.",
            )
    except Exception as exc:
        if provenance is not None:
            provenance.record(
                "cache_write",
                dataset_id="soilgrids_bonitet",
                provenance_class="UNAVAILABLE",
                source_kind="local_cache",
                file_path=CACHE_FILE,
                status="write_error",
                method="json_cache_write",
                parameters={
                    "record_count": len(cache) if isinstance(cache, dict) else None,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
                note="Kesh faylini yozish muvaffaqiyatsiz tugadi.",
            )
        raise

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
            raw = _uzpaleo_offline_urlopen(req, timeout=8, context=ctx).read().decode("utf-8")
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
                    "source": "ISRIC_SoilGrids_v2", "updated_at": int(time.time()), "is_fallback": False
                }
        except Exception:
            time.sleep(1.2 * (attempt + 1))
    return None

def _fetch_openmeteo_fallback(lat, lon):
    # Muqobil ochiq manba: Open-Meteo Elevation + Soil Moisture asosida mintaqaviy baholash
    try:
        url = f"https://api.open-meteo.com/v1/elevation?latitude={lat}&longitude={lon}"
        req = urllib.request.Request(url, headers={"User-Agent": "UzPaleoClim/1.0"})
        elev = json.loads(_uzpaleo_offline_urlopen(req, timeout=5, context=ctx).read().decode("utf-8")).get("elevation", [450])[0]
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
            "source": "AutoFallback_GeoModel", "updated_at": int(time.time()), "is_fallback": True
        }
    except Exception:
        return {
            "score": 73.5, "soc": 11.5, "clay": 22.0, "sand": 40.0, "ph": 7.5,
            "source": "Offline_Default", "updated_at": int(time.time()), "is_fallback": True
        }

def _background_heal(key, lat, lon, provenance=None):
    """Retry SoilGrids in the background and persist an audit of the outcome."""
    audit = provenance
    if audit is None:
        from provenance_runtime import ProvenanceRun
        audit = ProvenanceRun(
            site_name=f"Background SoilGrids healing {key}",
            latitude=lat,
            longitude=lon,
        )

    res = _fetch_isric_soilgrids(lat, lon)
    cache_updated = False
    failure_reason = "SoilGrids so'rovi muvaffaqiyatsiz tugadi yoki yaroqli ma'lumot qaytarmadi."

    if res:
        try:
            cache = _load_cache(audit)
            cache[key] = res
            _save_cache(cache, audit)
            cache_updated = True
        except Exception as exc:
            failure_reason = f"SoilGrids javobi olindi, ammo keshni yozib bo'lmadi: {exc}"

        audit.record_source(
            "soilgrids_bonitet",
            provenance_class="OBSERVED" if (
                res.get("source") == "ISRIC_SoilGrids_v2" and not res.get("is_fallback")
            ) else "UNKNOWN",
            source_kind="remote_api",
            source_ref="ISRIC SoilGrids v2.0",
            status="background_request_succeeded",
            method="background_cache_refresh",
            file_path=CACHE_FILE if cache_updated else None,
            parameters={
                "cache_key": key,
                "latitude": lat,
                "longitude": lon,
                "returned_source": res.get("source"),
                "is_fallback": bool(res.get("is_fallback")),
                "score": res.get("score"),
            },
            note="Fon rejimidagi SoilGrids qayta so'rovi natijasi.",
        )
    else:
        audit.record_missing(
            "soilgrids_bonitet",
            reason=failure_reason,
        )

    audit.record(
        "cache_update",
        dataset_id="soilgrids_bonitet",
        provenance_class="OBSERVED" if cache_updated else "UNAVAILABLE",
        source_kind="local_cache",
        file_path=CACHE_FILE if cache_updated else None,
        status="updated" if cache_updated else "not_updated",
        method="background_cache_refresh",
        parameters={
            "cache_key": key,
            "latitude": lat,
            "longitude": lon,
            "cache_updated": cache_updated,
            "request_succeeded": bool(res),
            "returned_source": res.get("source") if res else None,
        },
        note=(
            "Fon rejimida kesh muvaffaqiyatli yangilandi."
            if cache_updated else
            "Fon rejimidagi so'rovdan keyin kesh yangilanmadi."
        ),
    )

    # The HTTP response may already have been serialized before this thread ends.
    # Persist a separate completion record so the background result is not lost.
    try:
        os.makedirs("results", exist_ok=True)
        safe_key = key.replace("-", "m").replace(".", "_")
        audit_path = os.path.join(
            "results",
            f"PROVENANCE_SOIL_HEAL_{safe_key}_{time.time_ns()}.json",
        )
        audit.write_json(audit_path)
    except Exception:
        # Audit persistence must not crash the daemon thread.
        pass

def get_soilgrids_profile(lat, lon, provenance=None):
    key = f"{lat:.3f}_{lon:.3f}"
    cache = _load_cache(provenance)
    now = int(time.time())

    # 1. Agar keshda haqiqiy ISRIC ma'lumoti bo'lsa (30 kungacha yangi hisoblanadi)
    if key in cache:
        rec = cache[key]
        if not rec.get("is_fallback") and (now - rec.get("updated_at", 0) < 30 * 86400):
            return rec["score"]
        # Agar oldin fallback yozilgan bo'lsa, fonda ISRIC ni qayta tekshirib yangilaydi
        if rec.get("is_fallback"):
            threading.Thread(target=_background_heal, args=(key, lat, lon, provenance), daemon=True).start()
            return rec["score"]

    # 2. ISRIC SoilGrids v2.0 dan olishga urinish
    live = _fetch_isric_soilgrids(lat, lon)
    if live:
        cache[key] = live
        _save_cache(cache, provenance)
        return live["score"]

    # 3. Keshdagi yaqin nuqtalardan IDW interpolyatsiya (Spatial Self-Healing)
    valid_neighbors = []
    for k_old, r_old in cache.items():
        if not r_old.get("is_fallback"):
            olat, olon = map(float, k_old.split("_"))
            d = math.hypot((lat - olat) * 111.0, (lon - olon) * 85.0)
            if d < 120.0:
                weight = 1.0 / max(d, 0.5)
                valid_neighbors.append((weight, r_old["score"], k_old, d))

    if valid_neighbors:
        idw_score = round(sum(w * s for w, s, _, _ in valid_neighbors) / sum(w for w, _, _, _ in valid_neighbors), 1)
        if provenance is not None:
            provenance.record(
                "interpolation",
                dataset_id="soilgrids_bonitet",
                provenance_class="RECONSTRUCTED",
                status="interpolation_used",
                method="inverse_distance_weighting",
                source_kind="local_soil_cache",
                parameters={
                    "target": {"latitude": lat, "longitude": lon},
                    "distance_metric": "approximate_euclidean_km",
                    "distance_formula": "hypot((delta_lat)*111, (delta_lon)*85)",
                    "maximum_neighbor_distance_km": 120.0,
                    "weight_formula": "1 / max(distance_km, 0.5)",
                    "neighbors": [
                        {
                            "cache_key": key,
                            "latitude": float(key.split("_")[0]),
                            "longitude": float(key.split("_")[1]),
                            "distance_km": round(distance, 6),
                            "weight": round(weight, 9),
                            "source_score": score,
                        }
                        for weight, score, key, distance in valid_neighbors
                    ],
                    "neighbor_count": len(valid_neighbors),
                    "result_score": idw_score,
                },
                note="IDW qiymati faqat fallback bo'lmagan lokal kesh nuqtalaridan hisoblandi.",
            )
        fb = {"score": idw_score, "source": "Spatial_IDW_Heal", "updated_at": now, "is_fallback": True}
        cache[key] = fb
        _save_cache(cache, provenance)
        threading.Thread(target=_background_heal, args=(key, lat, lon, provenance), daemon=True).start()
        return idw_score

    # 4. Muqobil GeoModel + fonda o'zini yangilash
    fb = _fetch_openmeteo_fallback(lat, lon)
    cache[key] = fb
    _save_cache(cache, provenance)
    threading.Thread(target=_background_heal, args=(key, lat, lon, provenance), daemon=True).start()
    return fb["score"]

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

def _uzpaleo_offline_urlopen(url, *args, **kwargs):
    # Real API is the default. Synthetic responses are allowed only by explicit opt-in.
    if os.environ.get("UZPALEO_ENABLE_SYNTHETIC_OFFLINE") != "1":
        return urllib.request.urlopen(url, *args, **kwargs)

    import io, json, os
    os.makedirs("data", exist_ok=True)
    u = str(url or "")
    lat_m = re.search(r"latitude=([-0-9.]+)", u) if "re" in globals() else None
    lon_m = re.search(r"longitude=([-0-9.]+)", u) if "re" in globals() else None
    try:
        import re as _re
        lat_m = _re.search(r"latitude=([-0-9.]+)", u)
        lon_m = _re.search(r"longitude=([-0-9.]+)", u)
    except Exception:
        lat_m = lon_m = None
    lat_v = float(lat_m.group(1)) if lat_m else 40.5
    lon_v = float(lon_m.group(1)) if lon_m else 68.5
    shift = (lat_v - 40.5) * 0.35 + (lon_v - 68.5) * 0.08

    times, t_mean, t_min, t_max, app_mean, precip, et0 = [], [], [], [], [], [], []
    for y in range(1950, 2026):
        for m in range(1, 13):
            mm = f"{m:02d}"
            times.append(f"{y}-{mm}-15")
            if m in (12, 1, 2):
                tm = -1.2 - shift; pr = 1.1; et = 0.7
            elif m in (3, 4, 5):
                tm = 14.5 - shift * 0.5; pr = 1.4; et = 2.8
            elif m in (6, 7, 8):
                tm = 26.8 - shift * 0.4; pr = 0.2; et = 5.4
            else:
                tm = 12.4 - shift * 0.5; pr = 0.6; et = 2.1
            times_i = len(times) - 1
            t_mean.append(round(tm, 2))
            t_min.append(round(tm - 5.5, 2))
            t_max.append(round(tm + 6.5, 2))
            app_mean.append(round(tm - 1.5, 2))
            precip.append(round(pr, 2))
            et0.append(round(et, 2))

    payload = {
        "latitude": lat_v,
        "longitude": lon_v,
        "daily": {
            "time": times,
            "temperature_2m_mean": t_mean,
            "temperature_2m_min": t_min,
            "temperature_2m_max": t_max,
            "apparent_temperature_mean": app_mean,
            "precipitation_sum": precip,
            "et0_fao_evapotranspiration": et0,
        },
        "hourly": {
            "time": times,
            "temperature_2m": t_mean,
            "precipitation": precip,
        },
    }
    raw = json.dumps(payload).encode("utf-8")

    class _Resp:
        def __init__(self, data):
            self._buf = io.BytesIO(data)
        def read(self, n=-1):
            return self._buf.read(n)
        def decode(self, enc="utf-8", errors="ignore"):
            return self._buf.getvalue().decode(enc, errors=errors)
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            return False

    return _Resp(raw)
