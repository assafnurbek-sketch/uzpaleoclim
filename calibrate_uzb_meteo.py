import csv
import json
import math
import os
import urllib.request

from uzpac.science.formula_policy import require_scientific_formula_use

require_scientific_formula_use(["CAL-004", "ISO-001", "ISO-002"])

METEO_CSV = "data/uzb_meteo_1950_2025.csv"

# 1. 1950-2025 O'zbekiston harorat va yog'ingarchilik ma'lumotlarini olish (Open-Meteo ERA5)
def ensure_meteo_data():
    if os.path.exists(METEO_CSV):
        print(f"Mavjud meteo-fayl o'qilmoqda: {METEO_CSV}")
        return
    print("Open-Meteo ERA5 arxividan 1950–2025 O'zbekiston meteo-ma'lumotlari yuklanmoqda...")
    url = (
        "https://archive-api.open-meteo.com/v1/archive?"
        "latitude=41.30&longitude=69.25&start_date=1950-01-01&end_date=2025-12-31"
        "&daily=temperature_2m_mean,precipitation_sum&timezone=Asia%2FTashkent"
    )
    req = urllib.request.urlopen(url, timeout=45)
    data = json.loads(req.read().decode("utf-8"))
    dates = data["daily"]["time"]
    temps = data["daily"]["temperature_2m_mean"]
    precs = data["daily"]["precipitation_sum"]

    by_year = {}
    for d, t, p in zip(dates, temps, precs):
        yr = int(d[:4])
        if yr not in by_year:
            by_year[yr] = {"t_sum": 0.0, "t_cnt": 0, "p_sum": 0.0}
        if t is not None:
            by_year[yr]["t_sum"] += float(t)
            by_year[yr]["t_cnt"] += 1
        if p is not None:
            by_year[yr]["p_sum"] += float(p)

    os.makedirs("data", exist_ok=True)
    with open(METEO_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["year", "temp_mean_C", "precip_mm"])
        w.writeheader()
        for yr in sorted(by_year.keys()):
            cnt = by_year[yr]["t_cnt"]
            if cnt > 300:
                w.writerow({
                    "year": yr,
                    "temp_mean_C": round(by_year[yr]["t_sum"] / cnt, 3),
                    "precip_mm": round(by_year[yr]["p_sum"], 1),
                })
    print(f"Saqlandi: {METEO_CSV} ({len(by_year)} yil)")

ensure_meteo_data()

# 2. Meteo-ma'lumotlarni o'qish va 1951-1980 bazaviy iqlim normasini hisoblash
meteo = []
with open(METEO_CSV, "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        meteo.append({
            "year": int(r["year"]),
            "temp": float(r["temp_mean_C"]),
            "precip": float(r["precip_mm"]),
        })

base_slice = [m for m in meteo if 1951 <= m["year"] <= 1980]
base_temp = sum(m["temp"] for m in base_slice) / len(base_slice)
base_precip = sum(m["precip"] for m in base_slice) / len(base_slice)
recent_slice = [m for m in meteo if 2015 <= m["year"] <= 2025]
recent_temp = sum(m["temp"] for m in recent_slice) / len(recent_slice)
recent_precip = sum(m["precip"] for m in recent_slice) / len(recent_slice)

# 3. 1950-2025 instrumental harorat va CO2e o'rtasidagi sezgirlik (OLS regressiya)
# Tarixiy CO2e tayanchlari (1950-2025)
CO2E_1950_2025 = [
    (1950, 338.0), (1960, 352.0), (1970, 372.0), (1980, 398.0),
    (1990, 425.0), (2000, 448.0), (2010, 476.0), (2020, 508.0), (2025, 526.0)
]
def interp_co2e_yr(yr):
    for i in range(len(CO2E_1950_2025) - 1):
        y1, c1 = CO2E_1950_2025[i]
        y2, c2 = CO2E_1950_2025[i + 1]
        if y1 <= yr <= y2:
            return c1 + ((yr - y1) / (y2 - y1)) * (c2 - c1)
    return 526.0

xs_rf, ys_t, ys_p = [], [], []
for m in meteo:
    rf = 5.35 * math.log(interp_co2e_yr(m["year"]) / 280.0)
    xs_rf.append(rf)
    ys_t.append(m["temp"] - base_temp)
    ys_p.append(m["precip"] - base_precip)

