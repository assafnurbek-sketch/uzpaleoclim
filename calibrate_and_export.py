import csv
import math
import shutil
import os

# Eslatma: O'tkazish koeffitsiyentlari Markaziy Osiyo speleotemlari uchun
# adabiyotlardagi taxminiy empirik sezgirlikka asoslangan (kalibrlash uchun).
D18O_TO_TEMP_C = 1.45     # +1 permil d18O ~ +1.45 °C mintaqaviy isish/bug'lanish signali
D18O_TO_MOIST_PCT = -8.5  # +1 permil d18O ~ -8.5% samarali namlik kamayishi
D13C_TO_VEG_PCT = -12.0   # d13C siljishi tuproq CO2 va o'simlik qoplami indeksi (%)

CO2_ANCHORS = [
    (11700, 265.0), (10000, 263.0), (8000, 260.0), (6000, 265.0),
    (4000, 273.0),  (2000, 279.0),  (500, 282.0),  (100, 285.0),
    (0, 311.0),     (-50, 369.0),   (-100, 390.0),
]

SSP_SCENARIOS = {
    "SSP1-2.6 (Past)":   [(2050, 445), (2075, 440), (2100, 430)],
    "SSP2-4.5 (O'rta)":  [(2050, 500), (2075, 550), (2100, 585)],
    "SSP5-8.5 (Yuqori)": [(2050, 560), (2075, 750), (2100, 1050)],
}

def interp_co2(age_bp):
    if age_bp >= CO2_ANCHORS[0][0]:
        return CO2_ANCHORS[0][1]
    if age_bp <= CO2_ANCHORS[-1][0]:
        return CO2_ANCHORS[-1][1]
    for i in range(len(CO2_ANCHORS) - 1):
        a1, c1 = CO2_ANCHORS[i]
        a2, c2 = CO2_ANCHORS[i + 1]
        if a1 >= age_bp >= a2:
            return c1 + ((a1 - age_bp) / (a1 - a2)) * (c2 - c1)
    return 280.0

def load_and_fit(csv_path):
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use("calibrate_and_export.py.load_and_fit", ["CAL-003","GHG-005"])
    rows = []
    with open(csv_path, "r", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            age = float(r["age_bp"])
            rows.append({"age_bp": age, "val": float(r["proxy_val"]), "co2": interp_co2(age)})
    rows.sort(key=lambda x: x["age_bp"], reverse=True)

    X, Y = [], []
    for i in range(1, len(rows)):
        X.append([1.0, rows[i - 1]["val"], math.log(rows[i]["co2"] / 280.0)])
        Y.append(rows[i]["val"])

    lam = 1e-3
    A = [[0.0] * 3 for _ in range(3)]
    b = [0.0] * 3
    for x, y in zip(X, Y):
        for r in range(3):
            b[r] += x[r] * y
            for c in range(3):
                A[r][c] += x[r] * x[c]
    A[1][1] += lam
    A[2][2] += lam

    aug = [A[i] + [b[i]] for i in range(3)]
    for i in range(3):
        piv = aug[i][i]
        for j in range(i, 4):
            aug[i][j] /= piv
        for k in range(3):
            if k != i:
                f_val = aug[k][i]
                for j in range(i, 4):
                    aug[k][j] -= f_val * aug[i][j]
    w0, w1, w2 = aug[0][3], aug[1][3], aug[2][3]

    split = max(5, int(len(X) * 0.8))
    test_preds = [w0 + w1 * x[1] + w2 * x[2] for x in X[split:]]
    rmse = math.sqrt(sum((y - p) ** 2 for y, p in zip(Y[split:], test_preds)) / len(test_preds))
    return rows[-1]["val"], (w0, w1, w2), rmse

last_o, w_o, rmse_o = load_and_fit("regional_holocene_d18o.csv")
last_c, w_c, rmse_c = load_and_fit("regional_holocene_d13c.csv")

export_rows = []
print(f"{'Ssenariy':18s} | {'Yil':4s} | {'CO2':4s} | {'d18O':7s} | {'Est. dT (°C)':14s} | {'Est. Namlik (%)':15s} | {'d13C':7s}")
print("-" * 86)

for sc_name, steps in SSP_SCENARIOS.items():
    cur_o, cur_c = last_o, last_c
    for year, co2 in steps:
        forcing = math.log(co2 / 280.0)
        cur_o = cur_o + 0.25 * ((w_o[0] + w_o[1] * cur_o + w_o[2] * forcing) - cur_o)
        cur_c = cur_c + 0.25 * ((w_c[0] + w_c[1] * cur_c + w_c[2] * forcing) - cur_c)

        delta_o = cur_o - last_o
        delta_c = cur_c - last_c

        dt_c = round(delta_o * D18O_TO_TEMP_C, 2)
        dt_err = round(0.25 * rmse_o * D18O_TO_TEMP_C, 2)
        dm_pct = round(delta_o * D18O_TO_MOIST_PCT, 1)
        veg_pct = round(delta_c * D13C_TO_VEG_PCT, 1)

        export_rows.append({
            "scenario": sc_name,
            "year": year,
            "co2_ppm": co2,
            "pred_d18o": round(cur_o, 4),
            "delta_d18o_vs_now": round(delta_o, 4),
            "est_delta_T_C": dt_c,
            "uncertainty_T_C": dt_err,
            "est_moisture_change_pct": dm_pct,
            "pred_d13c": round(cur_c, 4),
            "est_veg_index_pct": veg_pct,
        })
        print(f"{sc_name:18s} | {year:<4d} | {co2:<4d} | {cur_o:+7.3f} | {dt_c:+6.2f} ± {dt_err:.2f} | {dm_pct:+14.1f}% | {cur_c:+7.3f}")

out_csv = "results/uz_climate_projections_2100.csv"
with open(out_csv, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=export_rows[0].keys())
    w.writeheader()
    w.writerows(export_rows)

for artifact in ["dual_isotope_ssp_dashboard.html", "regional_holocene_d18o.csv", "regional_holocene_d13c.csv"]:
    if os.path.exists(artifact):
        shutil.copy2(artifact, f"results/{artifact}")

print(f"\nYakuniy natijalar saqlandi: {out_csv} va results/ papkasi.")
