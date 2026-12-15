import re

with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. Yuqori o'ng burchakka suzuvchi (floating) UZ / EN til almashtirgich tugmasini qo'shish
lang_bar = """<body>
<div style="position:fixed; top:14px; right:18px; z-index:9999; background:#0f172a; border:1px solid #334155; border-radius:20px; padding:4px; display:flex; gap:4px; box-shadow:0 4px 14px rgba(15,23,42,.25);">
  <button type="button" id="btnLangUz" onclick="setLang('uz')" style="width:auto; padding:5px 12px; border-radius:16px; font-size:12px; font-weight:700; background:#f59e0b; color:#0f172a;">UZ</button>
  <button type="button" id="btnLangEn" onclick="setLang('en')" style="width:auto; padding:5px 12px; border-radius:16px; font-size:12px; font-weight:700; background:transparent; color:#e2e8f0;">EN</button>
</div>
"""

code = code.replace("<body>\n", lang_bar, 1)

# 2. Ikki tilli lug'at (I18N) va tarjima dvigatelini qo'shish
i18n_script = """
let currentLang = localStorage.getItem("uzpaleoclim_lang") || "uz";

const UZ_TO_EN_EXACT = {
  "O‘quv-Amaliyot Loyihasi Eslatmasi:": "Educational & Research Practice Notice:",
  "O‘zbekiston Arxeologiyasi va Paleoiqlim Tadqiqotlari Uchun": "For Uzbekistan Archaeology & Paleoclimate Research",
  "UzPaleoClim — O‘zbekiston Yodgorliklari Uchun Paleoiqlim va Agroekologiya Platformasi": "UzPaleoClim — Paleoclimate & Agroecology Platform for Uzbekistan Sites",
  "Tahlil Platformasiga O‘tish →": "Launch Analysis Platform →",
  "Ochiq Ma’lumot Manbalari (7 ta) →": "Open Data Sources (7) →",
  "1. Multi-Proxy & Top-3 ML Ansambl": "1. Multi-Proxy & Top-3 ML Ensemble",
  "2. 4 Fasl Extremum Rekonstruksiyasi": "2. 4-Season Extremes Reconstruction",
  "3. Self-Healing Tuproq & Daryo Havzasi": "3. Self-Healing Soil & River Basin",
  "4. Ochiq Yodgorliklar Bazasi & Qiyoslash": "4. Open Sites Database & Multi-Site Comparison",
  "Komment va Izohlar (Ma’lumotlarni Boyitish Bo‘yicha Takliflar)": "Comments & Suggestions (Enriching Dataset & Methodology)",
  "O‘quv-Amaliyot Platformasi": "Educational Practice Platform",
  "Ismingiz / Lavozimingiz": "Your Name / Affiliation",
  "Mavzu / Yo‘nalish": "Topic / Category",
  "Komment / Izoh matni": "Comment / Suggestion Text",
  "Komment Qoldirish": "Post Comment",
  "Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)": "Open Scientific Data Sources Used in UzPaleoClim",
  "← Bosh sahifa": "← Home",
  "Tahlil Platformasi →": "Analysis Platform →",
  "← Barcha manbalarga qaytish": "← Back to All Sources",
  "Ilmiy Tavsif va Metodologiya": "Scientific Description & Methodology",
  "UZPALEOCLIM TIZIMIDAGI VAZIFASI VA QO‘LLANILISHI": "ROLE & APPLICATION IN UZPALEOCLIM",
  "Rasmiy Ilmiy Arxiv va To‘g‘ridan-to‘g‘ri Havolalar (Direct Links)": "Official Scientific Archives & Direct Links",
  "Yopish ✕": "Close ✕",
  "UzPaleoClim — Yagona Paleoiqlim, 4 Fasl va Agroekologiya Platformasi": "UzPaleoClim — Unified Paleoclimate, 4-Season & Agroecology Platform",
  "← Tanishuv sahifasi": "← Welcome Page",
  "O'zbekiston yodgorligi (Preset)": "Uzbekistan Archaeological Site (Preset)",
  "Joy nomi": "Site Name",
  "Kenglik (Lat °N)": "Latitude (Lat °N)",
  "Uzunlik (Lon °E)": "Longitude (Lon °E)",
  "Boshlanish (CE)": "Start Year (CE)",
  "Tugash (CE)": "End Year (CE)",
  "Qadam (yil)": "Step (years)",
  "Barchasini Hisoblash": "Run Full Analysis",
  "1. Havo T (°C) va Real his qilinadigan T (°C)": "1. Air Temp (°C) & Apparent Feels-Like Temp (°C)",
  "2. Yog'ingarchilik (mm) va Daryo oqimi (m³/s)": "2. Precipitation (mm) & River Discharge (m³/s)",
  "3. Fasllar: Yoz Max (°C) va Qish Min (°C)": "3. Seasons: Summer Max (°C) & Winter Min (°C)",
  "Top-3 ML Ansambl va Agroekologiya": "Top-3 ML Ensemble & Agroecology",
  "4 Fasl: T_min / T_o'rt / T_max": "4 Seasons: T_min / T_mean / T_max",
  "Ikkala jadvalni birga ko'rish": "View Both Tables Together",
  "Yil (CE)": "Year (CE)",
  "Ansambl T (±σ)": "Ensemble T (±σ)",
  "Real his qil. T": "Feels-Like T",
  "Yog'in (mm)": "Precip (mm)",
  "Daryo Q": "River Q",
  "Eng mos ekin": "Best Crop",
  "Qish (Min / O'rt / Max)": "Winter (Min / Mean / Max)",
  "Bahor (Min / O'rt / Max)": "Spring (Min / Mean / Max)",
  "Yoz (Min / O'rt / Max)": "Summer (Min / Mean / Max)",
  "Kuz (Min / O'rt / Max)": "Autumn (Min / Mean / Max)",
  "Vohalararo Qiyosiy Tahlil (Barcha yodgorliklar ro'yxati va barcha aspektlar bo'yicha)": "Cross-Oasis Comparative Analysis (All Sites & All Climate/Agro Aspects)",
  "Yodgorlikni tanlang (To'liq ro'yxat)": "Select Archaeological Site (Full List)",
  "+ Ro'yxatga qo'shish": "+ Add to List",
  "Tanlanganlarni Solishtirish": "Compare Selected Sites",
  "1-Grafik aspekti:": "Chart 1 Metric:",
  "2-Grafik aspekti:": "Chart 2 Metric:",
  "Yodgorlik": "Site",
  "Tuproq boniteti": "Soil Quality Score",
  "O'rtacha Havo T": "Mean Air T",
  "His qilinadigan T": "Feels-Like T",
  "Qish (Min / O'rt)": "Winter (Min / Mean)",
  "Bahor O'rt": "Spring Mean",
  "Yoz (O'rt / Max)": "Summer (Mean / Max)",
  "Kuz O'rt": "Autumn Mean",
  "Yillik Yog'in": "Annual Precip",
  "Daryo Oqimi": "River Discharge",
  "Dominant Ekin": "Dominant Crop",
  "Ma’lumotlarni Boyitish Bo‘yicha Takliflar va Izohlar": "Suggestions & Comments for Enriching Data",
  "O‘quv-Amaliyot Hamkorligi": "Academic Practice Collaboration",
  "Taklif yo‘nalishi": "Suggestion Category",
  "Taklif yoki izoh matni": "Suggestion or Comment Text",
  "Taklifni Saqlash": "Save Suggestion"
};

const EN_TO_UZ_EXACT = Object.fromEntries(Object.entries(UZ_TO_EN_EXACT).map(([k, v]) => [v, k]));

const OPEN_SOURCES_EN = [
  {
    title: "1. Central Asian Cave Speleothems (δ¹⁸O & δ¹³C)",
    short: "Reconstructs multi-millennial precipitation regimes and Westerlies moisture dynamics from Kesang and Tonnelnaya cave stalagmite isotope records.",
    desc: "Oxygen (δ¹⁸O) and carbon (δ¹³C) isotope profiles from U-Th dated stalagmites capture long-term hydroclimate variability, moisture balance, and Westerlies storm-track intensity across Central Asia.",
    role: "Calibrates annual precipitation anomalies (mm) and wet/dry multi-decadal phases.",
    links: [
      { label: "NOAA Paleoclimatology Speleothem Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/speleothem" },
      { label: "Kesang Cave δ¹⁸O Dataset (Cheng et al.) ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/study/13163" }
    ]
  },
  {
    title: "2. Tien Shan & Pamir Tree-Ring Chronologies",
    short: "Determines growing-season temperatures and drought indices using ancient juniper and spruce master ring-width chronologies.",
    desc: "International Tree-Ring Data Bank (ITRDB) master chronologies from ancient Juniperus and Schrenk spruce stands in the Tien Shan and Pamir-Alay ranges preserve annual-resolution thermal and drought signals.",
    role: "Reconstructs annual and warm-season temperature fluctuations and severe drought years at 1-year resolution.",
    links: [
      { label: "ITRDB / NOAA Tree-Ring Database ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring" },
      { label: "PAGES 2k Central Asia Proxy Portal ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/" }
    ]
  },
  {
    title: "3. Guliya Ice Core (Western Kunlun / Tibet)",
    short: "Calibrates long-term regional cooling and warming epochs via high-altitude glacial δ¹⁸O isotopes and dust layers.",
    desc: "Extracted at 6,200 m elevation on the Guliya ice cap, this ice core provides high-altitude atmospheric δ¹⁸O and aerosol records reflecting broad Central Asian thermal regimes.",
    role: "Normalizes centennial-scale thermal trends (Roman Warm Period, Late Antique Little Ice Age, Medieval Climate Anomaly).",
    links: [
      { label: "NOAA Ice Core Paleoclimatology Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/ice-core" },
      { label: "NOAA/WDS Guliya archive directory — 2004-057 legacy file path not live-verified", url: "https://www.ncei.noaa.gov/pub/data/paleo/icecore/trop/guliya/" }
    ]
  },
  {
    title: "4. Total Solar Irradiance (TSI) & Volcanic Aerosols",
    short: "Models abrupt cooling triggered by major historical eruptions (including the 536 CE volcanic winter) and solar activity cycles.",
    desc: "Stratospheric volcanic sulfate aerosol forcing (eVolv2k / Sigl et al.) and solar irradiance reconstructions quantify radiative perturbations causing sudden multi-year cooling and harvest stress.",
    role: "Injects volcanic cooling spikes (e.g., 536–545 CE, 1257 CE) with ±σ uncertainty into the ML ensemble.",
    links: [
      { label: "NOAA Solar Variability & TSI Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/solar-variability" },
      { label: "eVolv2k Volcanic Forcing Dataset (Sigl et al.) ↗", url: "https://doi.pangaea.de/10.1594/PANGAEA.871249" }
    ]
  },
  {
    title: "5. ERA5-Land Daily & Monthly Reanalysis (1950–2024)",
    short: "Provides modern baseline temperature (T_min, T_mean, T_max), wind, and precipitation calibration for each site coordinate.",
    desc: "Produced by ECMWF Copernicus Climate Change Service at ~9 km spatial resolution, ERA5-Land offers consistent hourly/daily land-surface climate variables.",
    role: "Supplies site-specific modern climatology baselines and 4-season T_min / T_max extremes via Open-Meteo API.",
    links: [
      { label: "Copernicus ERA5-Land Official Dataset ↗", url: "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land" },
      { label: "Open-Meteo Historical Weather (ERA5-Land) API ↗", url: "https://open-meteo.com/en/docs/historical-weather-api" }
    ]
  },
  {
    title: "6. ISRIC SoilGrids 2.0 & Copernicus GloFAS River API",
    short: "Evaluates soil organic carbon (SOC), clay/sand texture, and pH at 250 m resolution alongside 3×3 snapped river discharge (m³/s).",
    desc: "ISRIC SoilGrids 2.0 maps global soil properties at 0–30 cm depth, while Copernicus GloFAS simulates river basin discharge across Syr Darya, Amu Darya, Zarafshan, and Ohangaron.",
    role: "Computes self-healing soil fertility scores (0–100) and snaps to the nearest river channel across a 3×3 grid.",
    links: [
      { label: "ISRIC SoilGrids 2.0 Web Portal ↗", url: "https://soilgrids.org/" },
      { label: "Copernicus GloFAS Flood Awareness ↗", url: "https://www.globalfloods.eu/" },
      { label: "Open-Meteo Flood (GloFAS) API ↗", url: "https://open-meteo.com/en/docs/flood-api" }
    ]
  },
  {
    title: "7. FAO EcoCrop, OpenStreetMap & Wikidata",
    short: "Calculates archaeobotanical crop suitability (wheat, barley, millet, cotton, grape) and loads Uzbekistan archaeological site coordinates.",
    desc: "FAO EcoCrop defines thermal and rainfall thresholds for ancient crops, while OpenStreetMap Overpass and Wikidata SPARQL provide open geospatial inventories of Uzbekistan's archaeological heritage.",
    role: "Scores crop suitability (0–100) and populates searchable presets and QGIS GeoJSON layers.",
    links: [
      { label: "FAO EcoCrop Crop Ecological Database ↗", url: "https://gaez.fao.org/" },
      { label: "OpenStreetMap Overpass API ↗", url: "https://overpass-turbo.eu/" },
      { label: "Wikidata Query Service (SPARQL) ↗", url: "https://query.wikidata.org/" }
    ]
  }
];

function applyDomTranslations(lang) {
  const dict = lang === "en" ? UZ_TO_EN_EXACT : EN_TO_UZ_EXACT;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
  let node;
  while ((node = walker.nextNode())) {
    const raw = node.nodeValue;
    const trimmed = raw.trim();
    if (trimmed && dict[trimmed]) {
      node.nodeValue = raw.replace(trimmed, dict[trimmed]);
    }
  }
  const phMapUzEn = {
    "Ismingizni kiriting...": "Enter your name...",
    "Kommentingizni shu yerga yozing...": "Write your comment or suggestion here...",
    "Masalan: Tadqiqotchi / Talaba": "e.g., Researcher / Student",
    "Ma’lumotlarni boyitish bo‘yicha fikr va takliflaringizni shu yerga yozing...": "Write your suggestions to enrich the dataset here..."
  };
  const phMapEnUz = Object.fromEntries(Object.entries(phMapUzEn).map(([k, v]) => [v, k]));
  const phDict = lang === "en" ? phMapUzEn : phMapEnUz;
  document.querySelectorAll("input, textarea").forEach(el => {
    if (el.placeholder && phDict[el.placeholder]) el.placeholder = phDict[el.placeholder];
  });
}

function getActiveSourcesData() {
  if (currentLang === "en") {
    return OPEN_SOURCES_DATA.map((item, i) => ({ ...item, ...OPEN_SOURCES_EN[i] }));
  }
  return OPEN_SOURCES_DATA;
}

function setLang(lang) {
  currentLang = lang;
  localStorage.setItem("uzpaleoclim_lang", lang);
  document.getElementById("btnLangUz").style.background = lang === "uz" ? "#f59e0b" : "transparent";
  document.getElementById("btnLangUz").style.color = lang === "uz" ? "#0f172a" : "#e2e8f0";
  document.getElementById("btnLangEn").style.background = lang === "en" ? "#f59e0b" : "transparent";
  document.getElementById("btnLangEn").style.color = lang === "en" ? "#0f172a" : "#e2e8f0";
  applyDomTranslations(lang);
  if (typeof renderSourcesCards === "function") renderSourcesCards();
}
"""

code = code.replace("const OPEN_SOURCES_DATA = [", i18n_script + "\nconst OPEN_SOURCES_DATA = [")
code = code.replace("OPEN_SOURCES_DATA.map((s, idx) =>", "getActiveSourcesData().map((s, idx) =>")
code = code.replace("const s = OPEN_SOURCES_DATA[idx];", "const s = getActiveSourcesData()[idx];")
code = code.replace("window.addEventListener(\"DOMContentLoaded\", () => { loadFeedback(); });",
                    "window.addEventListener(\"DOMContentLoaded\", () => { loadFeedback(); setLang(currentLang); });")

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: UzPaleoClim veb-platformasi ikki tilli (UZ / EN) qilindi!")
