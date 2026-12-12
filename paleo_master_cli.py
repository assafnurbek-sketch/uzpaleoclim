from integrate_all_external_sources import load_guliya_ice, load_solar_tsi, get_glofas_baseline, evaluate_crops, interp_series
import csv
import json
import math
import os
import ssl
import sys
import urllib.request
from collections import defaultdict

from provenance_runtime import ProvenanceRun

PROXIES = {
    "ks":  {"name": "Kesang Cave",      "lat": 42.87, "lon": 81.75},
    "ton": {"name": "Tonnel'naya Cave", "lat": 38.40, "lon": 67.23},
    "iss": {"name": "Issiqko'l Basin",  "lat": 42.45, "lon": 77.25},
}

NATURAL_FORCING = [
    (-200, 0.02, 0.10), (1, 0.01, 0.25), (150, 0.02, 0.30), (250, 0.08, -0.20),
    (300, 0.03, -0.10), (330, 0.02, 0.15), (350, 0.11, -0.35), (370, 0.07, -0.25),
    (400, 0.03, -0.05), (450, 0.09, -0.30), (536, 0.45, -0.85), (550, 0.22, -0.65),
    (600, 0.04, -0.10), (800, 0.02, 0.20), (950, 0.01, 0.45), (1100, 0.02, 0.40),
    (1257, 0.55, -0.50), (1450, 0.14, -0.75), (1650, 0.12, -0.95), (1815, 0.48, -0.45),
    (1950, 0.02, 0.20),
]

def interp_forcing(yr):
    if yr < NATURAL_FORCING[0][0] or yr > NATURAL_FORCING[-1][0]:
        raise ValueError(
            f"Natural-forcing table covers {NATURAL_FORCING[0][0]}..{NATURAL_FORCING[-1][0]} CE; "
            f"requested {yr} is outside coverage."
        )
    if yr == NATURAL_FORCING[0][0]:
        return NATURAL_FORCING[0][1:]
    if yr == NATURAL_FORCING[-1][0]:
        return NATURAL_FORCING[-1][1:]
    for i in range(len(NATURAL_FORCING) - 1):
        y1, v1, s1 = NATURAL_FORCING[i]
        y2, v2, s2 = NATURAL_FORCING[i + 1]
        if y1 <= yr <= y2:
            t = (yr - y1) / (y2 - y1)
            return round(v1 + t * (v2 - v1), 3), round(s1 + t * (s2 - s1), 3)
    return 0.02, 0.0

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def compute_weights(lat, lon):
    d_ks = max(haversine_km(lat, lon, PROXIES["ks"]["lat"], PROXIES["ks"]["lon"]), 1.0)
    d_ton = max(haversine_km(lat, lon, PROXIES["ton"]["lat"], PROXIES["ton"]["lon"]), 1.0)
    d_iss = max(haversine_km(lat, lon, PROXIES["iss"]["lat"], PROXIES["iss"]["lon"]), 1.0)
    w1, w2, w3 = 1.0 / (d_ks ** 1.5), 1.0 / (d_ton ** 1.5), 0.65 / (d_iss ** 1.5)
    s = w1 + w2 + w3
    return round(w1 / s, 3), round(w2 / s, 3), round(w3 / s, 3)

