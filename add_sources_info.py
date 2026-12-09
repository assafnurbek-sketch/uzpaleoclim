with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

sources_css = """
  .src-section { background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 26px 28px; margin-top: 22px; box-shadow: 0 2px 10px rgba(15,23,42,.04); }
  .src-section h3 { margin: 0 0 6px 0; font-size: 18px; color: #0f172a; }
  .src-section .sub { margin: 0 0 18px 0; font-size: 13.5px; color: #475569; }
  .src-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr)); gap: 14px; }
  .src-item { background: #f8fafc; border: 1px solid #e2e8f0; border-left: 4px solid #1d4ed8; border-radius: 10px; padding: 14px 16px; }
  .src-tag { display: inline-block; font-size: 11px; font-weight: 700; color: #1e40af; background: #dbeafe; padding: 2px 8px; border-radius: 6px; margin-bottom: 6px; }
  .src-item h5 { margin: 0 0 5px 0; font-size: 14px; color: #0f172a; }
  .src-item p { margin: 0; font-size: 12.5px; color: #475569; line-height: 1.5; }
"""

sources_html = """  <div class="src-section">
    <h3>Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)</h3>
    <p class="sub">Platformadagi barcha hisob-kitoblar xalqaro ochiq paleoiqlim arxivlari, sun’iy yo‘ldosh reanalizlari va geografik ma’lumotlar bazalariga asoslangan:</p>
    <div class="src-grid">
      <div class="src-item" style="border-left-color:#1d4ed8;">
        <span class="src-tag">Paleo-Proksi • NOAA NCEI</span>
        <h5>1. Markaziy Osiyo G‘or Speleotemlari (δ¹⁸O va δ¹³C)</h5>
        <p>Kesang va Tonnelnaya g‘orlari stalagmit izotop yozuvlari asosida so‘nggi ming yilliklardagi yog‘ingarchilik rejimi va g‘arbiy havo oqimlari namligini tiklaydi.</p>
      </div>
      <div class="src-item" style="border-left-color:#059669;">
        <span class="src-tag">Dendroxronologiya • ITRDB</span>
        <h5>2. Tyan-Shan va Pomir Daraxt Halqalari</h5>
        <p>Qadimgi archa va qoraqarag‘ay daraxtlarining yillik halqa kengligi master-xronologiyalari orqali vegetatsiya davri harorati va qurg‘oqchilik indekslarini aniqlaydi.</p>
      </div>
      <div class="src-item" style="border-left-color:#0284c7;">
        <span class="src-tag">Glatsiologiya • NOAA Ice Core</span>
        <h5>3. Guliya Muz O‘zagi (Guliya Ice Core)</h5>
        <p>Yuqori tog‘ muzliklaridagi kislorod izotoplari (δ¹⁸O) va aerozol qatlamlari yordamida uzoq davrli mintaqaviy sovish va isish bosqichlarini kalibrlaydi.</p>
      </div>
      <div class="src-item" style="border-left-color:#d97706;">
        <span class="src-tag">Astronomik &amp; Vulqon • Sigl et al.</span>
        <h5>4. Quyosh Radiatsiyasi (TSI) va Vulqon Aerozollari</h5>
        <p>Tarixiy yirik vulqon otilishlari (jumladan 536 CE «vulqon qishi») va quyosh faolligi sikllarining keskin harorat pasayishiga ta’sirini modellashtiradi.</p>
      </div>
      <div class="src-item" style="border-left-color:#7c3aed;">
        <span class="src-tag">Iqlim Bazasi • Copernicus ECMWF</span>
        <h5>5. ERA5-Land Kunlik va Oylik Reanaliz (1950–2024)</h5>
        <p>Har bir yodgorlik koordinatasi uchun zamonaviy bazaviy harorat (T<sub>min</sub>, T<sub>o‘rt</sub>, T<sub>max</sub>), shamol va yog‘ingarchilik etaloni sifatida xizmat qiladi.</p>
      </div>
      <div class="src-item" style="border-left-color:#0f766e;">
        <span class="src-tag">Tuproq &amp; Gidrologiya • ISRIC / GloFAS</span>
        <h5>6. SoilGrids 2.0 va GloFAS Daryo Oqimi API</h5>
        <p>ISRIC SoilGrids (250 m) orqali tuproq gumusi (SOC), loy/qum tarkibi va pH darajasini; GloFAS 3×3 tarmog‘i orqali Sirdaryo, Amudaryo, Zarafshon va Ohangaron oqimini baholaydi.</p>
      </div>
      <div class="src-item" style="border-left-color:#be123c;">
        <span class="src-tag">Agroekologiya &amp; GIS • FAO / OSM / Wikidata</span>
        <h5>7. FAO EcoCrop, OpenStreetMap va Wikidata</h5>
        <p>FAO EcoCrop chegaralari asosida arxeobotanik ekinlar (bug‘doy, arpa, tariq, paxta, uzum) mosligini hisoblaydi; OSM Overpass va Wikidata’dan O‘zbekiston yodgorliklari koordinatalarini yuklaydi.</p>
      </div>
    </div>
  </div>
</div>"""

if "src-section" not in code:
    code = code.replace("</style>", sources_css + "\n</style>")
    code = code.replace('    <div class="feat-card">\n      <h4>4. Ochiq Yodgorliklar Bazasi &amp; Qiyoslash</h4>\n      <p>OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.</p>\n    </div>\n  </div>\n</div>',
                        '    <div class="feat-card">\n      <h4>4. Ochiq Yodgorliklar Bazasi &amp; Qiyoslash</h4>\n      <p>OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.</p>\n    </div>\n  </div>\n' + sources_html)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Tanishuv sahifasiga barcha ochiq manbalar tavsifi qo'shildi!")
