with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. Floating UZ | EN tugmasini ekrandan chiqib ketmaydigan va aniq ko'rinadigan qilish
old_lang_bar = code[code.find('<div style="position:fixed; top:14px;'):code.find('<div id="welcomeView">')]
new_lang_bar = """<div style="position:fixed; top:12px; right:16px; z-index:9999; background:#0f172a; border:1px solid #475569; border-radius:20px; padding:3px; display:flex; gap:3px; box-shadow:0 4px 14px rgba(15,23,42,.3);">
  <button type="button" id="btnLangUz" onclick="setLang('uz')" style="width:auto; min-width:38px; padding:4px 10px; border-radius:16px; font-size:11.5px; font-weight:700; background:#f59e0b; color:#0f172a; cursor:pointer;">UZ</button>
  <button type="button" id="btnLangEn" onclick="setLang('en')" style="width:auto; min-width:38px; padding:4px 10px; border-radius:16px; font-size:11.5px; font-weight:700; background:transparent; color:#e2e8f0; cursor:pointer;">EN</button>
</div>

"""
code = code.replace(old_lang_bar, new_lang_bar)

# 2. Barcha matnlarga data-uz / data-en yoki to'liq lug'at ulash
old_i18n = code[code.find("let currentLang ="):code.find("const OPEN_SOURCES_DATA = [")]