def get_soil_profile(lat, lon, provenance=None):
    os.makedirs("data", exist_ok=True)
    cache_soil = f"data/soilgrids_{lat:.2f}_{lon:.2f}.json"
    if not os.path.exists(cache_soil):
        url = (
            f"https://rest.isric.org/soilgrids/v2.0/properties/query?"
            f"lon={lon}&lat={lat}&property=soc&property=clay&property=phh2o"
            f"&depth=0-5cm&depth=5-15cm&depth=15-30cm&value=mean"
        )
        try:
            raw = json.loads(urllib.request.urlopen(url, timeout=20).read().decode("utf-8"))
            parsed = {}
            for layer in raw.get("properties", {}).get("layers", []):
                vals = [d["values"]["mean"] for d in layer.get("depths", []) if d["values"].get("mean") is not None]
                if vals:
                    parsed[layer["name"]] = sum(vals) / len(vals)
            required = {"soc", "clay", "phh2o"}
            missing = sorted(required - set(parsed))
            if missing:
                raise RuntimeError("SoilGrids response lacks required properties: " + ", ".join(missing))
            prof = {
                "soc_g_kg": round(parsed["soc"] / 10.0, 2),
                "clay_pct": round(parsed["clay"] / 10.0, 1),
                "ph": round(parsed["phh2o"] / 10.0, 2),
                "provenance_class": "MODELLED",
                "source_url": url,
                "latitude": float(lat),
                "longitude": float(lon),
            }
            if provenance is not None:
                provenance.record_source(
                    "SOILGRIDS_PROFILE",
                    provenance_class="MODELLED",
                    source_kind="remote_api",
                    source_ref="ISRIC SoilGrids v2.0 properties/query",
                    temporal_coverage="Soil property layers; depth intervals 0-5, 5-15, 15-30 cm",
                    file_path=cache_soil,
                    parameters={"latitude": lat, "longitude": lon, "available_layers": sorted(parsed)},
                    units="SOC and clay: g/kg and g/kg-derived; pH: SoilGrids scale",
                    note="SoilGrids is a spatial prediction product, not an in-situ observation.",
                )
        except Exception as exc:
            if provenance is not None:
                provenance.record_missing("SOILGRIDS_PROFILE", reason=f"Verified SoilGrids profile unavailable: {type(exc).__name__}.")
            raise RuntimeError("Soil profile unavailable; synthetic defaults are disabled.") from exc
        with open(cache_soil, "w", encoding="utf-8") as f:
            json.dump(prof, f, indent=2)
    with open(cache_soil, "r", encoding="utf-8") as f:
        prof = json.load(f)
    if prof.get("provenance_class") != "MODELLED" or not prof.get("source_url"):
        if provenance is not None:
            provenance.record_missing("SOILGRIDS_PROFILE", reason="Legacy soil cache has no verifiable source metadata.")
        raise RuntimeError("Unverified legacy soil cache rejected; refresh SoilGrids data.")
    soc_s = min(prof["soc_g_kg"] / 25.0, 1.0) * 45.0
    clay_s = max(0.0, (1.0 - abs(prof["clay_pct"] - 25.0) / 35.0) * 30.0)
    ph_s = max(0.0, 1.0 - abs(prof["ph"] - 7.3) / 2.5) * 25.0
    prof["bonitet"] = round(max(15.0, min(100.0, soc_s + clay_s + ph_s)), 1)
    return prof

def _read_verified_era5_master(cache_file, sidecar, expected_url, lat, lon):
    """Return matching provenance metadata, or None for any unverified cache."""
    import hashlib

    if not os.path.isfile(cache_file) or not os.path.isfile(sidecar):
        return None
    try:
        with open(sidecar, "r", encoding="utf-8") as fp:
            metadata = json.load(fp)
        digest = hashlib.sha256()
        with open(cache_file, "rb") as fp:
            for chunk in iter(lambda: fp.read(1024 * 1024), b""):
                digest.update(chunk)
        if (
            metadata.get("provider") != "Open-Meteo Archive API"
            or metadata.get("model") != "ERA5-Seamless"
            or metadata.get("url") != expected_url
            or metadata.get("latitude") != float(lat)
            or metadata.get("longitude") != float(lon)
            or not metadata.get("retrieved_utc")
            or not metadata.get("temporal_coverage")
            or metadata.get("derived_from") != "daily archive variables aggregated to annual values"
            or metadata.get("csv_sha256") != digest.hexdigest()
        ):
            return None
        return metadata
    except (OSError, ValueError, TypeError):
        return None


