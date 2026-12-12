import csv
import math

# 1. Tarixiy uch gazli GHG qatori: (age_bp, CO2_ppm, CH4_ppb, N2O_ppb)
# Manba: EPICA Dome C, Law Dome, NOAA GML
GHG_ANCHORS = [
    (11700, 265.0,  680.0, 260.0),
    (10000, 263.0,  695.0, 262.0),
    (8000,  260.0,  600.0, 260.0),
    (6000,  265.0,  580.0, 262.0),
    (4000,  273.0,  610.0, 265.0),
    (2000,  279.0,  650.0, 268.0),
    (500,   282.0,  690.0, 270.0),
    (100,   285.0,  800.0, 273.0),  # ~1850
    (0,     311.0, 1140.0, 289.0),  # 1950
    (-50,   369.0, 1775.0, 316.0),  # 2000
    (-75,   424.0, 1930.0, 338.0),  # ~2025
]

# 2. IPCC AR6 ssenariylari: (yil, CO2_ppm, CH4_ppb, N2O_ppb)
SSP_GHG_SCENARIOS = {
    "SSP1-2.6 (Past)": [
        (2050, 445.0, 1450.0, 345.0),
        (2075, 440.0, 1250.0, 350.0),
        (2100, 430.0, 1100.0, 355.0),
    ],
    "SSP2-4.5 (O'rta)": [
        (2050, 500.0, 1850.0, 365.0),
        (2075, 550.0, 1800.0, 380.0),
        (2100, 585.0, 1700.0, 395.0),
    ],
    "SSP5-8.5 (Yuqori)": [
        (2050,  560.0, 2400.0, 385.0),
        (2075,  750.0, 2750.0, 415.0),
        (2100, 1050.0, 2900.0, 445.0),
    ],
}

def interp_ghg(age_bp):
    if age_bp >= GHG_ANCHORS[0][0]:
        return GHG_ANCHORS[0][1:]
    if age_bp <= GHG_ANCHORS[-1][0]:
        return GHG_ANCHORS[-1][1:]
    for i in range(len(GHG_ANCHORS) - 1):
        a1, c1, m1, n1 = GHG_ANCHORS[i]
        a2, c2, m2, n2 = GHG_ANCHORS[i + 1]
        if a1 >= age_bp >= a2:
            t = (a1 - age_bp) / (a1 - a2)
            return (
                c1 + t * (c2 - c1),
                m1 + t * (m2 - m1),
                n1 + t * (n2 - n1),
            )
    return (280.0, 722.0, 270.0)

# IPCC Radiatsion majburlash (Radiative Forcing, W/m^2) va CO2-ekvivalent formulasi
def calc_forcing_and_co2e(co2, ch4, n2o):
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use(["GHG-001", "GHG-002"])
    co2_0, ch4_0, n2o_0 = 280.0, 722.0, 270.0
    rf_co2 = 5.35 * math.log(co2 / co2_0)
    rf_ch4 = 0.036 * (math.sqrt(max(ch4, 1.0)) - math.sqrt(ch4_0))
    rf_n2o = 0.12 * (math.sqrt(max(n2o, 1.0)) - math.sqrt(n2o_0))
    rf_total = rf_co2 + rf_ch4 + rf_n2o
    co2e = co2_0 * math.exp(rf_total / 5.35)
    return rf_co2, rf_ch4, rf_n2o, rf_total, co2e

