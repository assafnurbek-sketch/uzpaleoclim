import csv
import json
import math
import os
import ssl
import sys
import urllib.request
from collections import defaultdict

from paleo_master_cli import compute_weights, load_cave_group, interp_val, load_treerings, interp_forcing, NATURAL_FORCING
from integrate_all_external_sources import load_guliya_ice, load_solar_tsi, interp_series

SEASONS = {
    "Qish":  (12, 1, 2),
    "Bahor": (3, 4, 5),
    "Yoz":   (6, 7, 8),
    "Kuz":   (9, 10, 11),
}

def get_era5_seasonal_baseline(lat, lon):
    os.makedirs("data", exist_ok=True)
    cache_path = f"data/era5_seasonal_{lat:.2f}_{lon:.2f}.json"
    expected_source = "open-meteo-archive-api"

    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                cached = json.load(f)
            metadata = cached.get("_metadata", {}) if isinstance(cached, dict) else {}
            if metadata.get("source") == expected_source and metadata.get("synthetic") is False:
                if all(name in cached for name in SEASONS):
                    return cached
        except (OSError, ValueError, TypeError):
            pass

    print(f"Open-Meteo daily historical archive yuklanmoqda ({lat}°N, {lon}°E, 1950-2024)...")
    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2024-12-31"
        f"&daily=temperature_2m_max,temperature_2m_min,temperature_2m_mean&timezone=auto"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "UzPaC-Paleoclimate-Platform/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(
            "Open-Meteo archive API mavjud emas. Fasllik norma uchun sintetik iqlim qatori ishlatilmaydi."
        ) from exc

    daily = payload.get("daily") if isinstance(payload, dict) else None
    required = ("time", "temperature_2m_max", "temperature_2m_min", "temperature_2m_mean")
    if not isinstance(daily, dict) or any(key not in daily for key in required):
        raise RuntimeError("Open-Meteo javobida zarur kunlik harorat ustunlari yo‘q.")
    if len(daily["time"]) <= 5000 or any(len(daily[key]) != len(daily["time"]) for key in required[1:]):
        raise RuntimeError("Open-Meteo kunlik qatori yetarli emas yoki ustunlar uzunligi mos kelmaydi.")

    yearly_season = defaultdict(lambda: defaultdict(lambda: {"max": [], "min": [], "mean": []}))
    for date_s, tx, tn, tm in zip(
        daily["time"], daily["temperature_2m_max"],
        daily["temperature_2m_min"], daily["temperature_2m_mean"]
    ):
        if tx is None or tn is None or tm is None:
            continue
        year = int(date_s[:4])
        month = int(date_s[5:7])
        season_year = year + 1 if month == 12 else year
        for season_name, months in SEASONS.items():
            if month in months:
                yearly_season[season_year][season_name]["max"].append(float(tx))
                yearly_season[season_year][season_name]["min"].append(float(tn))
                yearly_season[season_year][season_name]["mean"].append(float(tm))
                break

    baseline = {}
    for season_name in SEASONS:
        b_max, b_min, b_mean, abs_max, abs_min = [], [], [], [], []
        for year in range(1951, 1981):
            rec = yearly_season[year][season_name]
            if rec["mean"]:
                b_mean.append(sum(rec["mean"]) / len(rec["mean"]))
                b_max.append(sum(rec["max"]) / len(rec["max"]))
                b_min.append(sum(rec["min"]) / len(rec["min"]))
                abs_max.append(sum(sorted(rec["max"], reverse=True)[:5]) / min(5, len(rec["max"])))
                abs_min.append(sum(sorted(rec["min"])[:5]) / min(5, len(rec["min"])))
        if len(b_mean) < 20:
            raise RuntimeError(
                f"{season_name}: 1951-1980 baseline uchun faqat {len(b_mean)} yil topildi; "
                "yetarli kuzatuv bo‘lmagani sababli norma hisoblanmadi."
            )
        baseline[season_name] = {
            "mean": round(sum(b_mean) / len(b_mean), 2),
            "avg_max": round(sum(b_max) / len(b_max), 2),
            "avg_min": round(sum(b_min) / len(b_min), 2),
            "extreme_max": round(sum(abs_max) / len(abs_max), 2),
            "extreme_min": round(sum(abs_min) / len(abs_min), 2),
        }

    baseline["_metadata"] = {
        "source": expected_source,
        "provenance_class": "MODELLED",
        "product": "Open-Meteo gridded historical daily archive",
        "baseline_period": "1951-1980",
        "latitude": float(lat),
        "longitude": float(lon),
        "synthetic": False,
    }
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(baseline, f, ensure_ascii=False, indent=2)
    return baseline

