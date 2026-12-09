with open("multi_proxy_paleo_engine.py", "r", encoding="utf-8") as f:
    code = f.read()

helper = '''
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
'''

code = code.replace("def run_multiproxy(", helper + "\ndef run_multiproxy(")
code = code.replace(
    "    k_prec = round(-32.0 * (base_p / 594.1), 2)",
    "    k_prec = round(-32.0 * (base_p / 594.1), 2)\n    tr_map = load_treering_master()"
)

old_calc = """        air_t = round(base_t + dv * 0.78 + dt_volc + dt_solar, 2)
        feels_t = round(base_app + dv * 0.88 + dt_volc * 1.15 + dt_solar, 2)
        precip = round(max(base_p + dv * k_prec - 40.0 * (volc_aod - 0.02), 20.0), 1)"""

new_calc = """        tr_z = get_treering_bin(tr_map, y, bin_step)
        # Daraxt halqasi (694-2006 CE) mavjud bo'lsa, namlik va yozgi o'sish signalini kuchaytiradi
        tr_t_adj = (0.28 * tr_z) if tr_z is not None else 0.0
        tr_p_adj = (22.0 * tr_z * (base_p / 594.1)) if tr_z is not None else 0.0

        air_t = round(base_t + dv * 0.78 + dt_volc + dt_solar + tr_t_adj, 2)
        feels_t = round(base_app + dv * 0.88 + dt_volc * 1.15 + dt_solar + tr_t_adj * 1.1, 2)
        precip = round(max(base_p + dv * k_prec - 40.0 * (volc_aod - 0.02) + tr_p_adj, 20.0), 1)"""

code = code.replace(old_calc, new_calc)
code = code.replace(
    '"multi_d18o": composite_d18o, "multi_d13c": composite_d13c,',
    '"multi_d18o": composite_d18o, "multi_d13c": composite_d13c, "treering_Z": tr_z if tr_z is not None else "N/A",'
)

with open("multi_proxy_paleo_engine.py", "w", encoding="utf-8") as f:
    f.write(code)
print("multi_proxy_paleo_engine.py daraxt halqalari (694-2006 CE) bilan boyitildi!")
