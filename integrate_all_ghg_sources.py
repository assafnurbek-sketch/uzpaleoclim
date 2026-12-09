import csv
import zipfile
import xml.etree.ElementTree as ET

# 1. OWID (1990-2025) O'zbekiston va Markaziy Osiyo
COUNTRIES = {"Uzbekistan", "Kazakhstan", "Kyrgyzstan", "Tajikistan", "Turkmenistan"}
owid_uzb = {}
ca_totals = {}

with open("data/owid-co2-data.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        c = r.get("country", "")
        if c not in COUNTRIES:
            continue
        yr = int(r["year"])
        if yr < 1990:
            continue
        ghg = float(r["total_ghg"]) if r.get("total_ghg") not in ("", "NA", None) else None
        co2 = float(r["co2"]) if r.get("co2") not in ("", "NA", None) else None
        ch4 = float(r["methane"]) if r.get("methane") not in ("", "NA", None) else None
        n2o = float(r["nitrous_oxide"]) if r.get("nitrous_oxide") not in ("", "NA", None) else None

        if yr not in ca_totals:
            ca_totals[yr] = 0.0
        if ghg is not None:
            ca_totals[yr] += ghg

        if c == "Uzbekistan":
            owid_uzb[yr] = {"ghg": ghg, "co2": co2, "ch4": ch4, "n2o": n2o}

# 2. PRIMAP-hist (Guetschow et al. 2026) - UZB, HISTTP (yoki HISTCR), KYOTOGHG (AR6GWP100), M.0.EL
primap_uzb = {}
with open("data/primap_hist_2026.csv", "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    year_cols = [col for col in reader.fieldnames if col.isdigit() and int(col) >= 1990]
    for r in reader:
        area = r.get("area (ISO3)", r.get("area", ""))
        if area != "UZB":
            continue
        scen = r.get("scenario (PRIMAP-hist)", r.get("scenario", ""))
        entity = r.get("entity", "")
        cat = r.get("category (IPCC2006_PRIMAP)", r.get("category", ""))
        if "KYOTOGHG" in entity and cat == "M.0.EL" and scen in ("HISTTP", "HISTCR"):
            # Gigagram (Gg CO2e) -> Megaton (Mt CO2e) uchun / 1000
            if not primap_uzb or scen == "HISTTP":
                for yc in year_cols:
                    val = r.get(yc, "")
                    if val not in ("", "NA", None):
                        primap_uzb[int(yc)] = round(float(val) / 1000.0, 3)

# 3. EDGAR_2025_GHG_booklet_2025.xlsx (kutubxonasiz XML o'quvchi)
edgar_uzb = {}
ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
with zipfile.ZipFile("data/EDGAR_2025_GHG_booklet_2025.xlsx") as z:
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        ss_root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in ss_root.findall("m:si", ns):
            shared.append("".join(t.text or "" for t in si.findall(".//m:t", ns)))

    wb_root = ET.fromstring(z.read("xl/workbook.xml"))
    sheets = wb_root.findall(".//m:sheet", ns)
    target_idx = 1
    for idx, sh in enumerate(sheets, 1):
        name = sh.attrib.get("name", "")
        if "GHG_totals" in name or "totals_by_country" in name:
            target_idx = idx
            break

    sh_root = ET.fromstring(z.read(f"xl/worksheets/sheet{target_idx}.xml"))
    headers = {}
    for row in sh_root.findall(".//m:sheetData/m:row", ns):
        vals = {}
        for c in row.findall("m:c", ns):
            ref = "".join(ch for ch in c.attrib["r"] if ch.isalpha())
            t_attr = c.attrib.get("t", "")
            v_el = c.find("m:v", ns)
            if v_el is None or v_el.text is None:
                continue
            vals[ref] = shared[int(v_el.text)] if t_attr == "s" else v_el.text

        if any(str(v).strip() == "UZB" for v in vals.values()):
            for col_ref, v in vals.items():
                yr_str = headers.get(col_ref, "")
                if yr_str.isdigit() and int(yr_str) >= 1990:
                    try:
                        edgar_uzb[int(yr_str)] = round(float(v), 3)
                    except ValueError:
                        pass
        elif any(str(v).strip() in ("1990", "2000", "2020") for v in vals.values()):
            headers = {k: str(v).strip().split(".")[0] for k, v in vals.items()}

# 4. Uchala manbani yagona konsensus jadvalga jamlash
all_years = sorted(set(owid_uzb.keys()) | set(primap_uzb.keys()) | set(edgar_uzb.keys()))
consensus_rows = []

for yr in all_years:
    o = owid_uzb.get(yr, {})
    o_ghg = o.get("ghg")
    p_ghg = primap_uzb.get(yr)
    e_ghg = edgar_uzb.get(yr)
    avail = [v for v in (o_ghg, p_ghg, e_ghg) if v is not None]
    mean_ghg = round(sum(avail) / len(avail), 3) if avail else ""

    consensus_rows.append({
        "year": yr,
        "owid_ghg_MtCO2e": round(o_ghg, 3) if o_ghg is not None else "",
        "primap_ghg_MtCO2e": p_ghg if p_ghg is not None else "",
        "edgar_ghg_MtCO2e": e_ghg if e_ghg is not None else "",
        "consensus_uzb_ghg_MtCO2e": mean_ghg,
        "uzb_co2_Mt": round(o["co2"], 3) if o.get("co2") is not None else "",
        "uzb_ch4_MtCO2e": round(o["ch4"], 3) if o.get("ch4") is not None else "",
        "uzb_n2o_MtCO2e": round(o["n2o"], 3) if o.get("n2o") is not None else "",
        "ca_total_ghg_MtCO2e": round(ca_totals[yr], 3) if ca_totals.get(yr) else "",
    })

out_consensus = "results/uzb_consensus_ghg_1990_2025.csv"
with open(out_consensus, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=consensus_rows[0].keys())
    w.writeheader()
    w.writerows(consensus_rows)

# 5. Paleoiqlim + SSP 2100 jadvalini konsensus GHG bilan yangilash
valid_cons = [r for r in consensus_rows if r["consensus_uzb_ghg_MtCO2e"] != ""]
latest_yr = valid_cons[-1]["year"]
latest_uz = float(valid_cons[-1]["consensus_uzb_ghg_MtCO2e"])
valid_ca = [r for r in consensus_rows if r["ca_total_ghg_MtCO2e"] != ""]
latest_ca = float(valid_ca[-1]["ca_total_ghg_MtCO2e"])

ssp_scale = {"SSP1-2.6 (Past)": 0.72, "SSP2-4.5 (O'rta)": 1.18, "SSP5-8.5 (Yuqori)": 1.85}
final_rows = []
with open("results/multigas_ssp_projections.csv", "r", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        sc = r["scenario"]
        yr = int(r["year"])
        frac = (yr - latest_yr) / (2100 - latest_yr)
        mult = 1.0 + (ssp_scale[sc] - 1.0) * frac
        row_out = dict(r)
        row_out["base_year"] = latest_yr
        row_out["est_uzb_consensus_ghg_MtCO2e"] = round(latest_uz * mult, 1)
        row_out["est_ca_ghg_MtCO2e"] = round(latest_ca * mult, 1)
        final_rows.append(row_out)

with open("results/uzb_paleo_ghg_integrated_2100.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=final_rows[0].keys())
    w.writeheader()
    w.writerows(final_rows)

print(f"Saqlandi: {out_consensus}")
print(f"Manbalar qamrovi -> OWID: {len(owid_uzb)} yil | PRIMAP-hist: {len(primap_uzb)} yil | EDGAR: {len(edgar_uzb)} yil")
print(f"Oxirgi to'liq yil ({latest_yr}) O'zbekiston konsensus GHG: {latest_uz} MtCO2e")
print("-" * 96)
print(f"{'Yil':4s} | {'OWID':9s} | {'PRIMAP':9s} | {'EDGAR':9s} | {'Konsensus':10s} | {'CO2':8s} | {'CH4':8s} | {'N2O':7s}")
print("-" * 96)
for r in consensus_rows[-6:]:
    print(f"{r['year']:<4d} | {str(r['owid_ghg_MtCO2e']):9s} | {str(r['primap_ghg_MtCO2e']):9s} | {str(r['edgar_ghg_MtCO2e']):9s} | {str(r['consensus_uzb_ghg_MtCO2e']):10s} | {str(r['uzb_co2_Mt']):8s} | {str(r['uzb_ch4_MtCO2e']):8s} | {str(r['uzb_n2o_MtCO2e']):7s}")
