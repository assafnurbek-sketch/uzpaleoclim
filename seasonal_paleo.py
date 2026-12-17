import csv
import json
import math
import os
import ssl
import sys
import urllib.request
from collections import defaultdict

from paleo_master_cli import compute_weights, load_cave_group, interp_val, load_treerings, interp_forcing
from integrate_all_external_sources import load_guliya_ice, load_solar_tsi, interp_series
from provenance_runtime import ProvenanceRun
from uzpac.science.shared_proxy_methods import require_proxy_value, block_unverified_forcing
from uzpac.science.formula_policy import require_scientific_formula_use
from uzpac.science.temporal_validation import is_daily_time_axis

SEASONS = {
    "Qish":  (12, 1, 2),
    "Bahor": (3, 4, 5),
    "Yoz":   (6, 7, 8),
    "Kuz":   (9, 10, 11),
}

def get_era5_seasonal_baseline(lat, lon, provenance=None):
    os.makedirs("data", exist_ok=True)
    cache_path = f"data/era5_seasonal_{lat:.2f}_{lon:.2f}.json"
    if os.path.exists(cache_path):
        if provenance is not None:
            provenance.record(
                "data_unavailable", dataset_id="SEASONAL-BASELINE-CACHE",
                provenance_class="UNAVAILABLE", source_kind="legacy_cache",
                status="rejected_unverified_cache",
                note="Legacy seasonal baseline cache has no source metadata and is not accepted for scientific calculation.",
            )
        # Do not silently trust a legacy cache whose source and generation method
        # cannot be established. Continue only if an independently verified input
        # becomes available through the data-loading path below.

    print(f"ERA5-Land kunlik T_max va T_min yuklanmoqda ({lat}°N, {lon}°E, 1950–2024)...")
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2024-12-31"
        f"&daily=temperature_2m_max,temperature_2m_min,temperature_2m_mean"
        f"&models=era5_land&timezone=auto"
    )
    raw = _local_seasonal_era5_bytes(lat, lon, provenance=provenance)
    data = json.loads(raw.decode("utf-8"))

    dates = data["daily"]["time"]
    tmaxs = data["daily"]["temperature_2m_max"]
    tmins = data["daily"]["temperature_2m_min"]
    tmeans = data["daily"]["temperature_2m_mean"]

    # Yillik va fasllik statistika (1951-1980 tayanch norma + yillik qator)
    yearly_season = defaultdict(lambda: defaultdict(lambda: {"max": [], "min": [], "mean": []}))
    for d_str, tx, tn, tm in zip(dates, tmaxs, tmins, tmeans):
        if tx is None or tn is None or tm is None:
            continue
        yr = int(d_str[:4])
        mo = int(d_str[5:7])
        # Dekabr keyingi yil qishiga kiradi
        s_yr = yr + 1 if mo == 12 else yr
        for s_name, months in SEASONS.items():
            if mo in months:
                yearly_season[s_yr][s_name]["max"].append(tx)
                yearly_season[s_yr][s_name]["min"].append(tn)
                yearly_season[s_yr][s_name]["mean"].append(tm)
                break

    baseline = {}
    for s_name in SEASONS:
        b_max, b_min, b_mean, abs_max, abs_min = [], [], [], [], []
        for yr in range(1951, 1981):
            rec = yearly_season[yr][s_name]
            if rec["mean"]:
                b_mean.append(sum(rec["mean"]) / len(rec["mean"]))
                b_max.append(sum(rec["max"]) / len(rec["max"]))
                b_min.append(sum(rec["min"]) / len(rec["min"]))
                # Mavsumiy ekstremumlar (eng issiq 5 kun va eng sovuq 5 kun o'rtachasi)
                abs_max.append(sum(sorted(rec["max"], reverse=True)[:5]) / 5.0)
                abs_min.append(sum(sorted(rec["min"])[:5]) / 5.0)
        if len(b_mean) < 25:
            raise RuntimeError(
                f"Seasonal baseline blocked for {s_name}: only {len(b_mean)} of 30 baseline years are available."
            )
        baseline[s_name] = {
            "mean": round(sum(b_mean) / len(b_mean), 2),
            "avg_max": round(sum(b_max) / len(b_max), 2),
            "avg_min": round(sum(b_min) / len(b_min), 2),
            "extreme_max": round(sum(abs_max) / len(abs_max), 2),
            "extreme_min": round(sum(abs_min) / len(abs_min), 2),
        }

    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(baseline, f, indent=2)
    if provenance is not None:
        provenance.record(
            "transformation", dataset_id="SEASONAL-BASELINE",
            provenance_class="MODELLED", source_kind="derived_from_daily_input",
            method="seasonal aggregation of daily temperature values",
            temporal_coverage="1951-1980 baseline", status="derived",
            note="The baseline inherits the provenance of the daily input recorded earlier in this run.",
        )
    return baseline

