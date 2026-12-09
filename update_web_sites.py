import json
import os

if not os.path.exists("data/uzb_archaeological_sites.json"):
    print("XATO: data/uzb_archaeological_sites.json topilmadi. Avval python3 fetch_uzb_archaeology.py ni ishga tushiring.")
    raise SystemExit(1)

with open("data/uzb_archaeological_sites.json", "r", encoding="utf-8") as f:
    sites = json.load(f)

presets_dict = {}
options_html = []
for idx, s in enumerate(sites):
    key = f"site_{idx}"
    presets_dict[key] = {"name": s["name"], "lat": s["lat"], "lon": s["lon"]}
    options_html.append(f'<option value="{key}">{s["name"]} ({s["lat"]}°N, {s["lon"]}°E)</option>')
options_html.append('<option value="custom">-- Ixtiyoriy koordinata --</option>')

with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_sel = code.find('<select id="preset"')
end_sel = code.find('</select>', start_sel) + len('</select>')
new_sel = '<select id="preset" onchange="applyPreset()">\n          ' + '\n          '.join(options_html) + '\n        </select>'
code = code[:start_sel] + new_sel + code[end_sel:]

code = code.replace("json.dumps(UZB_PRESETS)", json.dumps(json.dumps(presets_dict, ensure_ascii=False)))

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)

print(f"Web-Dashboard menyusiga {len(sites)} ta yodgorlik muvaffaqiyatli ulandi!")