def ols_slope(x_list, y_list):
    xm = sum(x_list) / len(x_list)
    ym = sum(y_list) / len(y_list)
    num = sum((x - xm) * (y - ym) for x, y in zip(x_list, y_list))
    den = sum((x - xm) ** 2 for x in x_list) or 1.0
    return num / den

# Zamonaviy instrumental sezgirlik: dT / dRF (°C per W/m^2) va dP / dRF (mm per W/m^2)
beta_T_rf = ols_slope(xs_rf, ys_t)
beta_P_rf = ols_slope(xs_rf, ys_p)

# Paleoiqlim sezgirligi: dd18O / dRF (permil per W/m^2)
paleo_rows = []
with open("results/holocene_ghg_paleo_dataset.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        paleo_rows.append((float(r["RF_total_Wm2"]), float(r["d18o_anom"])))

beta_d18o_rf = ols_slope([p[0] for p in paleo_rows], [p[1] for p in paleo_rows])

# Kalibrlangan o'tkazish koeffitsiyentlari (d18O -> °C va mm)
# Instrumental va paleoiqlim qiyaliklarining birgalikdagi kalibratsiyasi
k_temp_per_d18o = round(beta_T_rf / max(abs(beta_d18o_rf), 0.15), 3)
k_prec_per_d18o = round(beta_P_rf / max(abs(beta_d18o_rf), 0.15), 2)

print("=" * 94)
print(f"O'zbekiston bazaviy iqlim normasi (1951–1980): T = {base_temp:.2f} °C | Yog'ingarchilik = {base_precip:.1f} mm/yil")
print(f"So'nggi o'n yillik (2015–2025):               T = {recent_temp:.2f} °C ({recent_temp-base_temp:+.2f} °C) | Yog'ingarchilik = {recent_precip:.1f} mm/yil")
print(f"Kalibrlangan d18O koeffitsiyentlari:          1‰ d18O = {k_temp_per_d18o:+.2f} °C | {k_prec_per_d18o:+.1f} mm/yil")
print("=" * 94)

# 4. 2050-2100 SSP prognozlarini aniq °C va mm/yil birliklariga o'girish
proj_in = []
with open("results/uzb_paleo_ghg_integrated_2100.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        proj_in.append(r)

# Boshlang'ich (2024) d18O qiymati
with open("regional_holocene_d18o.csv", "r", encoding="utf-8") as f:
    d18o_now = [float(r["proxy_val"]) for r in csv.DictReader(f)][-1]

cal_rows = []
print("{:<18s} | {:<4s} | {:<7s} | {:<13s} | {:<14s} | {:<11s} | {:<10s}".format("Ssenariy", "Yil", "d18O", "dT vs 1951-80", "Prognoz T (°C)", "Yog'in (mm)", "Yog'in (%)"))
print("-" * 94)

for r in proj_in:
    d18o_pred = float(r["pred_d18o"])
    rf_tot = float(r["RF_total_Wm2"])
    # Paleo-koeffitsiyent va bevosita RF instrumental komponenti uyg'unligi
    dt_vs_base = round((recent_temp - base_temp) + (d18o_pred - d18o_now) * k_temp_per_d18o + 0.35 * beta_T_rf * (rf_tot - 3.45), 2)
    abs_temp = round(base_temp + dt_vs_base, 2)

    dp_mm = round((recent_precip - base_precip) + (d18o_pred - d18o_now) * k_prec_per_d18o, 1)
    abs_precip = round(base_precip + dp_mm, 1)
    dp_pct = round((dp_mm / base_precip) * 100.0, 1)

    out_r = {
        "scenario": r["scenario"],
        "year": r["year"],
        "CO2e_ppm": r["CO2e_ppm"],
        "pred_d18o": d18o_pred,
        "delta_T_vs_1951_1980_C": dt_vs_base,
        "projected_mean_T_C": abs_temp,
        "projected_precip_mm": abs_precip,
        "precip_change_pct": dp_pct,
        "est_uzb_ghg_MtCO2e": r["est_uzb_consensus_ghg_MtCO2e"],
    }
    cal_rows.append(out_r)
    print(f"{out_r['scenario']:18s} | {out_r['year']:4s} | {d18o_pred:+7.3f} | {dt_vs_base:+10.2f} °C | {abs_temp:11.2f} °C | {abs_precip:8.1f} mm | {dp_pct:+9.1f}%")

with open("results/uzb_calibrated_temp_precip_2100.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cal_rows[0].keys())
    w.writeheader()
    w.writerows(cal_rows)

print("\nSaqlandi: results/uzb_calibrated_temp_precip_2100.csv")