def get_era5_full(lat, lon):
    """Load annual ERA5-model data only when its cache provenance matches its bytes."""
    import hashlib

    os.makedirs("data", exist_ok=True)
    cache_file = f"data/era5_master_{lat:.2f}_{lon:.2f}.csv"
    master_sidecar = cache_file + ".provenance.json"
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2025-12-31"
        f"&daily=temperature_2m_mean,apparent_temperature_mean,precipitation_sum,et0_fao_evapotranspiration"
        f"&timezone=auto&models=era5_seamless"
    )

    cache_is_verified = _read_verified_era5_master(
        cache_file, master_sidecar, url, lat, lon
    ) is not None

    if not cache_is_verified:
        print(f"Open-Meteo Archive API (ERA5-Seamless model) yuklanmoqda ({lat}°N, {lon}°E)...")
        d = _pm_safe_era5_daily(url, lat, lon)
        by_y = defaultdict(lambda: {"t": 0.0, "app": 0.0, "p": 0.0, "et0": 0.0, "c": 0})
        for dt_s, t, app, p, et in zip(d["time"], d["temperature_2m_mean"], d["apparent_temperature_mean"], d["precipitation_sum"], d["et0_fao_evapotranspiration"]):
            yr = int(dt_s[:4])
            if t is not None and app is not None:
                by_y[yr]["t"] += float(t)
                by_y[yr]["app"] += float(app)
                by_y[yr]["c"] += 1
            if p is not None:
                by_y[yr]["p"] += float(p)
            if et is not None:
                by_y[yr]["et0"] += float(et)
        with open(cache_file, "w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(fp, fieldnames=["year", "temp_C", "feels_C", "precip_mm", "et0_mm"])
            writer.writeheader()
            for yr in sorted(by_y.keys()):
                count = by_y[yr]["c"]
                if count > 300:
                    writer.writerow({
                        "year": yr,
                        "temp_C": round(by_y[yr]["t"] / count, 3),
                        "feels_C": round(by_y[yr]["app"] / count, 3),
                        "precip_mm": round(by_y[yr]["p"], 1),
                        "et0_mm": round(by_y[yr]["et0"], 1),
                    })
        digest = hashlib.sha256()
        with open(cache_file, "rb") as fp:
            for chunk in iter(lambda: fp.read(1024 * 1024), b""):
                digest.update(chunk)
        with open(master_sidecar, "w", encoding="utf-8") as fp:
            json.dump({
                "provider": "Open-Meteo Archive API",
                "model": "ERA5-Seamless",
                "url": url,
                "latitude": float(lat),
                "longitude": float(lon),
                "temporal_coverage": [min(by_y), max(by_y)] if by_y else None,
                "derived_from": "daily archive variables aggregated to annual values",
                "csv_sha256": digest.hexdigest(),
                "retrieved_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
            }, fp, ensure_ascii=False, indent=2)

    rows = []
    with open(cache_file, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((int(r["year"]), float(r["temp_C"]), float(r["feels_C"]), float(r["precip_mm"]), float(r["et0_mm"])))
    b = [r for r in rows if 1951 <= r[0] <= 1980]
    if len(b) < 20:
        raise RuntimeError(
            f"ERA5 baseline unavailable: only {len(b)} years in 1951-1980; "
            "no numeric defaults are permitted."
        )
    n = len(b)
    return (
        round(sum(r[1] for r in b) / n, 2),
        round(sum(r[2] for r in b) / n, 2),
        round(sum(r[3] for r in b) / n, 1),
        round(sum(r[4] for r in b) / n, 1),
    )

def load_cave_group(sources, step_yr):
    bins = defaultdict(list)
    for fn, scale in sources:
        s_rows = []
        with open(fn, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                age_bp = float(r["age_bp"]) * scale
                if age_bp <= 11700.0:
                    s_rows.append((age_bp, float(r["proxy_val"])))
        mean_v = sum(v for _, v in s_rows) / len(s_rows)
        for age_bp, val in s_rows:
            ce = 1950 - age_bp
            b = int(round(ce / step_yr) * step_yr)
            bins[b].append(val - mean_v)
    return {b: sum(v) / len(v) for b, v in sorted(bins.items())}

def interp_val(d_map, sorted_k, y):
    """Linearly interpolate only inside proxy coverage; never extrapolate."""
    if not d_map or not sorted_k:
        raise ValueError("Cannot interpolate: proxy series is empty.")
    if y in d_map:
        return d_map[y]
    if y < sorted_k[0] or y > sorted_k[-1]:
        raise ValueError(
            f"Requested year {y} is outside proxy coverage "
            f"{sorted_k[0]}..{sorted_k[-1]}; extrapolation is disabled."
        )
    for i in range(len(sorted_k) - 1):
        y1, y2 = sorted_k[i], sorted_k[i + 1]
        if y1 <= y <= y2:
            return d_map[y1] + ((y - y1) / (y2 - y1)) * (d_map[y2] - d_map[y1])
    raise ValueError(f"No interpolation interval found for year {y}.")

def load_treerings():
    tr = {}
    if os.path.exists("data/kyrg_treering_master.csv"):
        with open("data/kyrg_treering_master.csv", "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                tr[int(r["year_CE"])] = float(r["treering_z"])
    return tr

def run_master_analysis(lat, lon, start_ce, end_ce, step_yr, label):
    provenance = ProvenanceRun(
        site_name=label, latitude=lat, longitude=lon,
        start_year=start_ce, end_year=end_ce,
    )
    w_ks, w_ton, w_iss = compute_weights(lat, lon)

    soil = get_soil_profile(lat, lon, provenance=provenance)

    era5_cache = f"data/era5_master_{lat:.2f}_{lon:.2f}.csv"
    base_t, base_app, base_p, base_et0 = get_era5_full(lat, lon)
    with open(era5_cache + ".provenance.json", "r", encoding="utf-8") as fp:
        era5_metadata = json.load(fp)
    provenance.record_source(
        "ERA5_1951_1980_BASELINE",
        provenance_class="RECONSTRUCTED",
        source_kind="open_meteo_archive_era5_seamless_annual_cache",
        source_ref=era5_metadata["provider"],
        file_path=era5_cache,
        method="1951-1980 baseline calculated from daily archive variables; annual cache hash verified",
        temporal_coverage=era5_metadata.get("temporal_coverage"),
        version="ERA5-Seamless model via Open-Meteo Archive API",
        units="temperature: °C; precipitation and ET0: mm/year",
        parameters={
            "model": era5_metadata.get("model"),
            "url": era5_metadata.get("url"),
            "csv_sha256": era5_metadata.get("csv_sha256"),
        },
        note="Provider/model and CSV content hash were checked by get_era5_full before use.",
    )

    cave_sources = [
        ("CAVE_KS_D18O", "clean_ks06a.csv"), ("CAVE_KS_D18O", "clean_ks08.csv"),
        ("CAVE_TON_D18O", "clean_ton1.csv"), ("CAVE_TON_D18O", "clean_ton2.csv"),
        ("CAVE_KS_D13C", "clean_d13c_ks06a.csv"), ("CAVE_KS_D13C", "clean_d13c_ks08.csv"),
        ("CAVE_TON_D13C", "clean_d13c_ton1.csv"), ("CAVE_TON_D13C", "clean_d13c_ton2.csv"),
    ]
    for dataset_id, path in cave_sources:
        if os.path.isfile(path):
            provenance.record_source(
                dataset_id, provenance_class="PROXY", source_kind="local_proxy_csv",
                file_path=path, units="proxy_val (source-specific)",
            )
        else:
            provenance.record_missing(dataset_id, reason=f"Required proxy file not found: {path}")

    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], step_yr)
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], step_yr)
    ks_c  = load_cave_group([("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0)], step_yr)
    ton_c = load_cave_group([("clean_d13c_ton1.csv", 1.0), ("clean_d13c_ton2.csv", 1.0)], step_yr)
    tr_path = "data/kyrg_treering_master.csv"
    tr_map = load_treerings()
    if tr_map:
        provenance.record_source(
            "KYRGYZ_TREE_RINGS", provenance_class="PROXY",
            source_kind="local_proxy_csv", file_path=tr_path,
            units="treering_z",
        )
    else:
        provenance.record_missing(
            "KYRGYZ_TREE_RINGS", reason=f"Tree-ring file missing or empty: {tr_path}"
        )

    guliya_map = load_guliya_ice()
    guliya_candidates = [
        "guliya_ice_2437_guliya2015_raw_d180_dex.txt",
        "guliya_ice_2437_guliya2015_100yavgs_d180_dex.txt",
        "guliya_ice_2437_guliya-d18o.txt",
        "guliya_ice_2437_guliya1997.txt",
    ]
    guliya_file = next(
        (os.path.join("data/external_sources", name) for name in guliya_candidates
         if os.path.isfile(os.path.join("data/external_sources", name))), None
    )
    if guliya_map and guliya_file:
        provenance.record_source(
            "GULIYA_ICE_CORE", provenance_class="PROXY",
            source_kind="local_proxy_text", file_path=guliya_file,
            units="d18O anomaly (source units require verification)",
        )
    else:
        provenance.record_missing(
            "GULIYA_ICE_CORE", reason="No usable Guliya ice-core candidate file was loaded."
        )

    solar_map = load_solar_tsi()
    solar_candidates = [
        "solar_tsi_steinhilber2012-noaa.txt",
        "solar_tsi_steinhilber2012.txt",
        "solar_tsi_steinhilber2009tsi.txt",
    ]
    solar_file = next(
        (os.path.join("data/external_sources", name) for name in solar_candidates
         if os.path.isfile(os.path.join("data/external_sources", name))), None
    )
    if solar_map and solar_file:
        provenance.record_source(
            "SOLAR_TSI_STEINHILBER", provenance_class="RECONSTRUCTED",
            source_kind="local_reconstruction_text", file_path=solar_file,
            units="W/m2 anomaly (as interpreted by loader)",
        )
    else:
        provenance.record_missing(
            "SOLAR_TSI_STEINHILBER", reason="No usable solar TSI candidate file was loaded."
        )

    # GloFAS loader records the actual cache/synthetic/default path in this run.
    base_q = get_glofas_baseline(lat, lon, provenance=provenance)
    provenance.record_source(
        "NATURAL_FORCING_TABLE", provenance_class="UNKNOWN",
        source_kind="hard_coded_parameter_table",
        method="piecewise linear interpolation",
        temporal_coverage=f"{NATURAL_FORCING[0][0]} to {NATURAL_FORCING[-1][0]} CE",
        note="Values are embedded in source code; no dataset citation or version metadata is attached.",
    )

    ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())
    ks_ck, ton_ck = sorted(ks_c.keys()), sorted(ton_c.keys())
    ref_o = (w_ks + 0.5 * w_iss) * interp_val(ks_o, ks_ok, 1950) + (w_ton + 0.5 * w_iss) * interp_val(ton_o, ton_ok, 1950)
    k_prec = round(-32.0 * (base_p / 594.1), 2)

    records = []
    for y in range(start_ce, end_ce + 1, step_yr):
        vo_ks, vo_ton = interp_val(ks_o, ks_ok, y), interp_val(ton_o, ton_ok, y)
        vc_ks, vc_ton = interp_val(ks_c, ks_ck, y), interp_val(ton_c, ton_ck, y)

        lake_p = 0.6 * vo_ks + 0.4 * vo_ton - 0.15 * vc_ks
        d18o = round(w_ks * vo_ks + w_ton * vo_ton + w_iss * lake_p, 4)
        d13c = round((w_ks + 0.5 * w_iss) * vc_ks + (w_ton + 0.5 * w_iss) * vc_ton, 4)

        half = max(1, step_yr // 2)
        tr_vals = [tr_map[yr] for yr in range(y - half, y + half + 1) if yr in tr_map]
        tr_z = round(sum(tr_vals) / len(tr_vals), 3) if tr_vals else None

        volc_aod, _ = interp_forcing(y)
        solar_tsi = interp_series(solar_map, y) if solar_map else interp_forcing(y)[1]
        gul_anom = interp_series(guliya_map, y) if guliya_map else 0.0

        dv = d18o - ref_o
        dt_volc = -1.65 * (volc_aod - 0.02)
        dt_sol = 0.35 * solar_tsi
        dt_gul = 0.12 * gul_anom
        tr_t_adj = (0.28 * tr_z) if tr_z is not None else 0.0
        tr_p_adj = (22.0 * tr_z * (base_p / 594.1)) if tr_z is not None else 0.0

        air_t = round(base_t + dv * 0.75 + dt_volc + dt_sol + dt_gul + tr_t_adj, 2)
        feels_t = round(base_app + dv * 0.85 + dt_volc * 1.15 + dt_sol + dt_gul + tr_t_adj * 1.1, 2)
        precip = round(max(base_p + dv * k_prec - 40.0 * (volc_aod - 0.02) + tr_p_adj, 20.0), 1)
        river_q = round(max(1.0, base_q * (precip / max(base_p, 1.0)) * (1.0 + 0.03 * gul_anom)), 1)
        w_sc, b_sc, r_sc, g_sc, best_crop = evaluate_crops(air_t, precip, river_q, base_q)

        et0 = round(base_et0 * (1.0 + 0.035 * (air_t - base_t)), 1)
        ai = round(precip / max(et0, 1.0), 3)
        ai_score = min(ai / 0.45, 1.0) * 35.0
        bio_score = max(0.0, min(20.0, 12.0 - d13c * 6.0))
        agro_idx = round(min(100.0, soil["bonitet"] * 0.45 + ai_score + bio_score), 1)

        if volc_aod >= 0.12:
            status = "Vulqon sovishi"
        elif d18o > 0.35:
            status = "Qurg'oqchil faza"
        elif d18o < -0.25:
            status = "Namgarchilik fazasi"
        else:
            status = "Mo'tadil iqlim"

        records.append({
            "site": label, "lat": lat, "lon": lon, "year_CE": y,
            "d18o": d18o, "d13c": d13c, "treering_Z": tr_z if tr_z is not None else "",
            "air_T_C": air_t, "feels_like_C": feels_t,
            "precip_mm": precip, "river_Q_m3s": river_q, "aridity_idx": ai, "best_crop": best_crop,
            "agro_yield_100": agro_idx, "status": status
        })

    print("\n" + "=" * 116)
    print(f"YAKUNIY PALEOIQLIM + AGRO + BIOKLIMAT HISOBOTI: {label} ({lat}°N, {lon}°E) | {start_ce}–{end_ce} CE")
    print(f"Tuproq boniteti: {soil['bonitet']}/100 (SOC={soil['soc_g_kg']} g/kg, pH={soil['ph']}) | Bazaviy: T={base_t}°C, His={base_app}°C, P={base_p} mm")
    print("-" * 116)
    print("{:<6s} | {:<8s} | {:<10s} | {:<8s} | {:<9s} | {:<11s} | {:<16s} | {}".format(
        "Yil", "Havo T", "His qil. T", "Yog'in", "Daryo Q", "Hosildorlik", "Eng mos ekin", "Holat"
    ))
    print("-" * 116)
    for r in records:
        tz_s = f"{r['treering_Z']:+.2f}" if r["treering_Z"] != "" else "—"
        print(
            f"{r['year_CE']:<6d} | {r['air_T_C']:6.2f}°C | {r['feels_like_C']:8.2f}°C | {r['precip_mm']:5.0f} mm | "
            f"{r['river_Q_m3s']:6.1f} m3 | {r['agro_yield_100']:7.1f}/100 | {r['best_crop']:16s} | {r['status']}"
        )

    os.makedirs("results", exist_ok=True)
    safe = "".join(ch if ch.isalnum() else "_" for ch in label).strip("_") or "site"
    out_csv = f"results/MASTER_{safe}_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)

    # QGIS uchun GeoJSON eksport
    out_geo = f"results/MASTER_{safe}_{start_ce}_{end_ce}_CE.geojson"
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": r,
            }
            for r in records
        ],
    }
    with open(out_geo, "w", encoding="utf-8") as f:
        json.dump(geojson, f, indent=2)

    # HTML jadval eksport
    out_html = f"results/MASTER_{safe}_{start_ce}_{end_ce}_CE.html"
    tr_html = "".join(
        f"<tr><td><b>{r['year_CE']} CE</b></td><td>{r['air_T_C']:.2f} °C</td>"
        f"<td style='background:#fef3c7;'><b>{r['feels_like_C']:.2f} °C</b></td>"
        f"<td>{r['precip_mm']:.1f} mm</td><td>{r['aridity_idx']:.3f}</td>"
        f"<td>{r['river_Q_m3s']:.1f} m³/s</td>"
        f"<td><b>{r['agro_yield_100']:.1f}/100</b></td><td>{r['best_crop']}</td>"
        f"<td>{r['status']}</td></tr>"
        for r in records
    )
    html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>{label}: Master Paleoiqlim Hisoboti</title>