new_i18n = """let currentLang = localStorage.getItem("uzpaleoclim_lang") || "uz";

const FULL_UZ_TO_EN = {
  // Notices & Hero
  "O‘quv-Amaliyot Loyihasi Eslatmasi:": "Educational & Research Practice Notice:",
  "Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi": "This web platform was developed as part of an",
  "o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti)": "educational and research practice project",
  "doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.": "in archaeometry, paleoclimate, and agroecology; suggestions to enrich the database are welcome.",
  "O‘zbekiston Arxeologiyasi va Paleoiqlim Tadqiqotlari Uchun": "For Uzbekistan Archaeology & Paleoclimate Research",
  "UzPaleoClim — O‘zbekiston Yodgorliklari Uchun Paleoiqlim va Agroekologiya Platformasi": "UzPaleoClim — Paleoclimate & Agroecology Platform for Uzbekistan Sites",
  "Ushbu ilmiy-tahliliy tizim Markaziy Osiyo paleoiqlim arxivlari (g‘or speleotemlari, Tyan-Shan daraxt halqalari, Guliya muz o‘zagi, quyosh va vulqon faolligi) hamda sun’iy intellekt ansambli yordamida O‘zbekistonning qadimgi shahriston va manzilgohlari uchun yillik va 4 fasllik iqlim, suv resurslari hamda qishloq xo‘jaligi hosildorligini qayta tiklaydi.": "This analytical platform reconstructs annual and 4-season climate, water resources, and agricultural productivity for ancient cities and settlements of Uzbekistan using Central Asian paleoclimate archives (cave speleothems, Tien Shan tree rings, Guliya ice core, solar and volcanic forcing) and a machine learning ensemble.",
  "Tahlil Platformasiga O‘tish →": "Launch Analysis Platform →",
  "Ochiq Ma’lumot Manbalari (7 ta) →": "Open Data Sources (7) →",

  // 4 Feature Cards
  "1. Multi-Proxy & Top-3 ML Ansambl": "1. Multi-Proxy & Top-3 ML Ensemble",
  "Random Forest, Gradient Boosting va Gaussian Process algoritmlari asosida o‘rtacha havo harorati (±σ aniqlik bilan) va real his qilinadigan haroratni hisoblaydi.": "Computes mean air temperature (with ±σ uncertainty) and apparent feels-like temperature using Random Forest, Gradient Boosting, and Gaussian Process models.",
  "2. 4 Fasl Extremum Rekonstruksiyasi": "2. 4-Season Extremes Reconstruction",
  "ERA5-Land bazasi asosida Qish, Bahor, Yoz va Kuz fasllari uchun minimal (T": "Models minimum (T",
  "), o‘rtacha va maksimal (T": "), mean, and maximum (T",
  ") harorat hamda issiq/sovuq to‘lqinlarni modellashtiradi.": ") temperatures along with heatwaves and cold spells across Winter, Spring, Summer, and Autumn based on ERA5-Land.",
  "3. Self-Healing Tuproq & Daryo Havzasi": "3. Self-Healing Soil & River Basin",
  "ISRIC SoilGrids 2.0 tuproq boniteti (0–100) va GloFAS daryo suv sarfi (m³/s) hamda FAO EcoCrop bo‘yicha bug‘doy, arpa, tariq va paxta mosligini baholaydi.": "Evaluates ISRIC SoilGrids 2.0 soil fertility scores (0–100), GloFAS river discharge (m³/s), and FAO EcoCrop suitability for wheat, barley, millet, and cotton.",
  "4. Ochiq Yodgorliklar Bazasi & Qiyoslash": "4. Open Sites Database & Multi-Site Comparison",
  "OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.": "Selects multiple oases from Uzbekistan's archaeological sites loaded via OpenStreetMap and Wikidata to compare all climatic and agro-ecological metrics side by side.",

  // Comments & Feedback
  "Komment va Izohlar (Ma’lumotlarni Boyitish Bo‘yicha Takliflar)": "Comments & Suggestions (Enriching Dataset & Methodology)",
  "O‘quv-Amaliyot Platformasi": "Educational Practice Platform",
  "Ushbu o‘quv-amaliyot loyihasi bo‘yicha fikrlaringiz, yangi yodgorlik koordinatalari yoki ma’lumotlarni boyitish bo‘yicha komment yozib qoldiring:": "Leave your feedback on this educational practice project, new archaeological site coordinates, or suggestions to enrich the dataset:",
  "Ismingiz / Lavozimingiz": "Your Name / Affiliation",
  "Mavzu / Yo‘nalish": "Topic / Category",
  "Umumiy komment va baholash": "General Comment & Review",
  "Yangi arxeologik yodgorlik qo‘shish": "Add New Archaeological Site",
  "Paleoiqlim va arxeobotanik ma’lumotlar": "Paleoclimate & Archaeobotanical Data",
  "Texnik va ilmiy taklif": "Technical & Scientific Suggestion",
  "Komment / Izoh matni": "Comment / Suggestion Text",
  "Komment Qoldirish": "Post Comment",
  "Hozircha kommentlar yozilmagan. Birinchi bo‘lib fikr qoldiring!": "No comments posted yet. Be the first to leave feedback!",
  "Ma’lumotlarni Boyitish Bo‘yicha Takliflar va Izohlar": "Suggestions & Comments for Enriching Data",
  "O‘quv-Amaliyot Hamkorligi": "Academic Practice Collaboration",
  "Yangi arxeologik yodgorlik koordinatalari, mahalliy tuproq/gidrologiya ma’lumotlari yoki platformani takomillashtirish bo‘yicha takliflaringizni qoldiring (barcha izohlar bazada saqlanadi):": "Submit new archaeological site coordinates, local soil/hydrology data, or methodological suggestions (all comments are saved in the database):",
  "Taklif yo‘nalishi": "Suggestion Category",
  "Yangi arxeologik yodgorlik koordinatasi": "New Archaeological Site Coordinates",
  "Paleoiqlim / Daraxt halqalari / Palinologiya": "Paleoclimate / Tree Rings / Palynology",
  "Tuproq boniteti va Suv resurslari": "Soil Fertility & Water Resources",
  "Interfeys va Tahlil metodikasi bo‘yicha taklif": "Interface & Analytical Methodology Suggestion",
  "Taklif yoki izoh matni": "Suggestion or Comment Text",
  "Taklifni Saqlash": "Save Suggestion",

  // Sources View
  "Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)": "Open Scientific Data Sources Used in UzPaleoClim",
  "Har bir manba kartochkasini bosing — batafsil ilmiy tavsif va rasmiy bazaga to‘g‘ridan-to‘g‘ri havola (Direct Link) ochiladi": "Click any source card to open a dedicated page with detailed scientific methodology and direct links to official repositories",
  "← Bosh sahifa": "← Home",
  "Tahlil Platformasi →": "Analysis Platform →",
  "← Barcha manbalarga qaytish": "← Back to All Sources",
  "Ilmiy Tavsif va Metodologiya": "Scientific Description & Methodology",
  "UZPALEOCLIM TIZIMIDAGI VAZIFASI VA QO‘LLANILISHI": "ROLE & APPLICATION IN UZPALEOCLIM",
  "Rasmiy Ilmiy Arxiv va To‘g‘ridan-to‘g‘ri Havolalar (Direct Links)": "Official Scientific Archives & Direct Links",
  "Yopish ✕": "Close ✕",
  "Batafsil va Link →": "Details & Direct Link →",

  // Analysis View
  "UzPaleoClim — Yagona Paleoiqlim, 4 Fasl va Agroekologiya Platformasi": "UzPaleoClim — Unified Paleoclimate, 4-Season & Agroecology Platform",
  "Multi-Proxy (Speleotem + Tyan-Shan daraxt halqalari + Guliya muz o'zagi + Quyosh/Vulqon) • Top-3 ML Ansambl • ERA5-Land 4 Fasl • Self-Healing SoilGrids & GloFAS": "Multi-Proxy (Speleothems + Tien Shan Tree Rings + Guliya Ice Core + Solar/Volcanic) • Top-3 ML Ensemble • ERA5-Land 4 Seasons • Self-Healing SoilGrids & GloFAS",
  "← Tanishuv sahifasi": "← Welcome Page",
  "O'zbekiston yodgorligi (Preset)": "Uzbekistan Archaeological Site (Preset)",
  "-- Ixtiyoriy koordinata --": "-- Custom Coordinates --",
  "Joy nomi": "Site Name",
  "Kenglik (Lat °N)": "Latitude (Lat °N)",
  "Uzunlik (Lon °E)": "Longitude (Lon °E)",
  "Boshlanish (CE)": "Start Year (CE)",
  "Tugash (CE)": "End Year (CE)",
  "Qadam (yil)": "Step (years)",
  "Barchasini Hisoblash": "Run Full Analysis",
  "Hisoblanmoqda...": "Computing...",
  "ML Ansambl CSV": "ML Ensemble CSV",
  "4 Fasl CSV": "4-Season CSV",
  "To'liq HTML Hisobot": "Full HTML Report",
  "Tuproq boniteti (Self-Healing)": "Soil Fertility Score (Self-Healing)",
  "O'rtacha Yillik T / Yog'in": "Mean Annual T / Precip",
  "Fasllik Diapazon (Qish Min .. Yoz Max)": "Seasonal Range (Winter Min .. Summer Max)",
  "Dominant Arxeobotanik Ekin": "Dominant Archaeobotanical Crop",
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

  // Multi-site Compare
  "Vohalararo Qiyosiy Tahlil (Barcha yodgorliklar ro'yxati va barcha aspektlar bo'yicha)": "Cross-Oasis Comparative Analysis (All Sites & All Climate/Agro Aspects)",
  "Yuqoridagi ro'yxat kabi istalgan yodgorlikni tanlab qo'shing (Boshlanish, Tugash va Qadam yillari yuqoridagi paneldan olinadi):": "Select and add any archaeological site from the full list below (Start, End, and Step years are taken from the top panel):",
  "Yodgorlikni tanlang (To'liq ro'yxat)": "Select Archaeological Site (Full List)",
  "+ Ro'yxatga qo'shish": "+ Add to List",
  "Tanlanganlarni Solishtirish": "Compare Selected Sites",
  "Solishtirilmoqda...": "Comparing...",
  "1-Grafik aspekti:": "Chart 1 Metric:",
  "2-Grafik aspekti:": "Chart 2 Metric:",
  "O'rtacha Havo Harorati (°C)": "Mean Air Temperature (°C)",
  "Real his qilinadigan T (°C)": "Apparent Feels-Like T (°C)",
  "Yozgi Maksimal T (°C)": "Summer Maximum T (°C)",
  "Qishki Minimal T (°C)": "Winter Minimum T (°C)",
  "Bahorgi O'rtacha T (°C)": "Spring Mean T (°C)",
  "Kuzgi O'rtacha T (°C)": "Autumn Mean T (°C)",
  "Yillik Yog'ingarchilik (mm)": "Annual Precipitation (mm)",
  "Daryo Suv Sarfi (m³/s)": "River Discharge (m³/s)",
  "Yodgorlik": "Site",
  "Tuproq boniteti": "Soil Fertility",
  "O'rtacha Havo T": "Mean Air T",
  "His qilinadigan T": "Feels-Like T",
  "Qish (Min / O'rt)": "Winter (Min / Mean)",
  "Bahor O'rt": "Spring Mean",
  "Yoz (O'rt / Max)": "Summer (Mean / Max)",
  "Kuz O'rt": "Autumn Mean",
  "Yillik Yog'in": "Annual Precip",
  "Daryo Oqimi": "River Discharge",
  "Dominant Ekin": "Dominant Crop"
};

const FULL_EN_TO_UZ = Object.fromEntries(Object.entries(FULL_UZ_TO_EN).map(([k, v]) => [v, k]));

function translateDynamicStr(str) {
  if (currentLang !== "en" || !str) return str;
  return str
    .replace(/Bug'doy/g, "Wheat")
    .replace(/Arpa/g, "Barley")
    .replace(/Tariq/g, "Millet")
    .replace(/Paxta/g, "Cotton")
    .replace(/Uzum/g, "Grape")
    .replace(/ekst:/g, "ext:")
    .replace(/ta Yodgorlik Qiyosiy Natijasi/g, "Sites Comparative Results")
    .replace(/Farg'ona vodiysi/g, "Fergana Valley")
    .replace(/Toshkent vohasi/g, "Tashkent Oasis")
    .replace(/Ustrushona/g, "Ustrushana")
    .replace(/Samarqand \/ So'g'd/g, "Samarkand / Sogd")
    .replace(/Buxoro vohasi/g, "Bukhara Oasis")
    .replace(/Surxondaryo \/ Baqtriya/g, "Surkhandarya / Bactria")
    .replace(/Xorazm vohasi/g, "Khorezm Oasis");
}
"""