def run_seasonal_paleo(lat, lon, start_ce, end_ce, step_yr, label):
    require_scientific_formula_use(["ISO-001", "ISO-003", "ISO-004", "ISO-005", "ISO-006", "TR-001", "TR-002", "TR-003", "FOR-001", "TREE-004"])
    provenance = ProvenanceRun(
        site_name=label, latitude=lat, longitude=lon,
        start_year=start_ce, end_year=end_ce,
        code_version=os.environ.get("UZPAC_CODE_VERSION"),
    )
    safe_label = "".join(ch if ch.isalnum() else "_" for ch in label).strip("_") or "site"
    block_unverified_forcing(
        provenance,
        "LEGACY_NATURAL_FORCING_TABLE",
        f"results/PROVENANCE_BLOCKED_SEASONAL_{safe_label}_{start_ce}_{end_ce}_CE.json",
        note=(
            "The embedded volcanic forcing table has UNKNOWN provenance, "
            "no verified primary citation, calibration or uncertainty. It is "
            "disabled until its source and calibration are established."
        ),
    )
    from uzpac.science.quarantine_policy import require_legacy_pipeline_disabled
    require_legacy_pipeline_disabled()
    base = get_era5_seasonal_baseline(lat, lon, provenance=provenance)
    w_ks, w_ton, w_iss = compute_weights(lat, lon)
    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], max(1, step_yr))
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], max(1, step_yr))
    ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())

    tr_map = load_treerings()
    guliya_map = load_guliya_ice()
    solar_map = load_solar_tsi()

    # Kalibratsiya tayanchi (1965 CE)
    ref_o = w_ks * interp_val(ks_o, ks_ok, 1965) + w_ton * interp_val(ton_o, ton_ok, 1965) + w_iss * (0.6 * interp_val(ks_o, ks_ok, 1965) + 0.4 * interp_val(ton_o, ton_ok, 1965))

    rows = []
    for y in range(start_ce, end_ce + 1, step_yr):
        vo_ks = interp_val(ks_o, ks_ok, y)
        vo_ton = interp_val(ton_o, ton_ok, y)
        d18o = w_ks * vo_ks + w_ton * vo_ton + w_iss * (0.6 * vo_ks + 0.4 * vo_ton)
        dv = d18o - ref_o

        half = max(1, step_yr // 2)
        tr_vals = [tr_map[yr] for yr in range(y - half, y + half + 1) if yr in tr_map]
        tr_z = require_proxy_value(
            (sum(tr_vals) / len(tr_vals)) if tr_vals else None,
            "KYRGYZ_TREE_RINGS", y,
        )

        volc_aod, _ = interp_forcing(y)
        solar_tsi = interp_series(solar_map, y)
        gul_anom = interp_series(guliya_map, y)

        # Fasllarga xos fizik sezgirlik koeffitsientlari:
        # Qish ko'proq speleotem va muz o'zagiga, Yoz esa daraxt halqasi va vulqon/quyosh radiatsiyasiga sezgir
        dt_winter = dv * 0.85 + 0.16 * gul_anom - 1.35 * (volc_aod - 0.02) + 0.25 * solar_tsi
        dt_spring = dv * 0.72 + 0.22 * tr_z     - 1.45 * (volc_aod - 0.02) + 0.30 * solar_tsi
        dt_summer = dv * 0.65 + 0.34 * tr_z     - 1.85 * (volc_aod - 0.02) + 0.38 * solar_tsi
        dt_autumn = dv * 0.75 + 0.15 * tr_z     - 1.40 * (volc_aod - 0.02) + 0.28 * solar_tsi

        rec = {"year_CE": y}
        for s_name, dt in [("Qish", dt_winter), ("Bahor", dt_spring), ("Yoz", dt_summer), ("Kuz", dt_autumn)]:
            b = base[s_name]
            # Kontinentallik effekti: sovish davrida T_min ko'proq tushadi, isish davrida T_max ko'proq ko'tariladi
            rec[f"{s_name}_min"]  = round(b["avg_min"] + dt * 1.12, 1)
            rec[f"{s_name}_mean"] = round(b["mean"] + dt, 1)
            rec[f"{s_name}_max"]  = round(b["avg_max"] + dt * 1.08, 1)
            rec[f"{s_name}_ext_min"] = round(b["extreme_min"] + dt * 1.20, 1)
            rec[f"{s_name}_ext_max"] = round(b["extreme_max"] + dt * 1.15, 1)
        rows.append(rec)

    print("\n" + "=" * 126)
    print(f"FASLLAR BO'YICHA PALEOTEMPERATURA (T_min / T_o'rt / T_max): {label} ({lat}°N, {lon}°E) | {start_ce}–{end_ce} CE")
    print("-" * 126)
    print("Yil | QISH | BAHOR | YOZ | KUZ")
    print("-" * 126)
    for r in rows:
        w_s = f"{r['Qish_min']:5.1f} / {r['Qish_mean']:5.1f} / {r['Qish_max']:5.1f}°"
        sp_s = f"{r['Bahor_min']:5.1f} / {r['Bahor_mean']:5.1f} / {r['Bahor_max']:5.1f}°"
        su_s = f"{r['Yoz_min']:5.1f} / {r['Yoz_mean']:5.1f} / {r['Yoz_max']:5.1f}°"
        au_s = f"{r['Kuz_min']:5.1f} / {r['Kuz_mean']:5.1f} / {r['Kuz_max']:5.1f}°"
        print(f"{r['year_CE']:<6d} | {w_s:25s} | {sp_s:25s} | {su_s:25s} | {au_s:25s}")

    os.makedirs("results", exist_ok=True)
    safe = "".join(ch if ch.isalnum() else "_" for ch in label).strip("_") or "site"
    out_csv = f"results/SEASONAL_{safe}_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    out_html = f"results/SEASONAL_{safe}_{start_ce}_{end_ce}_CE.html"
    tr_html = "".join(
        f"<tr><td><b>{r['year_CE']} CE</b></td>"
        f"<td style='background:#eff6ff;'>{r['Qish_min']}° / <b>{r['Qish_mean']}°</b> / {r['Qish_max']}° <br><small style='color:#64748b'>(Ekstrem min: {r['Qish_ext_min']}°)</small></td>"
        f"<td style='background:#f0fdf4;'>{r['Bahor_min']}° / <b>{r['Bahor_mean']}°</b> / {r['Bahor_max']}°</td>"
        f"<td style='background:#fef2f2;'>{r['Yoz_min']}° / <b>{r['Yoz_mean']}°</b> / {r['Yoz_max']}° <br><small style='color:#64748b'>(Ekstrem max: {r['Yoz_ext_max']}°)</small></td>"
        f"<td style='background:#fffbeb;'>{r['Kuz_min']}° / <b>{r['Kuz_mean']}°</b> / {r['Kuz_max']}°</td></tr>"
        for r in rows
    )
    html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>Fasllik Paleotemperatura: {label}</title>
<style>body{{font-family:system-ui,sans-serif;background:#f8fafc;margin:24px}}.wrap{{max-width:1100px;margin:auto;background:#fff;padding:22px;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,.07)}}table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}}th,td{{border:1px solid #e2e8f0;padding:9px;text-align:center}}th{{background:#f1f5f9}}</style></head>
<body><div class="wrap">
<h2>{label} ({lat}°N, {lon}°E) — 4 Fasl Bo'yicha T<sub>min</sub> / T<sub>o'rt</sub> / T<sub>max</sub> Rekonstruksiyasi ({start_ce}–{end_ce} CE)</h2>
<p style="color:#475569;font-size:13px">1951–1980 ERA5-Land normasi: Qish = <b>{base['Qish']['mean']}°C</b> ({base['Qish']['avg_min']}..{base['Qish']['avg_max']}°), Bahor = <b>{base['Bahor']['mean']}°C</b>, Yoz = <b>{base['Yoz']['mean']}°C</b> ({base['Yoz']['avg_min']}..{base['Yoz']['avg_max']}°), Kuz = <b>{base['Kuz']['mean']}°C</b></p>
<table><thead><tr>
  <th>Yil (CE)</th><th>Qish (Min / O'rt / Max)</th><th>Bahor (Min / O'rt / Max)</th><th>Yoz (Min / O'rt / Max)</th><th>Kuz (Min / O'rt / Max)</th>
</tr></thead><tbody>{tr_html}</tbody></table>
</div></body></html>"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nSaqlandi: {out_csv} va {out_html}")
    audit_path = f"results/PROVENANCE_{safe}_{start_ce}_{end_ce}_CE.json"
    provenance.write_json(audit_path)
    print(f"\nProvenance audit saved: {audit_path}")
    return out_html

def _local_seasonal_era5_bytes(lat, lon, provenance=None):
    """Fetch or read checksum-verified ERA5-Land daily data; never synthesize values."""
    import hashlib
    import json
    import os
    from urllib.request import Request, urlopen

    os.makedirs("data", exist_ok=True)
    cpath = f"data/era5_local_seasonal_{float(lat):.2f}_{float(lon):.2f}.json"
    sidecar_path = cpath + ".provenance.json"
    url = (
        "https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2024-12-31"
        "&daily=temperature_2m_max,temperature_2m_min,temperature_2m_mean"
        "&models=era5_land&timezone=auto"
    )
    raw = None
    if os.path.isfile(cpath) and os.path.isfile(sidecar_path):
        with open(sidecar_path, "r", encoding="utf-8") as handle:
            metadata = json.load(handle)
        with open(cpath, "rb") as handle:
            cached_raw = handle.read()
        digest = hashlib.sha256(cached_raw).hexdigest()
        if (
            metadata.get("source") == "Open-Meteo Archive API"
            and metadata.get("model") == "ERA5-Land"
            and metadata.get("url") == url
            and abs(float(metadata.get("latitude", 999)) - float(lat)) < 1e-6
            and abs(float(metadata.get("longitude", 999)) - float(lon)) < 1e-6
            and metadata.get("sha256") == digest
            and is_daily_time_axis(
                json.loads(cached_raw.decode("utf-8")).get("daily", {}).get("time")
            )
        ):
            raw = cached_raw

    if raw is None:
        request = Request(url, headers={"User-Agent": "UzPaC/1.0"})
        with urlopen(request, timeout=90) as response:
            raw = response.read()
        payload = json.loads(raw.decode("utf-8"))
        daily = payload.get("daily", {})
        required = ("time", "temperature_2m_max", "temperature_2m_min", "temperature_2m_mean")
        if any(key not in daily for key in required):
            raise RuntimeError("ERA5-Land archive response lacks required daily temperature variables.")
        lengths = {len(daily[key]) for key in required}
        if len(lengths) != 1 or not daily["time"]:
            raise RuntimeError("ERA5-Land daily arrays are empty or have inconsistent lengths.")
        if not is_daily_time_axis(daily["time"]):
            raise RuntimeError("ERA5-Land archive returned a non-daily or discontinuous time axis.")
        with open(cpath, "wb") as handle:
            handle.write(raw)
        metadata = {
            "source": "Open-Meteo Archive API",
            "model": "ERA5-Land",
            "url": url,
            "latitude": float(lat),
            "longitude": float(lon),
            "temporal_coverage": [daily["time"][0], daily["time"][-1]],
            "variables": list(required),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
        with open(sidecar_path, "w", encoding="utf-8") as handle:
            json.dump(metadata, handle, indent=2)

    payload = json.loads(raw.decode("utf-8"))
    daily = payload.get("daily", {})
    required = ("time", "temperature_2m_max", "temperature_2m_min", "temperature_2m_mean")
    if any(key not in daily for key in required):
        raise RuntimeError("Cached ERA5-Land data lack required daily variables.")
    if not is_daily_time_axis(daily["time"]):
        raise RuntimeError("Cached ERA5-Land data do not have a strictly daily time axis.")
    if not any(str(day).startswith("1951-") for day in daily["time"]) or not any(
        str(day).startswith("1980-") for day in daily["time"]
    ):
        raise RuntimeError("ERA5-Land cache does not cover the complete 1951-1980 baseline period.")

    if provenance is not None:
        provenance.record_source(
            "ERA5_LAND_DAILY", provenance_class="EXTERNAL_DATA",
            source_kind="verified_remote_cache", source_ref=url,
            file_path=cpath, temporal_coverage="1950-01-01 to 2024-12-31",
            units="degree_Celsius",
            parameters={"latitude": float(lat), "longitude": float(lon), "model": "ERA5-Land"},
            note="Daily values fetched from Open-Meteo Archive API; cache accepted only after source, coordinate and SHA-256 checks.",
        )
    return raw

if __name__ == "__main__":
    lat = float(sys.argv[1]) if len(sys.argv) >= 2 else 40.88
    lon = float(sys.argv[2]) if len(sys.argv) >= 3 else 71.45
    s_ce = int(sys.argv[3]) if len(sys.argv) >= 4 else 300
    e_ce = int(sys.argv[4]) if len(sys.argv) >= 5 else 400
    step = int(sys.argv[5]) if len(sys.argv) >= 6 else 10
    lbl = sys.argv[6] if len(sys.argv) >= 7 else "Axsikent"
    h = run_seasonal_paleo(lat, lon, s_ce, e_ce, step, lbl)
    os.system(f"open '{h}'")