<style>body{{font-family:system-ui,sans-serif;background:#f8fafc;margin:24px}}.wrap{{max-width:1020px;margin:auto;background:#fff;padding:22px;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,.07)}}table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}}th,td{{border:1px solid #e2e8f0;padding:8px;text-align:center}}th{{background:#f1f5f9}}</style></head>
<body><div class="wrap">
<h2>{label} ({lat}°N, {lon}°E) — {start_ce}–{end_ce} CE Master Paleoiqlim va Agroekologiya Hisoboti</h2>
<p style="color:#475569;font-size:13px">Tuproq boniteti: <b>{soil['bonitet']}/100</b> | 1951–1980 normasi: Havo T = <b>{base_t}°C</b>, His qilinadigan T = <b>{base_app}°C</b>, Yog'in = <b>{base_p} mm/yil</b></p>
<table><thead><tr><th>Yil (CE)</th><th>Havo T (°C)</th><th>Real his qilinadigan T (°C)</th><th>Yog'ingarchilik</th><th>Aridlik (AI)</th><th>Daryo oqimi</th><th>Hosildorlik</th><th>Eng mos ekin</th><th>Iqlim holati</th></tr></thead><tbody>{tr_html}</tbody></table>
</div></body></html>"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)

    safe_audit = f"results/PROVENANCE_{safe}_{start_ce}_{end_ce}_CE.json"
    provenance.write_json(safe_audit)

    print(f"\nEksport qilindi:\n  1. CSV:     {out_csv}\n  2. HTML:    {out_html}\n  3. GeoJSON: {out_geo} (QGIS uchun)\n  4. Audit:   {safe_audit}")
    print(f"Audit: {provenance.summary()}")
    return out_html

if __name__ == "__main__":
    if len(sys.argv) >= 5:
        h = run_master_analysis(float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]),
                                int(sys.argv[5]) if len(sys.argv) >= 6 else 10,
                                sys.argv[6] if len(sys.argv) >= 7 else "Nuqta")
        os.system(f"open '{h}'")
    else:
        print("=== YAGONA PALEOIQLIM VA AGROEKOLOGIYA TIZIMI ===")
        lbl = input("Joy nomi (masalan, Chilhujra, Axsikent, Qanqa): ").strip() or "Nuqta"
        raw = input("Koordinatalar (masalan 39.75, 68.78): ").strip()
        if "," in raw:
            p = [x.strip() for x in raw.split(",") if x.strip()]
            lat, lon = float(p[0]), float(p[1])
        else:
            lat = float(raw)
            lon = float(input("Uzunlik (Longitude): ").strip())
        s_ce = int(input("Boshlanish yili (CE, mil.avv. uchun manfiy): ").strip())
        e_ce = int(input("Tugash yili (CE): ").strip())
        step = int(input("Qadam (yillarda, masalan 10): ").strip() or "10")
        h = run_master_analysis(lat, lon, s_ce, e_ce, step, lbl)
        os.system(f"open '{h}'")

