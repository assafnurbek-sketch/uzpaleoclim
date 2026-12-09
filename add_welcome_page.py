with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

welcome_css = """
  #welcomeView { max-width: 1120px; margin: 28px auto; }
  .hero { background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #0f766e 100%); color: #fff; padding: 44px 38px; border-radius: 18px; box-shadow: 0 12px 30px rgba(15,23,42,.15); }
  .hero-badge { display: inline-block; background: rgba(255,255,255,.15); border: 1px solid rgba(255,255,255,.25); padding: 5px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; margin-bottom: 14px; }
  .hero h1 { margin: 0 0 14px 0; font-size: 30px; line-height: 1.25; }
  .hero p { margin: 0 0 26px 0; font-size: 15px; line-height: 1.6; color: #e2e8f0; max-width: 820px; }
  .hero-btn { width: auto; background: #f59e0b; color: #0f172a; font-size: 15px; font-weight: 700; padding: 13px 26px; border-radius: 10px; box-shadow: 0 4px 14px rgba(245,158,11,.35); transition: transform .15s; }
  .hero-btn:hover { background: #fbbf24; transform: translateY(-1px); }
  .feat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 16px; margin-top: 22px; }
  .feat-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px; box-shadow: 0 2px 8px rgba(15,23,42,.04); }
  .feat-card h4 { margin: 0 0 8px 0; font-size: 15px; color: #0f172a; }
  .feat-card p { margin: 0; font-size: 13px; color: #475569; line-height: 1.5; }
  .back-btn { width: auto; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.3); color: #fff; padding: 7px 14px; border-radius: 8px; font-size: 12.5px; }
  .back-btn:hover { background: rgba(255,255,255,.26); }
"""

welcome_html = """<div id="welcomeView">
  <div class="hero">
    <div class="hero-badge">O‘zbekiston Arxeologiyasi va Paleoiqlim Tadqiqotlari Uchun</div>
    <h1>UzPaleoClim — O‘zbekiston Yodgorliklari Uchun Paleoiqlim va Agroekologiya Platformasi</h1>
    <p>
      Ushbu ilmiy-tahliliy tizim Markaziy Osiyo paleoiqlim arxivlari (g‘or speleotemlari, Tyan-Shan daraxt halqalari,
      Guliya muz o‘zagi, quyosh va vulqon faolligi) hamda sun’iy intellekt ansambli yordamida O‘zbekistonning
      qadimgi shahriston va manzilgohlari uchun yillik va 4 fasllik iqlim, suv resurslari hamda qishloq xo‘jaligi
      hosildorligini qayta tiklaydi.
    </p>
    <button class="hero-btn" onclick="openAnalysis()">Tahlil Platformasiga O‘tish →</button>
  </div>

  <div class="feat-grid">
    <div class="feat-card">
      <h4>1. Multi-Proxy &amp; Top-3 ML Ansambl</h4>
      <p>Random Forest, Gradient Boosting va Gaussian Process algoritmlari asosida o‘rtacha havo harorati (±σ aniqlik bilan) va real his qilinadigan haroratni hisoblaydi.</p>
    </div>
    <div class="feat-card">
      <h4>2. 4 Fasl Extremum Rekonstruksiyasi</h4>
      <p>ERA5-Land bazasi asosida Qish, Bahor, Yoz va Kuz fasllari uchun minimal (T<sub>min</sub>), o‘rtacha va maksimal (T<sub>max</sub>) harorat hamda issiq/sovuq to‘lqinlarni modellashtiradi.</p>
    </div>
    <div class="feat-card">
      <h4>3. Self-Healing Tuproq &amp; Daryo Havzasi</h4>
      <p>ISRIC SoilGrids 2.0 tuproq boniteti (0–100) va GloFAS daryo suv sarfi (m³/s) hamda FAO EcoCrop bo‘yicha bug‘doy, arpa, tariq va paxta mosligini baholaydi.</p>
    </div>
    <div class="feat-card">
      <h4>4. Ochiq Yodgorliklar Bazasi &amp; Qiyoslash</h4>
      <p>OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.</p>
    </div>
  </div>
</div>

<div class="container" id="analysisView" style="display:none;">"""

code = code.replace("</style>", welcome_css + "\n</style>")
code = code.replace('<body>\n<div class="container">', "<body>\n" + welcome_html)

old_header = """  <div class="header">
    <h1>UzPaleoClim — Yagona Paleoiqlim, 4 Fasl va Agroekologiya Platformasi</h1>
    <p>Multi-Proxy (Speleotem + Tyan-Shan daraxt halqalari + Guliya muz o'zagi + Quyosh/Vulqon) • Top-3 ML Ansambl (RF + GBR + GPR) • ERA5-Land 4 Fasl • Self-Healing SoilGrids & GloFAS</p>
  </div>"""

new_header = """  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <h1>UzPaleoClim — Yagona Paleoiqlim, 4 Fasl va Agroekologiya Platformasi</h1>
      <p>Multi-Proxy (Speleotem + Tyan-Shan daraxt halqalari + Guliya muz o'zagi + Quyosh/Vulqon) • Top-3 ML Ansambl • ERA5-Land 4 Fasl • Self-Healing SoilGrids &amp; GloFAS</p>
    </div>
    <button class="back-btn" onclick="showWelcome()">← Tanishuv sahifasi</button>
  </div>"""

code = code.replace(old_header, new_header)

nav_js = """let initializedAnalysis = false;
function openAnalysis() {
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("analysisView").style.display = "block";
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (!initializedAnalysis) {
    initializedAnalysis = true;
    renderCompareChips();
    runAll();
  }
}
function showWelcome() {
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("welcomeView").style.display = "block";
  window.scrollTo({ top: 0, behavior: "smooth" });
}
"""

code = code.replace("window.onload = () => { renderCompareChips(); runAll(); };", nav_js)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Tanishuv sahifasi (Landing Page) muvaffaqiyatli ulandi!")
