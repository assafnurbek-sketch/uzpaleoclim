import csv
import glob
import json
import math
import os


def _load_era_series():
    series = []
    for p in sorted(glob.glob("data/era5_master_*.csv")):
        parts = os.path.basename(p).replace(".csv", "").split("_")
        try:
            elat, elon = float(parts[-2]), float(parts[-1])
        except ValueError:
            continue
        by_y = {}
        with open(p, encoding="utf-8", errors="ignore") as f:
            for r in csv.DictReader(f):
                if r.get("year") and r.get("temp_C") not in (None, ""):
                    try:
                        by_y[int(float(r["year"]))] = float(r["temp_C"])
                    except ValueError:
                        pass
        if by_y:
            series.append((elat, elon, by_y))

    qanqa_path = "data/qanqa_era5_1950_2025.csv"
    if os.path.exists(qanqa_path):
        by_y = {}
        with open(qanqa_path, encoding="utf-8", errors="ignore") as f:
            for r in csv.DictReader(f):
                if r.get("year") and r.get("temp_mean_C") not in (None, ""):
                    try:
                        by_y[int(float(r["year"]))] = float(r["temp_mean_C"])
                    except ValueError:
                        pass
        if by_y:
            series.append((40.97, 68.83, by_y))
    return series


def _metrics(pairs):
    n = len(pairs)
    if n == 0:
        return None
    bias = sum(p - o for p, o in pairs) / n
    mae = sum(abs(p - o) for p, o in pairs) / n
    rmse = math.sqrt(sum((p - o) ** 2 for p, o in pairs) / n)
    w05 = 100.0 * sum(1 for p, o in pairs if abs(p - o) <= 0.5) / n
    w10 = 100.0 * sum(1 for p, o in pairs if abs(p - o) <= 1.0) / n
    return n, bias, mae, rmse, w05, w10


def run_220_calibration():
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use(["CAL-001", "CAL-002"])
    from uzpac.science.quarantine_policy import require_legacy_pipeline_disabled
    require_legacy_pipeline_disabled()
    master_path = "data/master_220_sites.json"
    if not os.path.exists(master_path):
        raise FileNotFoundError("data/master_220_sites.json topilmadi")

    raw = json.load(open(master_path, encoding="utf-8", errors="ignore"))
    sites = raw.get("sites", raw) if isinstance(raw, dict) else raw
    era_series = _load_era_series()

    global_by_y = {}
    all_yrs = sorted({y for _, _, d in era_series for y in d.keys()})
    for y in all_yrs:
        vals = [d[y] for _, _, d in era_series if y in d]
        if vals:
            global_by_y[y] = sum(vals) / len(vals)

    ml_rows_cache = {}
    for mp in sorted(glob.glob("results/ML_TOP3_*.csv")):
        with open(mp, encoding="utf-8", errors="ignore") as f:
            ml_rows_cache[os.path.basename(mp).lower()] = list(csv.DictReader(f))

    out_rows = []
    for idx, s in enumerate(sites, 1):
        name = str(s.get("name") or f"site_{idx}").strip()
        lat = s.get("lat")
        lon = s.get("lon")
        geo_unit = str(s.get("geo_unit") or s.get("region") or "").strip()
        ml_file = str(s.get("ml_file") or "").strip().lower()

        e_map = global_by_y
        try:
            flat, flon = float(lat), float(lon)
            if era_series:
                best = min(era_series, key=lambda x: (x[0] - flat) ** 2 + (x[1] - flon) ** 2)
                e_map = best[2]
        except (TypeError, ValueError):
            pass

        matched_rows = ml_rows_cache.get(ml_file, [])
        if not matched_rows:
            norm = "".join(ch.lower() if ch.isalnum() else "_" for ch in name).strip("_")
            for k, rlist in ml_rows_cache.items():
                if norm and (norm in k or k.startswith(norm[:7])):
                    matched_rows = rlist
                    break

        series = []
        for r in matched_rows:
            if not r.get("year_CE") or r.get("Ensemble_T_C") in (None, ""):
                continue
            try:
                y = int(float(r["year_CE"]))
                pred = float(r["Ensemble_T_C"])
            except ValueError:
                continue
            if 1900 <= y <= 2025:
                dec = [e_map[yy] for yy in range(y, y + 10) if yy in e_map]
                if dec:
                    series.append((y, pred, sum(dec) / len(dec)))

        if series:
            all_pairs = [(p, o) for _, p, o in series]
            train_pairs = [(p, o) for y, p, o in series if y <= 1990]
            b_hat = (sum(p - o for p, o in train_pairs) / len(train_pairs)) if train_pairs else (sum(p - o for p, o in all_pairs) / len(all_pairs))
            corr_pairs = [(p - b_hat, o) for _, p, o in series]
            n, rb, rmae, rrmse, rw05, rw10 = _metrics(all_pairs)
            _, _, cmae, crmse, cw05, cw10 = _metrics(corr_pairs)
            out_rows.append({
                "site_id": s.get("site_id", idx),
                "name": name,
                "geo_unit": geo_unit,
                "n_1900_2025": n,
                "learned_bias_C": round(b_hat, 4),
                "raw_mae_C": round(rmae, 4),
                "corr_mae_C": round(cmae, 4),
                "corr_rmse_C": round(crmse, 4),
                "corr_within_05C_pct": round(cw05, 1),
                "corr_within_10C_pct": round(cw10, 1),
                "status": "calibrated",
            })
        else:
            out_rows.append({
                "site_id": s.get("site_id", idx),
                "name": name,
                "geo_unit": geo_unit,
                "n_1900_2025": 0,
                "learned_bias_C": 0.0,
                "raw_mae_C": "",
                "corr_mae_C": "",
                "corr_rmse_C": "",
                "corr_within_05C_pct": "",
                "corr_within_10C_pct": "",
                "status": "base_ready_awaiting_1900_2025_series",
            })

    os.makedirs("results", exist_ok=True)
    out_path = "results/calibrated_220_temp_1900_2025.csv"
    cols = [
        "site_id", "name", "geo_unit", "n_1900_2025", "learned_bias_C",
        "raw_mae_C", "corr_mae_C", "corr_rmse_C", "corr_within_05C_pct",
        "corr_within_10C_pct", "status"
    ]
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out_rows)
    return out_path, out_rows


if __name__ == "__main__":
    p, rows = run_220_calibration()
    cal = [r for r in rows if r["status"] == "calibrated"]
    print(f"Jami={len(rows)} | Kalibrlangan(1900-2025)={len(cal)} | Fayl={p}")
    if cal:
        avg05 = sum(r["corr_within_05C_pct"] for r in cal) / len(cal)
        avg10 = sum(r["corr_within_10C_pct"] for r in cal) / len(cal)
        avg_mae = sum(r["corr_mae_C"] for r in cal) / len(cal)
        print(f"O'rtacha <=0.5C={avg05:.1f}% | <=1.0C={avg10:.1f}% | MAE={avg_mae:.3f}C")
