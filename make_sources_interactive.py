with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_sv = code.find('<div id="sourcesView"')
end_sv = code.find('<div class="container" id="analysisView"')

new_sources_view = """<div id="sourcesView" style="display:none; max-width:1160px; margin:28px auto;">
  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <h1>Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)</h1>
      <p>Har bir manba kartochkasini bosing — batafsil ilmiy tavsif va rasmiy bazaga to‘g‘ridan-to‘g‘ri havola (Direct Link) ochiladi</p>
    </div>
    <div style="display:flex; gap:10px;">
      <button class="back-btn" onclick="showWelcome()">← Bosh sahifa</button>
      <button class="hero-btn" style="padding:8px 16px; font-size:13px;" onclick="openAnalysis()">Tahlil Platformasi →</button>
    </div>
  </div>

  <div class="card">
    <div class="src-grid" id="interactiveSrcGrid"></div>

    <div id="sourceDetailBox" style="display:none; margin-top:20px; background:#f8fafc; border:1px solid #cbd5e1; border-left:5px solid #1d4ed8; border-radius:12px; padding:20px 24px;">
      <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px; flex-wrap:wrap;">
        <div>
          <span id="sdTag" class="src-tag"></span>
          <h3 id="sdTitle" style="margin:4px 0 8px 0; font-size:18px; color:#0f172a;"></h3>
        </div>
        <button type="button" onclick="document.getElementById('sourceDetailBox').style.display='none'" style="width:auto; background:#e2e8f0; color:#334155; padding:6px 12px; font-size:12px;">Yopish ✕</button>
      </div>
      <p id="sdDesc" style="margin:0 0 12px 0; font-size:13.5px; color:#334155; line-height:1.6;"></p>
      <div style="background:#fff; border:1px solid #e2e8f0; border-radius:8px; padding:12px 14px; margin-bottom:14px; font-size:13px; color:#1e293b;">
        <b>UzPaleoClim tizimidagi vazifasi:</b> <span id="sdRole"></span>
      </div>
      <div id="sdLinks" style="display:flex; flex-wrap:wrap; gap:10px;"></div>
    </div>
  </div>
</div>

"""

if start_sv != -1 and end_sv != -1:
    code = code[:start_sv] + new_sources_view + code[end_sv:]