def _pm_safe_era5_daily(url, lat, lon):
    """Fetch real archive data; never synthesize daily climate observations."""
    import hashlib
    import json
    import os
    from urllib.request import urlopen

    os.makedirs("data", exist_ok=True)
    cpath = f"data/era5_safe_daily_{float(lat):.2f}_{float(lon):.2f}.json"
    sidecar = cpath + ".provenance.json"
    if os.path.exists(cpath) and os.path.exists(sidecar):
        try:
            with open(sidecar, "r", encoding="utf-8") as fp:
                metadata = json.load(fp)
            digest = hashlib.sha256()
            with open(cpath, "rb") as fp:
                for chunk in iter(lambda: fp.read(1024 * 1024), b""):
                    digest.update(chunk)
            cache_matches = (
                metadata.get("source") == "Open-Meteo Archive API"
                and metadata.get("model") == "ERA5-Seamless"
                and metadata.get("url") == url
                and metadata.get("latitude") == float(lat)
                and metadata.get("longitude") == float(lon)
                and metadata.get("retrieved_utc")
                and metadata.get("variables")
                and metadata.get("daily_json_sha256") == digest.hexdigest()
            )
            if cache_matches:
                with open(cpath, "r", encoding="utf-8") as fp:
                    cached = json.load(fp)
                required_cached = (
                    "time", "temperature_2m_mean", "apparent_temperature_mean",
                    "precipitation_sum", "et0_fao_evapotranspiration",
                )
                lengths = {
                    len(cached[key]) for key in required_cached
                    if isinstance(cached, dict) and isinstance(cached.get(key), list)
                } if isinstance(cached, dict) else set()
                if (
                    isinstance(cached, dict)
                    and all(isinstance(cached.get(key), list) for key in required_cached)
                    and len(lengths) == 1
                    and cached["time"]
                    and metadata.get("temporal_coverage") == [cached["time"][0], cached["time"][-1]]
                ):
                    return cached
        except (OSError, ValueError, TypeError):
            pass
        print("Unverified or stale daily climate cache ignored; requesting a fresh archive response.")

    with urlopen(url, timeout=60) as response:
        payload = json.loads(response.read().decode("utf-8"))
    daily = payload.get("daily")
    required = (
        "time", "temperature_2m_mean", "apparent_temperature_mean",
        "precipitation_sum", "et0_fao_evapotranspiration",
    )
    if not isinstance(daily, dict) or any(key not in daily for key in required):
        raise RuntimeError("Archive API response lacks required daily climate variables.")
    lengths = {len(daily[key]) for key in required}
    if len(lengths) != 1 or not daily["time"]:
        raise RuntimeError("Archive API daily variables have inconsistent or empty lengths.")
    with open(cpath, "w", encoding="utf-8") as fp:
        json.dump(daily, fp)
    digest = hashlib.sha256()
    with open(cpath, "rb") as fp:
        for chunk in iter(lambda: fp.read(1024 * 1024), b""):
            digest.update(chunk)
    with open(sidecar, "w", encoding="utf-8") as fp:
        json.dump({
            "source": "Open-Meteo Archive API",
            "model": "ERA5-Seamless",
            "url": url,
            "latitude": float(lat),
            "longitude": float(lon),
            "temporal_coverage": [daily["time"][0], daily["time"][-1]],
            "daily_json_sha256": digest.hexdigest(),
            "retrieved_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
            "variables": list(required),
        }, fp, indent=2)
    return daily