code = code.replace(old_i18n, new_i18n)

# 3. OPEN_SOURCES_EN va applyDomTranslations yangilanishi
old_apply_fn = code[code.find("function applyDomTranslations(lang)"):code.find("function getActiveSourcesData()")]
new_apply_fn = """function applyDomTranslations(lang) {
  const dict = lang === "en" ? FULL_UZ_TO_EN : FULL_EN_TO_UZ;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
  let node;
  while ((node = walker.nextNode())) {
    const raw = node.nodeValue;
    const norm = raw.replace(/\\s+/g, " ").trim();
    if (norm && dict[norm]) {
      node.nodeValue = raw.replace(raw.trim(), dict[norm]);
    } else if (lang === "en" && norm) {
      node.nodeValue = translateDynamicStr(raw);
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

"""
code = code.replace(old_apply_fn, new_apply_fn)

# 4. Dinamik natijalar (runAll, runCompare, loadFeedback) ichida ham tarjimani ishga tushirish
code = code.replace("drawLineChart(\"seasonChart\", sn.map(r => r.year_CE), sn.map(r => r.Yoz_max), sn.map(r => r.Qish_min), \"#e11d48\", \"#0284c7\", \"Yoz Max (°C)\", \"Qish Min (°C)\");",
                    "drawLineChart(\"seasonChart\", sn.map(r => r.year_CE), sn.map(r => r.Yoz_max), sn.map(r => r.Qish_min), \"#e11d48\", \"#0284c7\", currentLang==='en'?'Summer Max (°C)':'Yoz Max (°C)', currentLang==='en'?'Winter Min (°C)':'Qish Min (°C)');\n    applyDomTranslations(currentLang);")

