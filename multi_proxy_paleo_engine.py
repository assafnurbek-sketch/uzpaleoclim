import csv
import json
import math
import os
import sys
import urllib.request
from collections import defaultdict

from provenance_runtime import ProvenanceRun
from uzpac.science.formula_policy import require_scientific_formula_use

from uzpac.science.shared_proxy_methods import (
    PROXY_SITES as PROXIES,
    LEGACY_FORCING_PROFILE as NATURAL_FORCING_EVENTS,
    compute_proxy_weights as compute_weights,
    haversine_km,
    interpolate_forcing,
    interpolate_proxy as interp_val,
    require_proxy_value,
    block_unverified_forcing,
)


def interp_natural_forcing(year):
    return interpolate_forcing(year, NATURAL_FORCING_EVENTS)
def load_cave_group(sources, step_yr):
    bins = defaultdict(list)
    for fn, scale in sources:
        s_rows = []
        with open(fn, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                age_bp = float(r["age_bp"]) * scale
                if age_bp <= 11700.0:
                    s_rows.append((age_bp, float(r["proxy_val"])))
        mean_v = sum(v for _, v in s_rows) / len(s_rows)
        for age_bp, val in s_rows:
            ce = 1950 - age_bp
            b = int(round(ce / step_yr) * step_yr)
            bins[b].append(val - mean_v)
    return {b: sum(v) / len(v) for b, v in sorted(bins.items())}


def get_era5_base(lat, lon):
    cache_file = f"data/era5_feels_{lat:.2f}_{lon:.2f}.csv"
    if not os.path.exists(cache_file):
        os.makedirs("data", exist_ok=True)
        url = (
            f"https://archive-api.open-meteo.com/v1/archive?"
            f"latitude={lat}&longitude={lon}&start_date=1950-01-01&end_date=2025-12-31"
            f"&daily=temperature_2m_mean,apparent_temperature_mean,precipitation_sum&timezone=auto"
        )
        req = _uzpaleo_offline_urlopen(url, timeout=45)
        d = json.loads(req.read().decode("utf-8"))["daily"]
        by_y = defaultdict(lambda: {"t": 0.0, "app": 0.0, "p": 0.0, "c": 0})
        for dt_s, t, app, p in zip(d["time"], d["temperature_2m_mean"], d["apparent_temperature_mean"], d["precipitation_sum"]):
            yr = int(dt_s[:4])
            if t is not None and app is not None:
                by_y[yr]["t"] += float(t)
                by_y[yr]["app"] += float(app)
                by_y[yr]["c"] += 1
            if p is not None:
                by_y[yr]["p"] += float(p)
        with open(cache_file, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["year", "temp_C", "feels_like_C", "precip_mm"])
            w.writeheader()
            for yr in sorted(by_y.keys()):
                if by_y[yr]["c"] > 300:
                    w.writerow({
                        "year": yr,
                        "temp_C": round(by_y[yr]["t"] / by_y[yr]["c"], 3),
                        "feels_like_C": round(by_y[yr]["app"] / by_y[yr]["c"], 3),
                        "precip_mm": round(by_y[yr]["p"], 1),
                    })
    rows = []
    with open(cache_file, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((int(r["year"]), float(r["temp_C"]), float(r["feels_like_C"]), float(r["precip_mm"])))
    b = [r for r in rows if 1951 <= r[0] <= 1980]
    return (
        round(sum(r[1] for r in b) / len(b), 2),
        round(sum(r[2] for r in b) / len(b), 2),
        round(sum(r[3] for r in b) / len(b), 1),
    )


def load_treering_master():
    tr_map = {}
    path = "data/kyrg_treering_master.csv"
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                tr_map[int(r["year_CE"])] = float(r["treering_z"])
    return tr_map

def get_treering_bin(tr_map, y, step_yr):
    if not tr_map:
        return None
    half = max(1, step_yr // 2)
    vals = [tr_map[yr] for yr in range(y - half, y + half + 1) if yr in tr_map]
    return round(sum(vals) / len(vals), 3) if vals else None


def load_treering_master():
    tr_map = {}
    path = "data/kyrg_treering_master.csv"
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                tr_map[int(r["year_CE"])] = float(r["treering_z"])
    return tr_map

def get_treering_bin(tr_map, y, step_yr):
    if not tr_map:
        return None
    half = max(1, step_yr // 2)
    vals = [tr_map[yr] for yr in range(y - half, y + half + 1) if yr in tr_map]
    return round(sum(vals) / len(vals), 3) if vals else None

def run_multiproxy(lat, lon, start_ce, end_ce, bin_step, label):
    require_scientific_formula_use(["ISO-001", "ISO-002", "ISO-003", "ISO-004", "ISO-005", "ISO-006", "TR-001", "TR-002", "FOR-001", "TREE-004"])
    provenance = ProvenanceRun(
        site_name=label, latitude=lat, longitude=lon,
        start_year=start_ce, end_year=end_ce,
    )
    safe_label = "".join(ch if ch.isalnum() else "_" for ch in label).strip("_") or "site"
    block_unverified_forcing(
        provenance,
        "LEGACY_NATURAL_FORCING_TABLE",
        f"results/PROVENANCE_BLOCKED_MULTIPROXY_{safe_label}_{start_ce}_{end_ce}_CE.json",
        note=(
            "The embedded volcanic/solar forcing table has UNKNOWN provenance, "
            "no verified primary citation, calibration or uncertainty. It is "
            "disabled until its source and calibration are established."
        ),
    )
    proxy_files = [
        "clean_ks06a.csv", "clean_ks08.csv", "clean_ton1.csv", "clean_ton2.csv",
        "clean_d13c_ks06a.csv", "clean_d13c_ks08.csv",
        "clean_d13c_ton1.csv", "clean_d13c_ton2.csv",
    ]
    for path in proxy_files:
        if os.path.isfile(path):
            provenance.record_source(
                path, provenance_class="PROXY", source_kind="local_proxy_csv",
                file_path=path, units="proxy_val (source-specific)",
                note="Raw units and chronology require source-specific verification.",
            )
        else:
            provenance.record_missing(path, reason="Required local proxy file is absent.")
    tree_path = "data/kyrg_treering_master.csv"
    if os.path.isfile(tree_path):
        provenance.record_source(
            "KYRGYZ_TREE_RINGS", provenance_class="PROXY",
            source_kind="local_proxy_csv", file_path=tree_path,
            units="treering_z",
        )
    else:
        provenance.record_missing("KYRGYZ_TREE_RINGS", reason=f"Missing file: {tree_path}")
    w_ks, w_ton, w_iss = compute_weights(lat, lon)
    base_t, base_app, base_p = get_era5_base(lat, lon)

    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], bin_step)
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], bin_step)
    ks_c  = load_cave_group([("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0)], bin_step)
    ton_c = load_cave_group([("clean_d13c_ton1.csv", 1.0), ("clean_d13c_ton2.csv", 1.0)], bin_step)

    ks_ok, ton_ok = sorted(ks_o.keys()), sorted(ton_o.keys())
    ks_ck, ton_ck = sorted(ks_c.keys()), sorted(ton_c.keys())

    # Ko'l proksisi (Issiqko'l signali Kesang + Tonnel'naya va d13C uyg'unligidan shakllantiriladi)
    ref_o = (w_ks + 0.5 * w_iss) * interp_val(ks_o, ks_ok, 1950) + (w_ton + 0.5 * w_iss) * interp_val(ton_o, ton_ok, 1950)
    k_prec = round(-32.0 * (base_p / 594.1), 2)
    tr_map = load_treering_master()
    tr_map = load_treering_master()

    records = []
    for y in range(start_ce, end_ce + 1, bin_step):
        vo_ks = interp_val(ks_o, ks_ok, y)
        vo_ton = interp_val(ton_o, ton_ok, y)
        vc_ks = interp_val(ks_c, ks_ck, y)
        vc_ton = interp_val(ton_c, ton_ck, y)

        # Ko'l suv balansi proksisi: d18O va d13C kombinatsiyasi
        lake_proxy = 0.6 * vo_ks + 0.4 * vo_ton - 0.15 * vc_ks
        composite_d18o = round(w_ks * vo_ks + w_ton * vo_ton + w_iss * lake_proxy, 4)
        composite_d13c = round((w_ks + 0.5 * w_iss) * vc_ks + (w_ton + 0.5 * w_iss) * vc_ton, 4)

        volc_aod, solar_tsi = interp_natural_forcing(y)
        provenance.record_interpolation(
            "LEGACY_NATURAL_FORCING_TABLE",
            method="linear interpolation of embedded unverified table",
            target_year=y, bounds=None,
            provenance_class="UNKNOWN",
            note="Interpolation bounds are not yet represented by the legacy engine.",
        )

        # Fizik tuzatish: kuchli vulqon (AOD) haroratni pasaytiradi, quyosh TSI esa isitadi
        dv = composite_d18o - ref_o
        dt_volc = -1.65 * (volc_aod - 0.02)
        dt_solar = 0.45 * (solar_tsi - 0.20)

        tr_z = require_proxy_value(get_treering_bin(tr_map, y, bin_step), "KYRGYZ_TREE_RINGS", y)
        # Daraxt halqasi (694-2006 CE) mavjud bo'lsa, namlik va yozgi o'sish signalini kuchaytiradi
        tr_t_adj = 0.28 * tr_z
        tr_p_adj = 22.0 * tr_z * (base_p / 594.1)

        air_t = round(base_t + dv * 0.78 + dt_volc + dt_solar + tr_t_adj, 2)
        feels_t = round(base_app + dv * 0.88 + dt_volc * 1.15 + dt_solar + tr_t_adj * 1.1, 2)
        precip = round(max(base_p + dv * k_prec - 40.0 * (volc_aod - 0.02) + tr_p_adj, 20.0), 1)

        if volc_aod >= 0.10:
            event_tag = "Vulqon sovishi / Ekstremal"
        elif composite_d18o > 0.35:
            event_tag = "Qurg'oqchil faza"
        elif composite_d18o < -0.25:
            event_tag = "Namgarchilik fazasi"
        else:
            event_tag = "Barqaror iqlim"

        records.append({
            "site": label, "year_CE": y,
            "multi_d18o": composite_d18o, "multi_d13c": composite_d13c, "treering_Z": tr_z if tr_z is not None else "N/A", "treering_Z": tr_z if tr_z is not None else "N/A",
            "volc_AOD": volc_aod, "solar_TSI": solar_tsi,
            "air_T_C": air_t, "feels_like_C": feels_t,
            "precip_mm": precip, "event_tag": event_tag
        })

    print("\n" + "=" * 110)
    print(f"KO'P PROKSILI PALEOIQLIM TAHLILI: {label} ({lat}°N, {lon}°E) | {start_ce}–{end_ce} CE")
    print(f"Vaznlar: Kesang={w_ks} | Tonnel'naya={w_ton} | Ko'l proksi={w_iss} | Bazaviy T={base_t}°C, His={base_app}°C")
    print("-" * 110)
    print("{:<6s} | {:<7s} | {:<7s} | {:<10s} | {:<10s} | {:<8s} | {:<10s} | {:<8s} | {}".format("Yil", "d18O", "d13C", "Vulqon AOD", "Quyosh TSI", "Havo T", "His qil. T", "Yog'in", "Hodisa"))
    print("-" * 110)
    for r in records:
        print(
            f"{r['year_CE']:<6d} | {r['multi_d18o']:+7.3f} | {r['multi_d13c']:+7.3f} | {r['volc_AOD']:10.3f} | "
            f"{r['solar_TSI']:+10.2f} | {r['air_T_C']:6.2f}°C | {r['feels_like_C']:8.2f}°C | {r['precip_mm']:5.1f} mm | {r['event_tag']}"
        )

    os.makedirs("results", exist_ok=True)
    safe = "".join(ch if ch.isalnum() else "_" for ch in label).strip("_") or "site"
    out_csv = f"results/multiproxy_{safe}_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)
    provenance.record(
        "output", dataset_id="MULTIPROXY_RESULT_CSV",
        provenance_class="DERIVED", source_kind="local_file",
        file_path=out_csv, status="written",
        method="legacy multi-proxy reconstruction engine",
        units="mixed; see CSV column definitions",
    )
    audit_path = f"results/PROVENANCE_MULTIPROXY_{safe}_{start_ce}_{end_ce}_CE.json"
    provenance.write_json(audit_path)
    print(f"Saqlandi: {out_csv} va provenance: {audit_path}")

def _uzpaleo_offline_urlopen(url, *args, **kwargs):
    """Fetch live upstream data only; never synthesize scientific observations."""
    kwargs.pop("context", None)
    return urllib.request.urlopen(url, *args, **kwargs)

if __name__ == "__main__":
    if len(sys.argv) >= 5:
        run_multiproxy(float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]),
                       int(sys.argv[5]) if len(sys.argv) >= 6 else 10,
                       sys.argv[6] if len(sys.argv) >= 7 else "Nuqta")
    else:
        run_multiproxy(39.75, 68.78, 300, 600, 20, "Chilhujra_IV_VI_asr")

