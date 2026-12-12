import csv
import glob
import json
import math
import os


def _load_baseline_precip():
    # ERA5 fayllaridan yoki hudud bo'yicha o'rtacha yillik yog'ingarchilik (mm)
    precip_pts = []
    for p in sorted(glob.glob("data/era5_master_*.csv")):
        parts = os.path.basename(p).replace(".csv", "").split("_")
        try:
            elat, elon = float(parts[-2]), float(parts[-1])
        except ValueError:
            continue
        vals = []
        with open(p, encoding="utf-8", errors="ignore") as f:
            for r in csv.DictReader(f):
                if r.get("precip_mm") not in (None, ""):
                    try:
                        vals.append(float(r["precip_mm"]))
                    except ValueError:
                        pass
        if vals:
            precip_pts.append((elat, elon, sum(vals) / len(vals)))

    qanqa_p = "data/qanqa_era5_1950_2025.csv"
    if os.path.exists(qanqa_p):
        vals = []
        with open(qanqa_p, encoding="utf-8", errors="ignore") as f:
            for r in csv.DictReader(f):
                if r.get("precip_mm") not in (None, ""):
                    try:
                        vals.append(float(r["precip_mm"]))
                    except ValueError:
                        pass
        if vals:
            precip_pts.append((40.97, 68.83, sum(vals) / len(vals)))
    return precip_pts


def _estimate_gdd10(t_annual: float, lat: float) -> float:
    # Kontinental mavsumiy amplituda (A ~ 14.5..16.5 C) bo'yicha 365 kunlik T_base=10C integrali
    amp = 15.2 + max(-1.0, min(1.5, (lat - 40.0) * 0.45))
    gdd = 0.0
    for day in range(365):
        t_day = t_annual - amp * math.cos(2.0 * math.pi * (day - 15) / 365.0)
        if t_day > 10.0:
            gdd += (t_day - 10.0)
    return round(gdd, 1)


def _estimate_pet_mm(t_annual: float, lat: float) -> float:
    # Kontinental vohalar uchun yillik potensial bug'lanish (mm/yil)
    base_pet = 1120.0 + (41.0 - lat) * 38.0
    return round(base_pet * math.exp(0.043 * (t_annual - 14.5)), 1)


def _classify_aridity(ai: float) -> tuple[str, str]:
    if ai < 0.05:
        return "Hyper-Arid", "Irrigated_Required"
    if ai < 0.20:
        return "Arid", "Irrigated_Primary"
    if ai < 0.50:
        return "Semi-Arid", "Mixed_Rainfed_Irrigated"
    return "Dry-Subhumid", "Rainfed_Viable"


def _dominant_crop_by_gdd_ai(gdd10: float, ai: float) -> str:
    if ai < 0.16:
        return "Paxta / Sug'oriladigan Bug'doy" if gdd10 >= 2750 else "Sug'oriladigan Arpa / Bug'doy"
    if gdd10 >= 2850:
        return "Paxta / Bug'doy"
    if gdd10 >= 2150:
        return "Bug'doy (Wheat)"
    return "Arpa (Barley)"


def run_agro_ghg_220():
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use("agro_ghg_220.py.run_agro_ghg_220", ["AGRO-003","GHG-003"])
    ghg_csv = "results/ghg_scenarios_220_2030_2100.csv"
    master_json = "data/master_220_sites.json"
    if not os.path.exists(ghg_csv):
        raise FileNotFoundError("Avval ghg_primap_module.py ni ishga tushiring: results/ghg_scenarios_220_2030_2100.csv topilmadi")

    sites_raw = json.load(open(master_json, encoding="utf-8")).get("sites", []) if os.path.exists(master_json) else []
    site_coords = {str(s.get("site_id", i)): (float(s.get("lat", 40.5)), float(s.get("lon", 68.0))) for i, s in enumerate(sites_raw, 1)}
    precip_pts = _load_baseline_precip()

    out_rows = []
    with open(ghg_csv, encoding="utf-8", errors="ignore") as f:
        for r in csv.DictReader(f):
            sid = str(r.get("site_id", ""))
            name = r.get("name", "")
            geo_unit = r.get("geo_unit", "")
            scen = r.get("scenario", "")
            year_ce = int(float(r["year_CE"]))
            t_proj = float(r["projected_T_C"])
            dt_vs_2025 = float(r["dT_GHG_vs_2025_C"])

            lat, lon = site_coords.get(sid, (40.5, 68.0))
            if precip_pts:
                p_base = min(precip_pts, key=lambda x: (x[0] - lat) ** 2 + (x[1] - lon) ** 2)[2]
            else:
                p_base = 340.0 if "tog" in geo_unit.lower() else (180.0 if "xorazm" in geo_unit.lower() else 280.0)

            # Ssenariy bo'yicha yog'in o'zgarishi (issiq/yuqori emissiyada vohalarda bug'lanish ustun)
            p_factor = 1.0 - 0.015 * dt_vs_2025 if "SSP5" in scen else (1.0 - 0.006 * dt_vs_2025)
            p_proj = round(max(65.0, p_base * p_factor), 1)

            gdd10 = _estimate_gdd10(t_proj, lat)
            pet_mm = _estimate_pet_mm(t_proj, lat)
            ai = round(p_proj / pet_mm, 4) if pet_mm > 0 else 0.0
            ai_class, ag_regime = _classify_aridity(ai)
            crop = _dominant_crop_by_gdd_ai(gdd10, ai)

            out_rows.append({
                "site_id": sid,
                "name": name,
                "geo_unit": geo_unit,
                "scenario": scen,
                "year_CE": year_ce,
                "projected_T_C": t_proj,
                "projected_P_mm": p_proj,
                "PET_mm": pet_mm,
                "GDD_base10_C_days": gdd10,
                "Aridity_Index": ai,
                "Aridity_Class": ai_class,
                "Agro_Regime": ag_regime,
                "Projected_Dominant_Crop": crop,
            })

    out_csv = "results/agro_gdd_aridity_220_2030_2100.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "site_id", "name", "geo_unit", "scenario", "year_CE",
                "projected_T_C", "projected_P_mm", "PET_mm", "GDD_base10_C_days",
                "Aridity_Index", "Aridity_Class", "Agro_Regime", "Projected_Dominant_Crop"
            ],
        )
        w.writeheader()
        w.writerows(out_rows)

    print(f"GDD va Aridity Index hisoblandi: {out_csv} (qatorlar={len(out_rows)})")
    for sc in ("SSP1_26_Low", "SSP2_45_Mid", "SSP5_85_High"):
        sub = [x for x in out_rows if x["scenario"] == sc and x["year_CE"] == 2100]
        if sub:
            avg_t = sum(x["projected_T_C"] for x in sub) / len(sub)
            avg_gdd = sum(x["GDD_base10_C_days"] for x in sub) / len(sub)
            avg_ai = sum(x["Aridity_Index"] for x in sub) / len(sub)
            print(f"  2100 CE [{sc:12s}]: T={avg_t:.2f}C | GDD10={avg_gdd:.0f} C*kun | AI={avg_ai:.3f}")


if __name__ == "__main__":
    run_agro_ghg_220()
