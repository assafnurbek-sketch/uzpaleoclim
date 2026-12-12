import csv
import html
import os

from uzpaleoclim import UZB_PRESETS
from ml_paleo_ensemble import run_ml_reconstruction
from seasonal_paleo import run_seasonal_paleo
from soil_self_healing import get_soilgrids_profile
from uzpac.site_registry import load_site_registry

def load_all_presets():
    presets = {}
    if os.path.exists(
        os.path.join(os.path.dirname(__file__), "data", "uzb_archaeological_sites.json")
    ):
        sites, _ = load_site_registry()
        for idx, site in enumerate(sites):
            site_id = site["site_id"]
            record = {
                "site_id": site_id,
                "legacy_master_site_id": site["legacy_master_site_id"],
                "name": site["name"],
                "lat": site["lat"],
                "lon": site["lon"],
                "region_id": site["region_id"],
                "candidate_region_ids": site["candidate_region_ids"],
                "classification_status": site["classification_status"],
                "classification_source": site["geography"]["source"],
                "geography": site["geography"],
                "occupation_chronology": site["occupation_chronology"],
                "country_code": site.get("country_code", "UZ"),
            }
            presets[site_id] = record
            # Backwards compatibility for older saved selections; the UI now
            # emits stable site_id values only.
            presets[f"site_{idx}"] = record
    else:
        for key, value in UZB_PRESETS.items():
            record = dict(value)
            record.setdefault("site_id", key)
            record.setdefault("candidate_region_ids", [])
            record.setdefault("classification_status", "needs_review")
            record.setdefault("occupation_chronology", {"status": "unresolved", "phases": []})
            presets[key] = record
    return presets