sources_data_js = """
const OPEN_SOURCES_DATA = [
  {
    id: "speleothem",
    color: "#1d4ed8",
    tag: "Paleo-Proksi • NOAA NCEI",
    title: "1. Markaziy Osiyo G‘or Speleotemlari (δ¹⁸O va δ¹³C)",
    short: "Kesang va Tonnelnaya g‘orlari stalagmit izotop yozuvlari asosida so‘nggi ming yilliklardagi yog‘ingarchilik rejimi va g‘arbiy havo oqimlari namligini tiklaydi.",
    desc: "Karst g‘orlaridagi stalagmitlarning kislorod (δ¹⁸O) va uglerod (δ¹³C) izotoplari yuqori xronologik (U-Th) aniqlikda mintaqadagi namgarchilik, bug‘lanish va g‘arbiy siklonlar (Westerlies) faolligini ko‘rsatadi. Kesang (Xitoy/Tyan-Shan) va Tonnelnaya (O‘zbekiston/Pomir-Oloy) g‘orlari Markaziy Osiyo uchun tayanch paleoiqlim arxividir.",
    role: "Yillik yog‘ingarchilik anomaliyalari (mm) va nam/qurg‘oqchil davrlar indeksini kalibrlashda asosiy proksi sifatida ishlatiladi.",
    links: [
      { label: "NOAA Paleoclimatology Speleothem Arxivi ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/speleothem" },
      { label: "Kesang Cave δ¹⁸O Dataset (Cheng et al.) ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/study/13163" }
    ]
  },
  {
    id: "treering",
    color: "#059669",
    tag: "Dendroxronologiya • ITRDB",
    title: "2. Tyan-Shan va Pomir Daraxt Halqalari",
    short: "Qadimgi archa va qoraqarag‘ay daraxtlarining yillik halqa kengligi master-xronologiyalari orqali vegetatsiya davri harorati va qurg‘oqchilik indekslarini aniqlaydi.",
    desc: "Xalqaro Daraxt Halqalari Ma’lumotlar Bazasi (ITRDB) tarkibidagi Tyan-Shan, Zarafshon va Pomir-Oloy tog‘ tizmalaridagi ko‘p asrlik archa (Juniperus) va Schrenk qoraqarag‘ayi xronologiyalari har bir kalendar yili uchun aniq harorat va namlik signalini saqlaydi.",
    role: "Yillik va yozgi (vegetatsiya davri) harorat tebranishlarini hamda qurg‘oqchilik yillarini 1 yillik aniqlikda rekonstruksiya qiladi.",
    links: [
      { label: "ITRDB / NOAA Tree-Ring Ma’lumotlar Bazasi ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring" },
      { label: "PAGES 2k Markaziy Osiyo Daraxt Xronologiyalari ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/" }
    ]
  },
  {
    id: "guliya",
    color: "#0284c7",
    tag: "Glatsiologiya • NOAA Ice Core",
    title: "3. Guliya Muz O‘zagi (Guliya Ice Core)",
    short: "Yuqori tog‘ muzliklaridagi kislorod izotoplari (δ¹⁸O) va aerozol qatlamlari yordamida uzoq davrli mintaqaviy sovish va isish bosqichlarini kalibrlaydi.",
    desc: "G‘arbiy Kunlun/Tibet platosidagi Guliya muzlik gumbazidan (6200 m balandlik) olingan muz o‘zagi kislorod izotoplari (δ¹⁸O), chang konsentratsiyasi va ion tarkibi orqali Markaziy Osiyo baland tog‘ atmosferasidagi termik o‘zgarishlarni qayd etadi.",
    role: "Uzoq davrli harorat trendlarini (Rim iliq davri, Kichik muzlik davri, O‘rta asrlar iqlim optimumi) me’yorlashtirish uchun xizmat qiladi.",
    links: [
      { label: "NOAA Ice Core Paleoclimatology Arxivi ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/ice-core" },
      { label: "NOAA/WDS Guliya arxivi — 2004-057 eski fayl yo‘li jonli tekshirilmagan", url: "https://www.ncei.noaa.gov/pub/data/paleo/icecore/trop/guliya/" }
    ]
  },
  {
    id: "solar_volc",
    color: "#d97706",
    tag: "Astronomik & Vulqon • Sigl et al.",
    title: "4. Quyosh Radiatsiyasi (TSI) va Vulqon Aerozollari",
    short: "Tarixiy yirik vulqon otilishlari (jumladan 536 CE «vulqon qishi») va quyosh faolligi sikllarining keskin harorat pasayishiga ta’sirini modellashtiradi.",
    desc: "Stratosferaga otilgan vulqon sulfat aerozollari (eVolv2k / Sigl et al.) va umumiy quyosh nurlanishi (TSI) rekonstruksiyalari global va mintaqaviy radiatsion balansni o‘zgartirib, bir necha yil davom etuvchi sovish va qurg‘oqchilikni keltirib chiqaradi.",
    role: "536–545 CE, 1257 CE kabi yirik vulqon otilishlari davridagi keskin harorat tushishini (±σ noaniqlik bilan) ML modeliga kiritadi.",
    links: [
      { label: "NOAA Solar Variability & TSI Arxivi ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/solar-variability" },
      { label: "eVolv2k Volcanic Forcing Dataset (Sigl et al.) ↗", url: "https://doi.pangaea.de/10.1594/PANGAEA.871249" }
    ]
  },
  {
    id: "era5",
    color: "#7c3aed",
    tag: "Iqlim Bazasi • Copernicus ECMWF",
    title: "5. ERA5-Land Kunlik va Oylik Reanaliz (1950–2024)",
    short: "Har bir yodgorlik koordinatasi uchun zamonaviy bazaviy harorat (T_min, T_o‘rt, T_max), shamol va yog‘ingarchilik etaloni sifatida xizmat qiladi.",
    desc: "Yevropa O‘rta Muddatli Ob-havo Prognozlari Markazi (ECMWF) tomonidan yaratilgan ERA5-Land (~9 km fazoviy aniqlik) yer yuzasi harorati, yog‘ingarchilik, namlik va shamol tezligining eng ishonchli global iqlim bazasidir.",
    role: "Open-Meteo ERA5-Land API orqali har bir O‘zbekiston yodgorligi uchun zamonaviy bazaviy (baseline) va 4 fasllik T_min / T_max etalonini beradi.",
    links: [
      { label: "Copernicus ERA5-Land Rasmiy Sahifasi ↗", url: "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land" },
      { label: "Open-Meteo Historical Weather (ERA5-Land) API ↗", url: "https://open-meteo.com/en/docs/historical-weather-api" }
    ]
  },
  {
    id: "soil_glofas",
    color: "#0f766e",
    tag: "Tuproq & Gidrologiya • ISRIC / GloFAS",
    title: "6. SoilGrids 2.0 va GloFAS Daryo Oqimi API",
    short: "ISRIC SoilGrids (250 m) orqali tuproq gumusi (SOC), loy/qum tarkibi va pH darajasini; GloFAS 3×3 tarmog‘i orqali Sirdaryo, Amudaryo, Zarafshon va Ohangaron oqimini baholaydi.",
    desc: "ISRIC SoilGrids 2.0 dunyo tuproqlarining 0–30 sm qatlamidagi organik uglerod (SOC), loy, qum va pH ko‘rsatkichlarini 250 m aniqlikda taqdim etadi. Copernicus GloFAS esa global daryo havzalari suv sarfini (m³/s) hisoblaydi.",
    role: "Self-Healing kesh algoritmi bilan tuproq bonitetini (0–100) va 3×3 katakcha qidiruvi orqali yodgorlik yaqinidagi daryo suv sarfini aniqlaydi.",
    links: [
      { label: "ISRIC SoilGrids 2.0 Web Portal ↗", url: "https://soilgrids.org/" },
      { label: "Copernicus GloFAS Global Flood Awareness ↗", url: "https://www.globalfloods.eu/" },
      { label: "Open-Meteo Flood (GloFAS) API ↗", url: "https://open-meteo.com/en/docs/flood-api" }
    ]
  },
  {
    id: "fao_osm",
    color: "#be123c",
    tag: "Agroekologiya & GIS • FAO / OSM / Wikidata",
    title: "7. FAO EcoCrop, OpenStreetMap va Wikidata",
    short: "FAO EcoCrop chegaralari asosida arxeobotanik ekinlar (bug‘doy, arpa, tariq, paxta, uzum) mosligini hisoblaydi; OSM Overpass va Wikidata’dan O‘zbekiston yodgorliklari koordinatalarini yuklaydi.",
    desc: "BMT Oziq-ovqat va Qishloq Xo‘jaligi Tashkiloti (FAO EcoCrop) har bir ekin turi uchun minimal, optimal va maksimal harorat hamda yog‘ingarchilik chegaralarini belgilaydi. OpenStreetMap va Wikidata esa ochiq geografik obyektlar bazasidir.",
    role: "Qadimgi ekinlar hosildorlik indeksini (0–100) hisoblaydi hamda O‘zbekistonning yuzlab arxeologik yodgorliklarini xarita va menyuga avtomatik yuklaydi.",
    links: [
      { label: "FAO EcoCrop Crop Ecological Database ↗", url: "https://gaez.fao.org/" },
      { label: "OpenStreetMap Overpass API ↗", url: "https://overpass-turbo.eu/" },
      { label: "Wikidata Query Service (SPARQL) ↗", url: "https://query.wikidata.org/" }
    ]
  }
];

function renderSourcesCards() {
  const grid = document.getElementById("interactiveSrcGrid");
  if (!grid) return;
  grid.innerHTML = OPEN_SOURCES_DATA.map((s, idx) => `
    <div class="src-item" onclick="showSourceDetail(${idx})" style="border-left-color:${s.color}; cursor:pointer; transition:transform .12s, box-shadow .12s;"
         onmouseover="this.style.transform='translateY(-2px)'; this.style.boxShadow='0 6px 16px rgba(15,23,42,.08)';"
         onmouseout="this.style.transform='none'; this.style.boxShadow='none';">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <span class="src-tag">${s.tag}</span>
        <span style="font-size:11.5px; color:#1d4ed8; font-weight:600;">Batafsil va Link →</span>
      </div>
      <h5>${s.title}</h5>
      <p>${s.short}</p>
    </div>
  `).join("");
}

function showSourceDetail(idx) {
  const s = OPEN_SOURCES_DATA[idx];
  if (!s) return;
  const box = document.getElementById("sourceDetailBox");
  box.style.display = "block";
  box.style.borderLeftColor = s.color;
  document.getElementById("sdTag").innerText = s.tag;
  document.getElementById("sdTitle").innerText = s.title;
  document.getElementById("sdDesc").innerText = s.desc;
  document.getElementById("sdRole").innerText = s.role;
  document.getElementById("sdLinks").innerHTML = s.links.map(l => `
    <a href="${l.url}" target="_blank" rel="noopener noreferrer"
       style="display:inline-flex; align-items:center; gap:6px; background:${s.color}; color:#fff; text-decoration:none; padding:9px 15px; border-radius:8px; font-size:13px; font-weight:600;">
      ${l.label}
    </a>
  `).join("");
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
"""

code = code.replace("function openSourcesView() {", sources_data_js + "\nfunction openSourcesView() {\n  renderSourcesCards();")

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Har bir manba kartochkasi bosiladigan va direct linkli qilindi!")
