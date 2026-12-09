with open("paleo_master_cli.py", "r", encoding="utf-8") as f:
    code = f.read()

ext_import = "from integrate_all_external_sources import load_guliya_ice, load_solar_tsi, get_glofas_baseline, evaluate_crops, interp_series\n"
code = ext_import + code

old_setup = "    tr_map = load_treerings()"
new_setup = """    tr_map = load_treerings()
    guliya_map = load_guliya_ice()
    solar_map = load_solar_tsi()
    base_q = get_glofas_baseline(lat, lon)"""

code = code.replace(old_setup, new_setup)

old_loop = """        volc_aod, solar_tsi = interp_forcing(y)
        dv = d18o - ref_o
        dt_volc = -1.65 * (volc_aod - 0.02)
        dt_sol = 0.45 * (solar_tsi - 0.20)
        tr_t_adj = (0.28 * tr_z) if tr_z is not None else 0.0
        tr_p_adj = (22.0 * tr_z * (base_p / 594.1)) if tr_z is not None else 0.0

        air_t = round(base_t + dv * 0.78 + dt_volc + dt_sol + tr_t_adj, 2)
        feels_t = round(base_app + dv * 0.88 + dt_volc * 1.15 + dt_sol + tr_t_adj * 1.1, 2)
        precip = round(max(base_p + dv * k_prec - 40.0 * (volc_aod - 0.02) + tr_p_adj, 20.0), 1)"""

new_loop = """        volc_aod, _ = interp_forcing(y)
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
        w_sc, b_sc, r_sc, g_sc, best_crop = evaluate_crops(air_t, precip, river_q, base_q)"""

code = code.replace(old_loop, new_loop)

code = code.replace(
    '"precip_mm": precip, "aridity_idx": ai,',
    '"precip_mm": precip, "river_Q_m3s": river_q, "aridity_idx": ai, "best_crop": best_crop,'
)

old_hdr = """    print(f"{'Yil':6s} | {'Havo T':8s} | {'His qil. T':10s} | {'Yog\\'in':9s} | {'Aridlik':7s} | {'Hosildorlik':11s} | {'Daraxt Z':8s} | {'Holat'}")"""
new_hdr = """    print(f"{'Yil':6s} | {'Havo T':8s} | {'His qil. T':10s} | {'Yog\\'in':8s} | {'Daryo Q':9s} | {'Hosildorlik':11s} | {'Eng mos ekin':16s} | {'Holat'}")"""
code = code.replace(old_hdr, new_hdr)

old_prn = """        print(
            f"{r['year_CE']:<6d} | {r['air_T_C']:6.2f}°C | {r['feels_like_C']:8.2f}°C | {r['precip_mm']:6.1f} mm | "
            f"{r['aridity_idx']:7.3f} | {r['agro_yield_100']:7.1f}/100 | {tz_s:>8s} | {r['status']}"
        )"""
new_prn = """        print(
            f"{r['year_CE']:<6d} | {r['air_T_C']:6.2f}°C | {r['feels_like_C']:8.2f}°C | {r['precip_mm']:5.0f} mm | "
            f"{r['river_Q_m3s']:6.1f} m3 | {r['agro_yield_100']:7.1f}/100 | {r['best_crop']:16s} | {r['status']}"
        )"""
code = code.replace(old_prn, new_prn)

with open("paleo_master_cli.py", "w", encoding="utf-8") as f:
    f.write(code)
print("paleo_master_cli.py barcha 4 tashqi manba bilan yangilandi!")
