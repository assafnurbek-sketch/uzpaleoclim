with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

ack_css = """
  .ack-box { margin-top: 20px; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 18px 22px; box-shadow: 0 2px 8px rgba(15,23,42,.04); }
  .ack-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
  .ack-head h4 { margin: 0; font-size: 15px; color: #0f172a; }
  .ack-head span { font-size: 12px; color: #64748b; }
  .ack-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; align-items: stretch; }
  .ack-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px 10px; text-align: center; text-decoration: none; color: #0f172a; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; transition: transform .12s, box-shadow .12s, border-color .12s; }
  .ack-card:hover { transform: translateY(-2px); box-shadow: 0 5px 14px rgba(15,23,42,.07); border-color: #93c5fd; }
  .ack-card img { height: 28px; max-width: 110px; object-fit: contain; }
  .ack-badge { font-size: 11.5px; font-weight: 700; padding: 4px 10px; border-radius: 8px; background: #e0f2fe; color: #0369a1; }
  .ack-name { font-size: 11.5px; font-weight: 600; color: #334155; }
"""

ack_html = """  <div class="ack-box">
    <div class="ack-head">
      <h4 data-t="ack_title">Ma’lumot Manbalari Tashkilotlari (Acknowledgments)</h4>
      <span data-t="ack_sub">Ochiq ilmiy ma’lumotlar uchun minnatdorchilik</span>
    </div>
    <div class="ack-grid">
      <a class="ack-card" href="https://www.ncei.noaa.gov/products/paleoclimatology" target="_blank" rel="noopener noreferrer">
        <img src="https://www.noaa.gov/sites/default/files/styles/scale_crop_70x70/public/2021-04/NOAA_logo_0.png" alt="NOAA" onerror="this.style.display='none'; this.nextElementSibling.style.display='inline-block';">
        <span class="ack-badge" style="display:none;">NOAA NCEI</span>
        <span class="ack-name">NOAA Paleoclimate</span>
      </a>
      <a class="ack-card" href="https://cds.climate.copernicus.eu/" target="_blank" rel="noopener noreferrer">
        <img src="https://climate.copernicus.eu/themes/custom/cdstools/logo.svg" alt="Copernicus" onerror="this.style.display='none'; this.nextElementSibling.style.display='inline-block';">
        <span class="ack-badge" style="display:none; background:#ede9fe; color:#5b21b6;">Copernicus</span>
        <span class="ack-name">Copernicus ERA5 / GloFAS</span>
      </a>
      <a class="ack-card" href="https://soilgrids.org/" target="_blank" rel="noopener noreferrer">
        <img src="https://www.isric.org/sites/default/files/isric_logo.png" alt="ISRIC" onerror="this.style.display='none'; this.nextElementSibling.style.display='inline-block';">
        <span class="ack-badge" style="display:none; background:#dcfce7; color:#166534;">ISRIC</span>
        <span class="ack-name">ISRIC SoilGrids</span>
      </a>
      <a class="ack-card" href="https://www.fao.org/" target="_blank" rel="noopener noreferrer">
        <img src="https://www.fao.org/images/fao-logo/fao-logo-blue-3lines-en.svg" alt="FAO" onerror="this.style.display='none'; this.nextElementSibling.style.display='inline-block';">
        <span class="ack-badge" style="display:none; background:#fef3c7; color:#92400e;">FAO</span>
        <span class="ack-name">FAO EcoCrop</span>
      </a>
      <a class="ack-card" href="https://www.openstreetmap.org/" target="_blank" rel="noopener noreferrer">
        <img src="https://www.openstreetmap.org/assets/osm_logo-87815e38c2648788652797e02958b92e.png" alt="OSM" onerror="this.style.display='none'; this.nextElementSibling.style.display='inline-block';">
        <span class="ack-badge" style="display:none; background:#fce7f3; color:#9d174d;">OSM</span>
        <span class="ack-name">OpenStreetMap</span>
      </a>
      <a class="ack-card" href="https://www.wikidata.org/" target="_blank" rel="noopener noreferrer">
        <img src="https://upload.wikimedia.org/wikipedia/commons/f/ff/Wikidata-logo.svg" alt="Wikidata" onerror="this.style.display='none'; this.nextElementSibling.style.display='inline-block';">
        <span class="ack-badge" style="display:none; background:#e0e7ff; color:#3730a3;">Wikidata</span>
        <span class="ack-name">Wikidata</span>
      </a>
    </div>
  </div>"""

if ".ack-box" not in code:
    code = code.replace("</style>", ack_css + "\n</style>")

footer_marker = """  <div style="margin-top:18px; padding:14px 18px; background:#fff; border:1px solid #e2e8f0; border-radius:12px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:12.5px; color:#475569;">"""
if footer_marker in code and "ack-box" not in code:
    code = code.replace(footer_marker, ack_html + "\n\n" + footer_marker)

code = code.replace(
    'auth_note: "UzPaleoClim • Ochiq Ilmiy va O‘quv-Amaliyot Platformasi"',
    'auth_note: "UzPaleoClim • Ochiq Ilmiy va O‘quv-Amaliyot Platformasi",\n    ack_title: "Ma’lumot Manbalari Tashkilotlari (Acknowledgments)",\n    ack_sub: "Ochiq ilmiy ma’lumotlar uchun minnatdorchilik"'
)
code = code.replace(
    'auth_note: "UzPaleoClim • Open-Source Research & Educational Practice"',
    'auth_note: "UzPaleoClim • Open-Source Research & Educational Practice",\n    ack_title: "Data Provider Organizations (Acknowledgments)",\n    ack_sub: "Gratitude for open scientific datasets"'
)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Tashkilotlar logotiplari / Acknowledgments qismi qo'shildi!")
