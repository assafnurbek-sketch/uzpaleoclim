import json
import math
import os
import threading
import time
import urllib.request

CACHE_FILE = "data/soil_cache.json"

def _uzpaleo_offline_urlopen(url, *args, **kwargs):
    """Fetch live upstream data only; never synthesize scientific observations."""
    kwargs.pop("context", None)
    return urllib.request.urlopen(url, *args, **kwargs)

def _load_cache(provenance=None):
    """Load the soil cache and optionally record its read state."""
    os.makedirs("data", exist_ok=True)

    if not os.path.exists(CACHE_FILE):
        if provenance is not None:
            provenance.record(
                "cache",
                dataset_id="UZPAC-SOIL",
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
                    "cache",
                    dataset_id="UZPAC-SOIL",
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
                "cache",
                dataset_id="UZPAC-SOIL",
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
                "cache",
                dataset_id="UZPAC-SOIL",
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
                "cache",
                dataset_id="UZPAC-SOIL",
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
                "cache",
                dataset_id="UZPAC-SOIL",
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
                "cache",
                dataset_id="UZPAC-SOIL",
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
    """Legacy heuristic only; not calibrated and never used by runtime APIs."""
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
            raw = _uzpaleo_offline_urlopen(req, timeout=8).read().decode("utf-8")
            data = json.loads(raw)
            layers = data.get("properties", {}).get("layers", [])
            vals = {}
            for l in layers:
                if l.get("depths") and l["depths"][0].get("values"):
                    v = l["depths"][0]["values"].get("mean")
                    if v is not None:
                        vals[l["name"]] = v
            if all(name in vals for name in ("soc", "clay", "sand", "phh2o")):
                # SoilGrids values are converted from the documented stored units.
                soc = round(vals["soc"] / 10.0, 2)       # g/kg
                clay = round(vals["clay"] / 10.0, 1)     # %
                sand = round(vals["sand"] / 10.0, 1)     # %
                ph = round(vals["phh2o"] / 10.0, 2)      # pH
                if not (0 <= soc <= 200 and 0 <= clay <= 100 and
                        0 <= sand <= 100 and 3 <= ph <= 10):
                    return None
                return {
                    "soc_g_kg": soc, "clay_pct": clay, "sand_pct": sand, "ph": ph,
                    "source": "ISRIC_SoilGrids_v2",
                    "source_url": "https://rest.isric.org/soilgrids/v2.0/properties/query",
                    "product_version": "SoilGrids v2.0",
                    "provenance_class": "MODELLED",
                    "depth": "0-30cm",
                    "statistic": "mean",
                    "units": {"soc_g_kg": "g/kg", "clay_pct": "%", "sand_pct": "%", "ph": "pH"},
                    "latitude": float(lat), "longitude": float(lon),
                    "retrieved_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
                    "updated_at": int(time.time()), "is_fallback": False,
                }
        except Exception:
            time.sleep(1.2 * (attempt + 1))
    return None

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
            "UZPAC-SOIL",
            provenance_class="MODELLED" if (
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
                "properties": {k: res.get(k) for k in ("soc_g_kg", "clay_pct", "sand_pct", "ph")},
            },
            note="Fon rejimidagi SoilGrids qayta so'rovi natijasi.",
        )
    else:
        audit.record_missing(
            "UZPAC-SOIL",
            reason=failure_reason,
        )

    audit.record(
        "cache_update",
        dataset_id="UZPAC-SOIL",
        provenance_class="MODELLED" if cache_updated else "UNAVAILABLE",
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

def get_soilgrids_properties(lat, lon, provenance=None):
    """Return source-backed SoilGrids predictions, never ancient-soil observations."""
    lat, lon = float(lat), float(lon)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid latitude/longitude.")
    key = "{:.3f}_{:.3f}".format(lat, lon)
    cache = _load_cache(provenance)
    now = int(time.time())
    required = ("soc_g_kg", "clay_pct", "sand_pct", "ph")
    cached = cache.get(key)
    if isinstance(cached, dict):
        fresh = (
            cached.get("source") == "ISRIC_SoilGrids_v2"
            and cached.get("provenance_class") == "MODELLED"
            and cached.get("is_fallback") is False
            and cached.get("source_url") == "https://rest.isric.org/soilgrids/v2.0/properties/query"
            and cached.get("product_version") == "SoilGrids v2.0"
            and cached.get("depth") == "0-30cm"
            and cached.get("statistic") == "mean"
            and cached.get("units") == {"soc_g_kg": "g/kg", "clay_pct": "%", "sand_pct": "%", "ph": "pH"}
            and cached.get("latitude") == lat and cached.get("longitude") == lon
            and isinstance(cached.get("retrieved_utc"), str)
            and isinstance(cached.get("updated_at"), (int, float))
            and 0 <= now - cached["updated_at"] < 30 * 86400
            and all(isinstance(cached.get(k), (int, float)) and math.isfinite(cached[k]) for k in required)
            and 0 <= cached["soc_g_kg"] <= 200
            and 0 <= cached["clay_pct"] <= 100 and 0 <= cached["sand_pct"] <= 100
            and 3 <= cached["ph"] <= 10
        )
        if fresh:
            if provenance is not None:
                provenance.record("soilgrids_cache", dataset_id="UZPAC-SOIL", provenance_class="MODELLED",
                    source_kind="local_cache", file_path=CACHE_FILE, status="fresh_model_prediction_used",
                    method="soilgrids_v2_cached_profile",
                    parameters={"cache_key": key, "age_seconds": now - cached["updated_at"], "depth": "0-30cm"},
                    note="SoilGrids spatial model prediction; not a measured profile or ancient-soil observation.")
            return dict(cached)
    live = _fetch_isric_soilgrids(lat, lon)
    if live is not None:
        cache[key] = live
        _save_cache(cache, provenance)
        if provenance is not None:
            provenance.record("soilgrids_live", dataset_id="UZPAC-SOIL", provenance_class="MODELLED",
                source_kind="remote_api", source_ref="https://rest.isric.org/soilgrids/v2.0/properties/query",
                status="retrieved", method="soilgrids_v2_properties_query",
                parameters={"latitude": lat, "longitude": lon, "depth": "0-30cm", "statistic": "mean",
                    "properties": list(required), "score": "not calculated; empirical bonitet heuristic disabled"},
                note="SoilGrids modelled surface-soil properties are retained separately from archaeological soil evidence.")
        return live
    if provenance is not None:
        provenance.record_missing("UZPAC-SOIL", reason="SoilGrids source-specific metadata or live response unavailable; no IDW, elevation heuristic, default, or ancient-soil substitution is applied.")
    return None


def get_soilgrids_profile(lat, lon, provenance=None):
    """Deprecated scalar API: bonitet is blocked; use get_soilgrids_properties for raw predictions."""
    if provenance is not None:
        provenance.record_missing(
            "UZPAC-SOIL-BONITET",
            reason="No locally calibrated bonitet model exists. Scalar score output is disabled; use get_soilgrids_properties() for source-labelled modern MODELLED properties.",
        )
    return None

if __name__ == "__main__":
    test_sites = [
        ("Axsikent", 40.88, 71.45),
        ("Qanqa", 40.87, 69.00),
        ("Chilhujra", 39.75, 68.78),
        ("Afrosiyob", 39.67, 66.99),
        ("Poykent", 39.58, 64.01),
    ]
    for name, la, lo in test_sites:
        profile = get_soilgrids_properties(la, lo)
        print(f"  {name:12s}: SoilGrids model prediction = {profile if profile else 'UNAVAILABLE'}; ancient-soil inference and bonitet score are disabled.")

