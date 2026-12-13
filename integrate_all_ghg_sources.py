import csv
import zipfile
import xml.etree.ElementTree as ET

def main():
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
            unit = (r.get("unit") or "").lower()
            # Convert only a documented Gg CO2-equivalent aggregate to Mt CO2e.
            # Gas-mass rows (CH4, N2O, CO2) are not interchangeable with CO2e.
            if ("KYOTOGHG" in entity and cat == "M.0.EL"
                    and scen in ("HISTTP", "HISTCR")
                    and "gigagram" in unit and "co2" in unit):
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
    
    # 4. Preserve source-specific series; no unsupported cross-inventory mean.
    all_years = sorted(set(owid_uzb.keys()) | set(primap_uzb.keys()) | set(edgar_uzb.keys()))
    comparison_rows = []
    for yr in all_years:
        o = owid_uzb.get(yr, {})
        comparison_rows.append({
            "year": yr,
            "owid_total_ghg_native": o.get("ghg") if o.get("ghg") is not None else "",
            "owid_co2_native": o.get("co2") if o.get("co2") is not None else "",
            "owid_methane_native": o.get("ch4") if o.get("ch4") is not None else "",
            "owid_nitrous_oxide_native": o.get("n2o") if o.get("n2o") is not None else "",
            "primap_kyotoghg_MtCO2e": primap_uzb.get(yr, ""),
            "edgar_total_raw_unverified_unit": edgar_uzb.get(yr, ""),
            "owid_central_asia_sum_native": ca_totals.get(yr, ""),
            "comparability_status": "NOT_HARMONIZED",
            "consensus_value": "",
        })
    
    import os
    os.makedirs("results", exist_ok=True)
    out_comparison = "results/uzb_ghg_source_comparison_1990_2025.csv"
    with open(out_comparison, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=comparison_rows[0].keys())
        w.writeheader()
        w.writerows(comparison_rows)
    
    # SSP projections are intentionally not calculated: the repository does not
    # provide a validated scenario-to-country downscaling method, common baseline,
    # sector mapping, or compatible GWP/unit metadata for the inventories.
    print(f"Saved source-separated comparison: {out_comparison}")
    print(f"Coverage -> OWID: {len(owid_uzb)} years | PRIMAP verified aggregate: {len(primap_uzb)} years | EDGAR raw: {len(edgar_uzb)} years")
    print("No inventory consensus or SSP extrapolation was produced: harmonization inputs are insufficient.")
    
    

if __name__ == "__main__":
    main()
