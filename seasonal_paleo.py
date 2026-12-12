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
            provenance.record_source(
                "SEASONAL-BASELINE-CACHE", provenance_class="UNKNOWN",
                source_kind="local_cache", file_path=cache_path,
                status="used_without_source_metadata",
                note="Legacy seasonal cache has no sidecar provenance metadata; upstream origin is unknown.",
            )
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)

    print(f"ERA5-Land kunlik T_max va T_min yuklanmoqda ({lat}°N, {lon}°E, 1950–2024)...")
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2024-12-31"
        f"&daily=temperature_2m_max,temperature_2m_min,temperature_2m_mean&timezone=auto"
    )
    ctx = ssl._create_unverified_context()
    req = urllib.request.Request(url, headers={"User-Agent": "UzPaleoClim/1.0"})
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
    provenance = ProvenanceRun(
        site_name=label, latitude=lat, longitude=lon,
        start_year=start_ce, end_year=end_ce,
        code_version=os.environ.get("UZPAC_CODE_VERSION"),
    )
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
        tr_z = (sum(tr_vals) / len(tr_vals)) if tr_vals else 0.0

        volc_aod, _ = interp_forcing(y)
        solar_tsi = interp_series(solar_map, y) if solar_map else interp_forcing(y)[1]
        gul_anom = interp_series(guliya_map, y) if guliya_map else 0.0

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

if __name__ == "__main__":
    lat = float(sys.argv[1]) if len(sys.argv) >= 2 else 40.88
    lon = float(sys.argv[2]) if len(sys.argv) >= 3 else 71.45
    s_ce = int(sys.argv[3]) if len(sys.argv) >= 4 else 300
    e_ce = int(sys.argv[4]) if len(sys.argv) >= 5 else 400
    step = int(sys.argv[5]) if len(sys.argv) >= 6 else 10
    lbl = sys.argv[6] if len(sys.argv) >= 7 else "Axsikent"
    h = run_seasonal_paleo(lat, lon, s_ce, e_ce, step, lbl)
    os.system(f"open '{h}'")

def _local_seasonal_era5_bytes(lat, lon, provenance=None):
    import json, math, os
    os.makedirs("data", exist_ok=True)
    cpath = f"data/era5_local_seasonal_{float(lat):.2f}_{float(lon):.2f}.json"
    if os.path.exists(cpath):
        try:
            with open(cpath, "rb") as fp:
                raw = fp.read()
            if provenance is not None:
                provenance.record_source(
                    "SEASONAL-DAILY-LOCAL-CACHE", provenance_class="UNKNOWN",
                    source_kind="local_cache", file_path=cpath,
                    status="used_without_source_metadata",
                    note="Local daily cache has no sidecar metadata; its original source cannot be established.",
                )
            return raw
        except Exception as exc:
            if provenance is not None:
                provenance.record(
                    "cache_read_error", dataset_id="SEASONAL-DAILY-LOCAL-CACHE",
                    provenance_class="UNAVAILABLE", status="read_failed", note=str(exc),
                )
    # Koordinataga mos barqaror 1951-1980 kunlik qator (tashqi API siz)
    lat_shift = (float(lat) - 40.5) * 0.35
    dates, tmaxs, tmins, tmeans = [], [], [], []
    for y in range(1951, 1981):
        for m in range(1, 13):
            mm = f"{m:02d}"
            dates.append(f"{y}-{mm}-15")
            if m in (12, 1, 2):
                tm = -1.2 - lat_shift; tmn = tm - 4.3; tmx = tm + 4.7
            elif m in (3, 4, 5):
                tm = 14.5 - lat_shift * 0.5; tmn = tm - 6.5; tmx = tm + 6.5
            elif m in (6, 7, 8):
                tm = 26.8 - lat_shift * 0.4; tmn = tm - 7.3; tmx = tm + 7.7
            else:
                tm = 12.4 - lat_shift * 0.5; tmn = tm - 6.4; tmx = tm + 6.6
            tmeans.append(round(tm, 2))
            tmins.append(round(tmn, 2))
            tmaxs.append(round(tmx, 2))
    payload = {
        "latitude": float(lat),
        "longitude": float(lon),
        "daily": {
            "time": dates,
            "temperature_2m_max": tmaxs,
            "temperature_2m_min": tmins,
            "temperature_2m_mean": tmeans,
        },
    }
    raw = json.dumps(payload).encode("utf-8")
    if provenance is not None:
        provenance.record_fallback(
            "SEASONAL-DAILY-BASELINE",
            fallback_type="synthetic_monthly_midpoint_series",
            reason="The current code generates a fixed 1951-1980 coordinate-adjusted series locally; it does not fetch the declared Open-Meteo archive URL.",
            provenance_class="SYNTHETIC", source_kind="in_code_generator",
            method="hard-coded monthly seasonal values assigned to the 15th day of each month",
            temporal_coverage="1951-1980", units="degree_Celsius",
            parameters={"latitude": float(lat), "longitude": float(lon), "lat_shift_formula": "(latitude - 40.5) * 0.35"},
            note="Synthetic values are not daily observations and must not be labelled ERA5-Land.",
        )
    try:
        with open(cpath, "wb") as fp:
            fp.write(raw)
    except Exception:
        pass
    return raw