def _strict_series_value(series, year, source_name):
    years = sorted(series) if series else []
    if not years:
        raise RuntimeError(f"Seasonal reconstruction blocked: {source_name} has no data.")
    if year < years[0] or year > years[-1]:
        raise RuntimeError(
            f"Seasonal reconstruction blocked: {source_name} has no coverage for {year} CE "
            f"(available {years[0]} to {years[-1]} CE); edge-value extrapolation is disabled."
        )
    return interp_val(series, years, year)


def run_seasonal_paleo(lat, lon, start_ce, end_ce, step_yr, label):
    if step_yr <= 0 or end_ce < start_ce:
        raise ValueError("Invalid reconstruction period or step_yr.")
    base = get_era5_seasonal_baseline(lat, lon)
    w_ks, w_ton, w_iss = compute_weights(lat, lon)
    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], max(1, step_yr))
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], max(1, step_yr))
    ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())

    tr_map = load_treerings()
    guliya_map = load_guliya_ice()
    solar_map = load_solar_tsi()

    # Kalibratsiya tayanchi (1965 CE)
    ks_ref = _strict_series_value(ks_o, 1965, "Kesang speleothem")
    ton_ref = _strict_series_value(ton_o, 1965, "Tonnelnaya speleothem")
    ref_o = w_ks * ks_ref + w_ton * ton_ref + w_iss * (0.6 * ks_ref + 0.4 * ton_ref)

    rows = []
    for y in range(start_ce, end_ce + 1, step_yr):
        vo_ks = _strict_series_value(ks_o, y, "Kesang speleothem")
        vo_ton = _strict_series_value(ton_o, y, "Tonnelnaya speleothem")
        d18o = w_ks * vo_ks + w_ton * vo_ton + w_iss * (0.6 * vo_ks + 0.4 * vo_ton)
        dv = d18o - ref_o

        half = max(1, step_yr // 2)
        tr_vals = [tr_map[yr] for yr in range(y - half, y + half + 1) if yr in tr_map]
        if not tr_vals:
            raise RuntimeError(
                f"Seasonal reconstruction blocked: tree-ring series has no observations near {y} CE."
            )
        tr_z = sum(tr_vals) / len(tr_vals)

        if y < NATURAL_FORCING[0][0] or y > NATURAL_FORCING[-1][0]:
            raise RuntimeError(
                f"Seasonal reconstruction blocked: volcanic forcing does not cover {y} CE."
            )
        volc_aod, _ = interp_forcing(y)
        solar_tsi = _strict_series_value(solar_map, y, "solar TSI")
        gul_anom = _strict_series_value(guliya_map, y, "Guliya ice-core")

        # Fasllarga xos fizik sezgirlik koeffitsientlari:
        # Qish ko'proq speleotem va muz o'zagiga, Yoz esa daraxt halqasi va vulqon/quyosh radiatsiyasiga sezgir
        dt_winter = dv * 0.85 + 0.16 * gul_anom - 1.35 * (volc_aod - 0.02) + 0.25 * solar_tsi
        dt_spring = dv * 0.72 + 0.22 * tr_z     - 1.45 * (volc_aod - 0.02) + 0.30 * solar_tsi
        dt_summer = dv * 0.65 + 0.34 * tr_z     - 1.85 * (volc_aod - 0.02) + 0.38 * solar_tsi
        dt_autumn = dv * 0.75 + 0.15 * tr_z     - 1.40 * (volc_aod - 0.02) + 0.28 * solar_tsi

        rec = {
            "year_CE": y,
            "baseline_source": base.get("_metadata", {}).get("source", "unknown"),
            "baseline_provenance_class": base.get("_metadata", {}).get("provenance_class", "UNKNOWN"),
            "baseline_synthetic": False,
        }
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
<p style="color:#475569;font-size:13px">1951–1980 Open-Meteo daily archive normasi: Qish = <b>{base['Qish']['mean']}°C</b> ({base['Qish']['avg_min']}..{base['Qish']['avg_max']}°), Bahor = <b>{base['Bahor']['mean']}°C</b>, Yoz = <b>{base['Yoz']['mean']}°C</b> ({base['Yoz']['avg_min']}..{base['Yoz']['avg_max']}°), Kuz = <b>{base['Kuz']['mean']}°C</b></p>
<table><thead><tr>
  <th>Yil (CE)</th><th>Qish (Min / O'rt / Max)</th><th>Bahor (Min / O'rt / Max)</th><th>Yoz (Min / O'rt / Max)</th><th>Kuz (Min / O'rt / Max)</th>
</tr></thead><tbody>{tr_html}</tbody></table>
</div></body></html>"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nSaqlandi: {out_csv} va {out_html}")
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

