with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_ack = code.find('<div class="ack-box">')
end_ack = code.find('  <div style="margin-top:18px; padding:14px 18px;"')

clean_ack = """<div class="ack-box">
    <div class="ack-head">
      <h4 data-t="ack_title">Ma’lumot Manbalari Tashkilotlari (Acknowledgments)</h4>
      <span data-t="ack_sub">Ochiq ilmiy ma’lumotlar uchun minnatdorchilik</span>
    </div>
    <div class="ack-grid">
      <a class="ack-card" href="https://www.ncei.noaa.gov/products/paleoclimatology" target="_blank" rel="noopener noreferrer">
        <svg width="34" height="34" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#0f4c81"/><path d="M5 20c5-7 13-7 26 0" stroke="#38bdf8" stroke-width="2.5" fill="none"/><path d="M7 24c6-5 15-5 22 0" stroke="#fff" stroke-width="2" fill="none"/></svg>
        <span class="ack-name">NOAA Paleoclimate</span>
      </a>
      <a class="ack-card" href="https://cds.climate.copernicus.eu/" target="_blank" rel="noopener noreferrer">
        <svg width="34" height="34" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#1e3a8a"/><circle cx="18" cy="18" r="8" stroke="#fbbf24" stroke-width="2.5" fill="none"/><circle cx="26" cy="11" r="3" fill="#38bdf8"/></svg>
        <span class="ack-name">Copernicus ERA5 / GloFAS</span>
      </a>
      <a class="ack-card" href="https://soilgrids.org/" target="_blank" rel="noopener noreferrer">
        <svg width="34" height="34" viewBox="0 0 36 36" fill="none"><rect x="4" y="6" width="28" height="7" rx="3" fill="#78350f"/><rect x="4" y="15" width="28" height="7" rx="3" fill="#b45309"/><rect x="4" y="24" width="28" height="6" rx="3" fill="#15803d"/></svg>
        <span class="ack-name">ISRIC SoilGrids</span>
      </a>
      <a class="ack-card" href="https://www.fao.org/" target="_blank" rel="noopener noreferrer">
        <svg width="34" height="34" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#0284c7"/><path d="M18 9v18M12 15l6-4 6 4M13 21l5 4 5-4" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <span class="ack-name">FAO EcoCrop</span>
      </a>
      <a class="ack-card" href="https://www.openstreetmap.org/" target="_blank" rel="noopener noreferrer">
        <svg width="34" height="34" viewBox="0 0 36 36" fill="none"><rect x="4" y="4" width="28" height="28" rx="7" fill="#ecfdf5" stroke="#10b981" stroke-width="2"/><path d="M10 26L16 12l5 8 5-10" stroke="#047857" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <span class="ack-name">OpenStreetMap</span>
      </a>
      <a class="ack-card" href="https://www.wikidata.org/" target="_blank" rel="noopener noreferrer">
        <svg width="34" height="34" viewBox="0 0 36 36" fill="none"><rect x="5" y="7" width="3" height="22" fill="#dc2626"/><rect x="10" y="7" width="1.5" height="22" fill="#16a34a"/><rect x="13.5" y="7" width="3.5" height="22" fill="#16a34a"/><rect x="19" y="7" width="1.5" height="22" fill="#2563eb"/><rect x="22.5" y="7" width="2.5" height="22" fill="#dc2626"/><rect x="27" y="7" width="4" height="22" fill="#16a34a"/></svg>
        <span class="ack-name">Wikidata</span>
      </a>
    </div>
  </div>

"""

if start_ack != -1 and end_ack != -1:
    code = code[:start_ack] + clean_ack + code[end_ack:]

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Barcha 6 ta tashkilot uchun lokal SVG logotiplar o'rnatildi!")