def run_multi_site_comparison(site_keys, start_ce=300, end_ce=400, step_yr=10):
    presets = load_all_presets()
    requested_keys = list(dict.fromkeys(site_keys))
    if not requested_keys:
        raise ValueError("At least one archaeological site must be selected.")
    unknown_keys = [key for key in requested_keys if key not in presets]
    if unknown_keys:
        raise ValueError(f"Unknown archaeological site IDs: {', '.join(unknown_keys)}")
    if start_ce > end_ce or step_yr < 1:
        raise ValueError("Invalid comparison period or step.")
    summary_rows = []
    series_data = {}

    for k in requested_keys:
        p = presets[k]
        lat, lon, label = p["lat"], p["lon"], p["name"]

        ml_html = run_ml_reconstruction(lat, lon, start_ce, end_ce, step_yr, label)
        ml_csv = ml_html.replace(".html", ".csv")
        sn_html = run_seasonal_paleo(lat, lon, start_ce, end_ce, step_yr, label)
        sn_csv = sn_html.replace(".html", ".csv")
        soil = get_soilgrids_profile(lat, lon)

        with open(ml_csv, "r", encoding="utf-8") as f:
            ml_rows = list(csv.DictReader(f))
        with open(sn_csv, "r", encoding="utf-8") as f:
            sn_rows = list(csv.DictReader(f))

        if not ml_rows or not sn_rows:
            raise RuntimeError(f"Comparison blocked for {k}: ML or seasonal output is empty.")
        ml_by_year = {int(row["year_CE"]): row for row in ml_rows}
        sn_by_year = {int(row["year_CE"]): row for row in sn_rows}
        if len(ml_by_year) != len(ml_rows) or len(sn_by_year) != len(sn_rows):
            raise RuntimeError(f"Comparison blocked for {k}: duplicate year values in output.")
        if set(ml_by_year) != set(sn_by_year):
            raise RuntimeError(f"Comparison blocked for {k}: ML and seasonal year coverage differs.")
        aligned_years = sorted(ml_by_year)
        ml_rows = [ml_by_year[year] for year in aligned_years]
        sn_rows = [sn_by_year[year] for year in aligned_years]
        n_ml, n_seasonal = len(ml_rows), len(sn_rows)
        avg_t = round(sum(float(r["Ensemble_T_C"]) for r in ml_rows) / n_ml, 2)
        avg_feels = round(sum(float(r["Ensemble_Feels_C"]) for r in ml_rows) / n_ml, 2)
        avg_p = round(sum(float(r["Ensemble_P_mm"]) for r in ml_rows) / n_ml, 1)
        avg_q = round(sum(float(r["River_Q_m3s"]) for r in ml_rows) / n_ml, 1)
        qish_min = round(min(float(r["Qish_min"]) for r in sn_rows), 1)
        qish_mean = round(sum(float(r["Qish_mean"]) for r in sn_rows) / n_seasonal, 1)
        bahor_mean = round(sum(float(r["Bahor_mean"]) for r in sn_rows) / n_seasonal, 1)
        yoz_mean = round(sum(float(r["Yoz_mean"]) for r in sn_rows) / n_seasonal, 1)
        yoz_max = round(max(float(r["Yoz_max"]) for r in sn_rows), 1)
        kuz_mean = round(sum(float(r["Kuz_mean"]) for r in sn_rows) / n_seasonal, 1)
        best_crop = ml_rows[0]["Best_Crop"]
        geography = p.get("geography") or {}
        classification_source = p.get("classification_source") or {}

        summary_rows.append({
            "site_key": k,
            "site_id": p.get("site_id", k),
            "legacy_master_site_id": p.get("legacy_master_site_id", ""),
            "name": label,
            "lat": lat,
            "lon": lon,
            "region_id": p.get("region_id") or "",
            "candidate_region_ids": ",".join(p.get("candidate_region_ids") or []),
            "classification_status": p.get("classification_status", "needs_review"),
            "geography_status": geography.get("status", "unassigned"),
            "classification_reference": classification_source.get("reference", ""),
            "classification_citation_status": geography.get("citation_status", "unverified"),
            "occupation_chronology_status": (
                p.get("occupation_chronology") or {}
            ).get("status", "unresolved"),
            "soil_score": soil if soil is not None else "",
            "avg_T_C": avg_t,
            "avg_Feels_C": avg_feels,
            "qish_min_C": qish_min,
            "qish_mean_C": qish_mean,
            "bahor_mean_C": bahor_mean,
            "yoz_mean_C": yoz_mean,
            "yoz_max_C": yoz_max,
            "kuz_mean_C": kuz_mean,
            "avg_P_mm": avg_p,
            "avg_River_Q": avg_q,
            "best_crop": best_crop,
        })
        series_site_id = p.get("site_id", k)
        series_data[series_site_id] = {
            "site_id": series_site_id,
            "name": label,
            "years": [int(r["year_CE"]) for r in ml_rows],
            "T": [float(r["Ensemble_T_C"]) for r in ml_rows],
            "Feels": [float(r["Ensemble_Feels_C"]) for r in ml_rows],
            "P": [float(r["Ensemble_P_mm"]) for r in ml_rows],
            "Q": [float(r["River_Q_m3s"]) for r in ml_rows],
            "YozMax": [float(r["Yoz_max"]) for r in sn_rows],
            "QishMin": [float(r["Qish_min"]) for r in sn_rows],
            "BahorMean": [float(r["Bahor_mean"]) for r in sn_rows],
            "KuzMean": [float(r["Kuz_mean"]) for r in sn_rows],
        }

    if not summary_rows:
        raise RuntimeError("Comparison produced no site summaries; no report was written.")
    os.makedirs("results", exist_ok=True)
    out_csv = f"results/COMPARE_{len(summary_rows)}sites_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=summary_rows[0].keys())
        w.writeheader()
        w.writerows(summary_rows)

    out_html = f"results/COMPARE_{len(summary_rows)}sites_{start_ce}_{end_ce}_CE.html"
    tr_html = "".join(
        f"<tr><td><b>{html.escape(str(r['name']))}</b><br><small>{r['site_id']} · "
        f"{r['lat']}°N, {r['lon']}°E</small>"
        f"<br><small>Region: {r['region_id'] or 'unconfirmed'}"
        f" ({r['geography_status']}); chronology: {r['occupation_chronology_status']}</small>"
        f"<br><small>Source ({r['classification_citation_status']}): "
        f"{html.escape(str(r['classification_reference'] or 'No citation supplied'))}</small></td>"
        f"<td><b>{r['soil_score'] or '—'}</b>{'/100' if r['soil_score'] != '' else ''}</td>"
        f"<td><b>{r['avg_T_C']}°C</b></td><td>{r['avg_Feels_C']}°C</td>"
        f"<td>{r['qish_min_C']}° / {r['qish_mean_C']}°</td>"
        f"<td>{r['bahor_mean_C']}°C</td>"
        f"<td>{r['yoz_mean_C']}° / {r['yoz_max_C']}°</td>"
        f"<td>{r['kuz_mean_C']}°C</td>"
        f"<td><b>{r['avg_P_mm']} mm</b></td><td>{r['avg_River_Q']} m³/s</td><td><b>{r['best_crop']}</b></td></tr>"
        for r in summary_rows
    )
    html = """<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>Qiyosiy Tahlil ({start_ce}–{end_ce} CE)</title>
    <style>body{{font-family:system-ui,sans-serif;background:#f1f5f9;margin:20px}}.wrap{{max-width:1260px;margin:auto;background:#fff;padding:22px;border-radius:12px}}table{{width:100%;border-collapse:collapse;font-size:12px}}th,td{{border:1px solid #cbd5e1;padding:7px;text-align:center}}th{{background:#0f172a;color:#fff}}@media print {
    thead { display: table-header-group; }
    tr { break-inside: avoid; page-break-inside: avoid; }
    }
    </style></head>
    <body><div class="wrap"><h2>O'zbekiston Yodgorliklari — Barcha Aspektlar Bo'yicha Qiyosiy Hisobot ({start_ce}–{end_ce} CE)</h2>
    <table><thead><tr><th>Yodgorlik</th><th>Tuproq</th><th>O'rt T</th><th>His qil. T</th><th>Qish (Min/O'rt)</th><th>Bahor O'rt</th><th>Yoz (O'rt/Max)</th><th>Kuz O'rt</th><th>Yog'in</th><th>Daryo Q</th><th>Dominant Ekin</th></tr></thead>
    <tbody>{tr_html}</tbody></table></div></body></html>"""
    html = html.replace("{start_ce}", str(start_ce))
    html = html.replace("{end_ce}", str(end_ce))
    html = html.replace("{tr_html}", tr_html)
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    html = html.replace("{start_ce}", str(start_ce)).replace("{end_ce}", str(end_ce)).replace("{tr_html}", tr_html)
    return out_html, out_csv, summary_rows, series_data