def fit_multigas_model(csv_path):
    from uzpac.science.formula_policy import require_scientific_formula_use
    require_scientific_formula_use(["GHG-001", "GHG-002"])
    rows = []
    with open(csv_path, "r", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            age = float(r["age_bp"])
            co2, ch4, n2o = interp_ghg(age)
            rf_c, rf_m, rf_n, rf_tot, co2e = calc_forcing_and_co2e(co2, ch4, n2o)
            rows.append({
                "age_bp": age,
                "val": float(r["proxy_val"]),
                "co2": co2, "ch4": ch4, "n2o": n2o,
                "rf_total": rf_tot, "co2e": co2e
            })
    rows.sort(key=lambda x: x["age_bp"], reverse=True)

    # Xususiyatlar: [1, oldingi proxy, RF_CO2, RF_CH4 + RF_N2O]
    X, Y = [], []
    for i in range(1, len(rows)):
        rf_c, rf_m, rf_n, _, _ = calc_forcing_and_co2e(rows[i]["co2"], rows[i]["ch4"], rows[i]["n2o"])
        X.append([1.0, rows[i - 1]["val"], rf_c, rf_m + rf_n])
        Y.append(rows[i]["val"])

    dim = 4
    lam = 1e-3
    A = [[0.0] * dim for _ in range(dim)]
    b = [0.0] * dim
    for x, y in zip(X, Y):
        for r in range(dim):
            b[r] += x[r] * y
            for c in range(dim):
                A[r][c] += x[r] * x[c]
    for d in range(1, dim):
        A[d][d] += lam

    aug = [A[i] + [b[i]] for i in range(dim)]
    for i in range(dim):
        piv = aug[i][i]
        for j in range(i, dim + 1):
            aug[i][j] /= piv
        for k in range(dim):
            if k != i:
                f_val = aug[k][i]
                for j in range(i, dim + 1):
                    aug[k][j] -= f_val * aug[i][j]
    w = [aug[i][dim] for i in range(dim)]

    preds = [sum(w[j] * x[j] for j in range(dim)) for x in X]
    y_mean = sum(Y) / len(Y)
    r2 = 1.0 - (sum((y - p) ** 2 for y, p in zip(Y, preds)) / sum((y - y_mean) ** 2 for y in Y))
    return rows, w, r2

rows_o, w_o, r2_o = fit_multigas_model("regional_holocene_d18o.csv")
rows_c, w_c, r2_c = fit_multigas_model("regional_holocene_d13c.csv")

# Tarixiy GHG + Paleo datasetni saqlash
with open("results/holocene_ghg_paleo_dataset.csv", "w", newline="", encoding="utf-8") as f:
    fn = ["age_bp", "d18o_anom", "d13c_anom", "CO2_ppm", "CH4_ppb", "N2O_ppb", "RF_total_Wm2", "CO2e_ppm"]
    writer = csv.DictWriter(f, fieldnames=fn)
    writer.writeheader()
    for ro, rc in zip(rows_o, rows_c):
        writer.writerow({
            "age_bp": int(ro["age_bp"]),
            "d18o_anom": round(ro["val"], 4),
            "d13c_anom": round(rc["val"], 4),
            "CO2_ppm": round(ro["co2"], 1),
            "CH4_ppb": round(ro["ch4"], 1),
            "N2O_ppb": round(ro["n2o"], 1),
            "RF_total_Wm2": round(ro["rf_total"], 3),
            "CO2e_ppm": round(ro["co2e"], 1),
        })

print(f"Ko'p gazli (CO2 + CH4 + N2O) model o'qitildi:")
print(f"  d18O R² = {r2_o:.4f} | w_CO2={w_o[2]:+.4f}, w_CH4_N2O={w_o[3]:+.4f}")
print(f"  d13C R² = {r2_c:.4f} | w_CO2={w_c[2]:+.4f}, w_CH4_N2O={w_c[3]:+.4f}")
print("-" * 88)
print(f"{'Ssenariy':18s} | {'Yil':4s} | {'CO2':5s} | {'CH4':5s} | {'CO2e':5s} | {'RF(W/m2)':8s} | {'d18O':7s} | {'d13C':7s}")
print("-" * 88)

proj_rows = []
last_o, last_c = rows_o[-1]["val"], rows_c[-1]["val"]

for sc_name, steps in SSP_GHG_SCENARIOS.items():
    cur_o, cur_c = last_o, last_c
    for yr, co2, ch4, n2o in steps:
        rf_c, rf_m, rf_n, rf_tot, co2e = calc_forcing_and_co2e(co2, ch4, n2o)
        target_o = w_o[0] + w_o[1] * cur_o + w_o[2] * rf_c + w_o[3] * (rf_m + rf_n)
        target_c = w_c[0] + w_c[1] * cur_c + w_c[2] * rf_c + w_c[3] * (rf_m + rf_n)
        cur_o += 0.25 * (target_o - cur_o)
        cur_c += 0.25 * (target_c - cur_c)

        proj_rows.append({
            "scenario": sc_name, "year": yr,
            "CO2_ppm": co2, "CH4_ppb": ch4, "N2O_ppb": n2o,
            "CO2e_ppm": round(co2e, 1), "RF_total_Wm2": round(rf_tot, 3),
            "pred_d18o": round(cur_o, 4), "pred_d13c": round(cur_c, 4),
        })
        print(f"{sc_name:18s} | {yr:<4d} | {co2:<5.0f} | {ch4:<5.0f} | {co2e:<5.0f} | {rf_tot:<8.2f} | {cur_o:+7.3f} | {cur_c:+7.3f}")

with open("results/multigas_ssp_projections.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=proj_rows[0].keys())
    w.writeheader()
    w.writerows(proj_rows)

print("\nSaqlandi: results/holocene_ghg_paleo_dataset.csv va results/multigas_ssp_projections.csv")
