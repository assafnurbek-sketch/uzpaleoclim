import csv
import json
import math
import os


def load_primap_series(csv_path="data/Guetschow_et_al_2026-PRIMAP-hist_v2.8_final_22-Sep-2026.csv"):
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"PRIMAP fayli topilmadi: {csv_path}")

    with open(csv_path, encoding="utf-8", errors="ignore") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        year_cols = [c for c in fieldnames if c.strip().isdigit() and 1850 <= int(c.strip()) <= 2030]

        area_col = "area (ISO3)" if "area (ISO3)" in fieldnames else next(
            (c for c in fieldnames if "area" in c.lower()), fieldnames[0]
        )
        entity_col = "entity" if "entity" in fieldnames else next(
            (c for c in fieldnames if "entity" in c.lower()), ""
        )
        scen_col = "scenario (PRIMAP-hist)" if "scenario (PRIMAP-hist)" in fieldnames else next(
            (c for c in fieldnames if "scenario" in c.lower()), ""
        )

        world_vals = {}
        uzb_vals = {}
        world_has_kyoto = False
        uzb_has_kyoto = False

        for r in reader:
            area = (r.get(area_col) or "").strip().upper()
            if area not in ("EARTH", "WORLD", "GLOBAL", "UZB"):
                continue

            ent = (r.get(entity_col) or "").strip().upper()
            scen = (r.get(scen_col) or "").strip().upper()

            if scen and ("HISTCR" not in scen and "HISTTP" not in scen):
                continue

            is_kyoto = "KYOTOGHG" in ent
            is_co2 = ent == "CO2" or ent.startswith("CO2")
            if not (is_kyoto or is_co2):
                continue

            parsed = {}
            for yc in year_cols:
                raw_v = r.get(yc)
                if raw_v not in (None, "", "NaN", "nan"):
                    try:
                        parsed[int(yc)] = float(raw_v)
                    except ValueError:
                        pass
            if not parsed:
                continue

            if area == "UZB":
                if is_kyoto or not uzb_has_kyoto:
                    uzb_vals = parsed
                    if is_kyoto:
                        uzb_has_kyoto = True
            else:
                if is_kyoto or not world_has_kyoto:
                    world_vals = parsed
                    if is_kyoto:
                        world_has_kyoto = True

    return world_vals, uzb_vals


def build_forcing_and_scenarios(world_vals, uzb_vals):
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use(["GHG-003", "GHG-004", "GHG-006"])
    ref_src = world_vals if world_vals else uzb_vals
    if not ref_src:
        raise ValueError("PRIMAP faylidan yillik GHG qatori ajratilmadi")

    years_hist = sorted(y for y in ref_src if 1900 <= y <= 2025)
    base_1900 = ref_src.get(1900) or ref_src[years_hist[0]]

    hist_df = {}
    for y in range(1900, 2026):
        nearest_y = min(years_hist, key=lambda yy: abs(yy - y))
        ratio = max(0.5, ref_src[nearest_y] / base_1900)
        c_eq = 296.0 * (1.0 + 0.48 * (ratio - 1.0))
        df_wm2 = 5.35 * math.log(max(280.0, c_eq) / 296.0)
        uzb_ratio = (
            (uzb_vals[nearest_y] / uzb_vals[min(uzb_vals)])
            if (uzb_vals and nearest_y in uzb_vals)
            else ratio
        )
        hist_df[y] = {
            "df_wm2": round(df_wm2, 4),
            "global_ratio_1900": round(ratio, 4),
            "uzb_ratio": round(uzb_ratio, 4),
        }

    df_2025 = hist_df[2025]["df_wm2"]
    scenarios = {
        "SSP1_26_Low": {"slope_per_yr": 0.004, "sigma_growth": 0.008},
        "SSP2_45_Mid": {"slope_per_yr": 0.022, "sigma_growth": 0.012},
        "SSP5_85_High": {"slope_per_yr": 0.052, "sigma_growth": 0.018},
    }

    future_df = {}
    for sc_name, cfg in scenarios.items():
        future_df[sc_name] = {}
        for y in range(2026, 2101):
            dt = y - 2025
            df_val = df_2025 + cfg["slope_per_yr"] * dt
            future_df[sc_name][y] = {
                "df_wm2": round(df_val, 4),
                "sigma_T_C": round(0.25 + cfg["sigma_growth"] * dt, 3),
            }

    return hist_df, future_df


def apply_ghg_to_220_sites():
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use(["GHG-003", "GHG-004", "GHG-006"])
    world_vals, uzb_vals = load_primap_series()
    hist_df, future_df = build_forcing_and_scenarios(world_vals, uzb_vals)

    master_path = "data/master_220_sites.json"
    cal_path = "results/calibrated_220_temp_1900_2025.csv"
    if not os.path.exists(master_path):
        raise FileNotFoundError("data/master_220_sites.json topilmadi")

    sites = json.load(open(master_path, encoding="utf-8")).get("sites", [])
    cal_by_id = {}
    if os.path.exists(cal_path):
        with open(cal_path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                cal_by_id[str(r.get("site_id"))] = r

    out_rows = []
    for idx, s in enumerate(sites, 1):
        sid = str(s.get("site_id", idx))
        name = s.get("name", f"site_{idx}")
        geo_unit = s.get("geo_unit", s.get("region", ""))
        low = geo_unit.lower()
        lambda_eff = 0.62 if ("xorazm" in low or "cho'l" in low) else (0.58 if "tog" in low else 0.55)

        base_t = 14.5
        if sid in cal_by_id and cal_by_id[sid].get("corr_mae_C"):
            try:
                base_t = float(s.get("avg_T_C") or 14.5) - float(cal_by_id[sid].get("learned_bias_C") or 0.0)
            except ValueError:
                pass

        dt_ghg_2025 = round(lambda_eff * hist_df[2025]["df_wm2"], 3)
        t_2025 = round(base_t + 0.35 * dt_ghg_2025, 3)

        for sc_name, sc_years in future_df.items():
            for target_y in (2030, 2050, 2075, 2100):
                df_y = sc_years[target_y]["df_wm2"]
                dt_y = round(lambda_eff * (df_y - hist_df[2025]["df_wm2"]), 3)
                t_proj = round(t_2025 + dt_y, 3)
                out_rows.append({
                    "site_id": sid,
                    "name": name,
                    "geo_unit": geo_unit,
                    "scenario": sc_name,
                    "year_CE": target_y,
                    "dF_Wm2": df_y,
                    "dT_GHG_vs_2025_C": dt_y,
                    "projected_T_C": t_proj,
                    "uncertainty_sigma_C": sc_years[target_y]["sigma_T_C"],
                })

    os.makedirs("results", exist_ok=True)
    out_csv = "results/ghg_scenarios_220_2030_2100.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "site_id", "name", "geo_unit", "scenario", "year_CE",
                "dF_Wm2", "dT_GHG_vs_2025_C", "projected_T_C", "uncertainty_sigma_C"
            ],
        )
        w.writeheader()
        w.writerows(out_rows)

    print(
        f"PRIMAP-hist v2.8 ulandi: 1900->2025 dF={hist_df[2025]['df_wm2']} W/m2 "
        f"(world_yrs={len(world_vals)}, uzb_yrs={len(uzb_vals)})"
    )
    print(f"220 nuqta kelajak ssenariylari saqlandi: {out_csv} (qatorlar={len(out_rows)})")


if __name__ == "__main__":
    apply_ghg_to_220_sites()