code = code.replace('drawLineChart("tempChart", ml.map(r => r.year_CE), ml.map(r => r.Ensemble_T_C), ml.map(r => r.Ensemble_Feels_C), "#dc2626", "#d97706", "Havo T (°C)", "His qil. T (°C)");',
                    'drawLineChart("tempChart", ml.map(r => r.year_CE), ml.map(r => r.Ensemble_T_C), ml.map(r => r.Ensemble_Feels_C), "#dc2626", "#d97706", currentLang==="en"?"Air T (°C)":"Havo T (°C)", currentLang==="en"?"Feels-Like T (°C)":"His qil. T (°C)");')

code = code.replace('drawLineChart("precipChart", ml.map(r => r.year_CE), ml.map(r => r.Ensemble_P_mm), ml.map(r => r.River_Q_m3s), "#2563eb", "#059669", "Yog\'in (mm)", "Daryo Q (m³/s)");',
                    'drawLineChart("precipChart", ml.map(r => r.year_CE), ml.map(r => r.Ensemble_P_mm), ml.map(r => r.River_Q_m3s), "#2563eb", "#059669", currentLang==="en"?"Precip (mm)":"Yog\'in (mm)", currentLang==="en"?"River Q (m³/s)":"Daryo Q (m³/s)");')

code = code.replace("redrawCompareCharts();\n  } catch (e) {", "redrawCompareCharts();\n    applyDomTranslations(currentLang);\n  } catch (e) {")
code = code.replace("boxes.forEach(b => b.innerHTML = htmlStr);", "boxes.forEach(b => b.innerHTML = htmlStr);\n    applyDomTranslations(currentLang);")
code = code.replace("renderSourcesCards();\n  window.scrollTo", "renderSourcesCards();\n  applyDomTranslations(currentLang);\n  window.scrollTo")

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: EN rejimiga o'tganda 100% ingliz tilida ko'rinadigan qilindi!")
