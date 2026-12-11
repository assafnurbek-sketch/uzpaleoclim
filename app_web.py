import csv
import datetime
import json
import os
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

from uzpaleoclim import UZB_PRESETS
from ml_paleo_ensemble import run_ml_reconstruction
from seasonal_paleo import run_seasonal_paleo
from compare_sites import run_multi_site_comparison
from soil_self_healing import get_soilgrids_profile


def load_presets_and_options():
    presets = {}
    opts = []
    if os.path.exists("data/uzb_archaeological_sites.json"):
        with open("data/uzb_archaeological_sites.json", "r", encoding="utf-8") as f:
            sites = json.load(f)
        for idx, s in enumerate(sites):
            k = f"site_{idx}"
            presets[k] = {"name": s["name"], "lat": s["lat"], "lon": s["lon"]}
            opts.append(f'<option value="{k}">{s["name"]} ({s["lat"]}°N, {s["lon"]}°E)</option>')
    else:
        for k, v in UZB_PRESETS.items():
            presets[k] = v
            opts.append(f'<option value="{k}">{v["name"]} ({v["lat"]}°N, {v["lon"]}°E)</option>')
    opts.append('<option value="custom">-- Ixtiyoriy koordinata --</option>')
    return presets, "\n          ".join(opts)


HTML_PAGE = """<!doctype html>
<html lang="uz">
<head>
<meta charset="utf-8">
<title>UzPaC — Paleoclimate &amp; Agroecology Platform</title>
<style>
  body { font-family: system-ui, -apple-system, sans-serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 20px; }
  .container { max-width: 1240px; margin: auto; }
  .header { background: linear-gradient(135deg, #0f172a, #1e3a8a); color: #fff; padding: 20px 26px; border-radius: 14px; margin-bottom: 16px; }
  .header h1 { margin: 0 0 6px 0; font-size: 21px; }
  .header p { margin: 0; color: #cbd5e1; font-size: 13px; }
  .card { background: #fff; border-radius: 12px; padding: 18px 20px; box-shadow: 0 2px 10px rgba(15,23,42,.06); margin-bottom: 16px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 11px; align-items: end; }
  label { display: block; font-size: 12px; font-weight: 600; color: #475569; margin-bottom: 4px; }
  select, input, textarea { width: 100%; padding: 8px 10px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 13px; box-sizing: border-box; font-family: inherit; }
  button { background: #1d4ed8; color: #fff; border: none; padding: 10px 14px; border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 13px; width: 100%; }
  button:hover { background: #1e40af; }
  .btn-sec { text-decoration: none; color: #fff; padding: 7px 12px; border-radius: 7px; font-size: 12px; font-weight: 600; display: inline-block; margin-left: 6px; }
  .kpi-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 14px 0; }
  .kpi { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px 14px; }
  .kpi .k-lbl { font-size: 11.5px; color: #64748b; font-weight: 600; }
  .kpi .k-val { font-size: 18px; font-weight: 700; color: #0f172a; margin-top: 3px; }
  .charts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin: 14px 0; }
  @media (max-width: 980px) { .charts { grid-template-columns: 1fr; } }
  .chart-box { border: 1px solid #e2e8f0; border-radius: 10px; padding: 11px; background: #fcfcfd; }
  .chart-title { font-size: 12.5px; font-weight: 700; margin-bottom: 6px; color: #1e293b; }
  .tabs { display: flex; gap: 8px; margin: 14px 0 10px 0; border-bottom: 2px solid #e2e8f0; padding-bottom: 8px; flex-wrap: wrap; }
  .tab-btn { width: auto; background: #e2e8f0; color: #334155; padding: 7px 14px; border-radius: 7px; font-size: 12.5px; }
  .tab-btn.active { background: #0f172a; color: #fff; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { border: 1px solid #e2e8f0; padding: 7px 8px; text-align: center; }
  th { background: #f8fafc; color: #334155; }
  #welcomeView { max-width: 1120px; margin: 28px auto; }
  .hero { background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #0f766e 100%); color: #fff; padding: 44px 38px; border-radius: 18px; box-shadow: 0 12px 30px rgba(15,23,42,.15); }
  .hero-badge { display: inline-block; background: rgba(255,255,255,.15); border: 1px solid rgba(255,255,255,.25); padding: 5px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; margin-bottom: 14px; }
  .hero h1 { margin: 0 0 14px 0; font-size: 30px; line-height: 1.25; }
  .hero p { margin: 0 0 26px 0; font-size: 15px; line-height: 1.6; color: #e2e8f0; max-width: 1280px; }
  .hero-btn { width: auto; background: #f59e0b; color: #0f172a; font-size: 15px; font-weight: 700; padding: 13px 26px; border-radius: 10px; box-shadow: 0 4px 14px rgba(245,158,11,.35); }
  .hero-btn:hover { background: #fbbf24; }
  .feat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 16px; margin-top: 22px; }
  .feat-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px; box-shadow: 0 2px 8px rgba(15,23,42,.04); }
  .feat-card h4 { margin: 0 0 8px 0; font-size: 15px; color: #0f172a; }
  .feat-card p { margin: 0; font-size: 13px; color: #475569; line-height: 1.5; }
  .back-btn { width: auto; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.3); color: #fff; padding: 7px 14px; border-radius: 8px; font-size: 12.5px; }
  .back-btn:hover { background: rgba(255,255,255,.26); }
  .src-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr)); gap: 14px; }
  .src-item { background: #f8fafc; border: 1px solid #e2e8f0; border-left: 4px solid #1d4ed8; border-radius: 10px; padding: 14px 16px; }
  .src-tag { display: inline-block; font-size: 11px; font-weight: 700; color: #1e40af; background: #dbeafe; padding: 2px 8px; border-radius: 6px; margin-bottom: 6px; }
  .src-item h5 { margin: 0 0 5px 0; font-size: 14px; color: #0f172a; }
  .src-item p { margin: 0; font-size: 12.5px; color: #475569; line-height: 1.5; }

  .ack-box { width: 100%; box-sizing: border-box; margin-top: 20px; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px 24px; box-shadow: 0 2px 8px rgba(15,23,42,.04); }
  .ack-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
  .ack-head h4 { margin: 0; font-size: 16px; color: #0f172a; }
  .ack-head span { font-size: 12.5px; color: #64748b; }
  .ack-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 14px; width: 100%; box-sizing: border-box; align-items: stretch; }
  .ack-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 16px 12px; text-align: center; text-decoration: none; color: #0f172a; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; min-height: 96px; transition: transform .12s, box-shadow .12s, border-color .12s; }
  .ack-card:hover { transform: translateY(-2px); box-shadow: 0 5px 14px rgba(15,23,42,.07); border-color: #93c5fd; }
  .ack-name { font-size: 12.5px; font-weight: 600; color: #334155; line-height: 1.35; }


/* === UZPALEO LEFT SIDEBAR LAYOUT === */
#uzpSidebarToggle {
  position: fixed;
  top: 14px;
  left: 14px;
  z-index: 1400;
  width: 44px;
  height: 44px;
  border-radius: 10px;
  background: #eceff3;
  border: 1px solid #e2e6ec;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 5px;
  cursor: pointer;
  padding: 0;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  transition: background 0.15s ease;
}
#uzpSidebarToggle:hover {
  background: #e2e6ec;
}
#uzpSidebarToggle span {
  display: block;
  width: 20px;
  height: 2.5px;
  background: #33373d;
  border-radius: 2px;
}
#uzpSidebarBackdrop {
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.28);
  z-index: 1350;
}
#uzpSidebarBackdrop.open {
  display: block;
}
#uzpSidebar {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  width: 275px;
  background: #ffffff;
  color: #0f172a;
  border-right: 1px solid #e2e8f0;
  padding: 68px 16px 18px 16px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  z-index: 1380;
  box-sizing: border-box;
  box-shadow: 4px 0 24px rgba(15, 23, 42, 0.08);
  transform: translateX(-105%);
  transition: transform 0.22s ease;
  font-family: system-ui, -apple-system, sans-serif;
  overflow-y: auto;
}
#uzpSidebar.open {
  transform: translateX(0);
}
#uzpSidebar .sb-brand {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}
#uzpSidebar .sb-sub {
  font-size: 12px;
  color: #64748b;
  margin-top: 2px;
}
#uzpSidebar .sb-lang {
  display: flex;
  gap: 6px;
  margin-top: 14px;
  background: #f1f5f9;
  padding: 4px;
  border-radius: 9px;
}
#uzpSidebar .sb-lang button {
  flex: 1;
  border: none;
  border-radius: 7px;
  padding: 6px 8px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  background: transparent;
  color: #475569;
}
#uzpSidebar .sb-lang button.active {
  background: #0f172a;
  color: #ffffff;
}
#uzpSidebar .sb-section-label {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #94a3b8;
  margin: 16px 0 6px 8px;
}
#uzpSidebar .sb-nav {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
#uzpSidebar .sb-link {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px 11px;
  border-radius: 9px;
  color: #334155;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  border: none;
  background: transparent;
  text-align: left;
  width: 100%;
}
#uzpSidebar .sb-link:hover,
#uzpSidebar .sb-link.active {
  background: #f1f5f9;
  color: #0f172a;
  font-weight: 600;
}
#uzpInfoDrawerCard {
  position: fixed;
  top: 68px;
  left: 290px;
  width: min(440px, calc(100vw - 310px));
  max-height: calc(100vh - 96px);
  overflow-y: auto;
  background: #ffffff;
  color: #0f172a;
  border: 1px solid #cbd5e1;
  border-radius: 14px;
  padding: 18px 20px;
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.16);
  z-index: 1390;
  display: none;
  font-family: system-ui, -apple-system, sans-serif;
}
#uzpInfoDrawerCard.open {
  display: block;
}
@media (max-width: 1280px) {
  #uzpInfoDrawerCard {
    left: 14px;
    right: 14px;
    width: auto;
    top: 68px;
  }
}
#uzpInfoDrawerCard h4 {
  margin: 0 0 8px 0;
  font-size: 16px;
  color: #0f172a;
}
#uzpInfoDrawerCard ul {
  margin: 8px 0 0 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.55;
  color: #334155;
}
#uzpInfoDrawerCard .sb-close-btn {
  float: right;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #334155;
  border-radius: 7px;
  padding: 3px 9px;
  font-size: 12px;
  cursor: pointer;
}
#uzpSidebar .sb-footer {
  border-top: 1px solid #e2e8f0;
  padding-top: 12px;
  margin-top: 14px;
  font-size: 11.5px;
  color: #64748b;
  line-height: 1.5;
}
/* === END UZPALEO LEFT SIDEBAR LAYOUT === */

</style>
<script id="uzpGlobalFmtScore">
window.uzpFmtScore = function(v) {
  if (v === null || v === undefined || v === "") return "";
  var n = parseFloat(String(v).replace(",", "."));
  return Number.isFinite(n) ? n.toFixed(1) : String(v);
};
</script>
</head>
<body>

<button type="button" id="uzpSidebarToggle" aria-label="Menu" onclick="uzpToggleSidebar()">
  <span></span>
  <span></span>
  <span></span>
</button>
<div id="uzpSidebarBackdrop" onclick="uzpCloseAllSidebars()"></div>
<aside id="uzpSidebar" aria-label="Primary Navigation">
  <div>
    <div class="sb-brand">UzPaC</div>
    <div class="sb-sub">Paleoclimate &amp; Agroecology</div>
    <div class="sb-lang">
      <button type="button" id="sbLangUz" onclick="uzpSwitchLang('uz')">UZ</button>
      <button type="button" id="sbLangEn" onclick="uzpSwitchLang('en')">EN</button>
    </div>

    <div class="sb-section-label">Ma'lumot va Metodika</div>
    <nav class="sb-nav">
      <button type="button" class="sb-link" onclick="uzpOpenInfoPanel('sources')">🌐 <span>Ochiq Manbalar</span></button>
      <button type="button" class="sb-link" onclick="uzpOpenInfoPanel('methodology')">🔬 <span>Metodologiya</span></button>
      <button type="button" class="sb-link" onclick="uzpOpenInfoPanel('siteinfo')">ℹ️ <span>Sayt Haqida (Info)</span></button>
    </nav>
  </div>
  <div class="sb-footer">
    <div><strong>220</strong> Arxeologik Obyekt</div>
    <div>Multi-Proxy • Top-3 ML • PRIMAP</div>
  </div>
</aside>

<div id="uzpInfoDrawerCard" role="dialog" aria-live="polite">
  <button type="button" class="sb-close-btn" onclick="uzpCloseInfoPanel()">✕</button>
  <div id="uzpInfoDrawerBody"></div>
</div>

<script>
(
function uzpFmtScore(v) {
  var n = parseFloat(v);
  return Number.isFinite(n) ? n.toFixed(1) : String(v ?? "");
}

function initUzpSidebarAndInfo() {
  const INFO_CONTENT = {
    uz: {
      sources: {
        title: "🌐 Ochiq Ilmiy Manbalar (Open Data Sources)",
        items: [
          "<strong>1. NOAA Paleoclimate Arxivlari:</strong> Markaziy Osiyo g'or speleotemlari, Tyan-Shan daraxt halqalari, Guliya muz o'zagi hamda quyosh/vulqon faolligi (-300–2026 CE rekonstruksiyasi uchun).",
          "<strong>2. Copernicus ERA5-Land:</strong> Qish, Bahor, Yoz va Kuz fasllari bo'yicha T_min, T_o'rt, T_max hamda issiq/sovuq to'lqin ekstremumlari.",
          "<strong>3. GloFAS &amp; ISRIC SoilGrids 2.0:</strong> Daryo oqimi sarfi (m³/s) va tuproq unumdorligi boniteti (0–100 ball) ko'rsatkichlari.",
          "<strong>4. FAO EcoCrop:</strong> Tarixiy harorat, namlik va tuproq sharoitiga ko'ra Bug'doy, Arpa, Tariq, Sholi va Paxta mosligi.",
          "<strong>5. PRIMAP-hist v2.8 (GHG):</strong> Inson tomonidan chiqarilayotgan issiqxona gazlari (CO₂, CH₄, N₂O) emissiyasi va iqlimiy siljishlar tahlili.",
          "<strong>6. OpenStreetMap &amp; Wikidata:</strong> O'zbekiston hududidagi 220 ta arxeologik yodgorlik koordinatalari va voha pasportlari."
        ]
      },
      methodology: {
        title: "🔬 Ilmiy Metodologiya (Methodology)",
        items: [
          "<strong>Top-3 ML Ansambli (RF • GBR • GPR):</strong> Random Forest, Gradient Boosting va Gaussian Process modellari birgalikda o'rtacha harorat va ±σ model dispersiyasini hisoblaydi.",
          "<strong>4 Fasl va Agroekologik Sintez:</strong> Yillik va fasliy ekstremumlar, yog'ingarchilik, daryo oqimi hamda ekin mosligi ballari o'zaro bog'langan holda baholanadi.",
          "<strong>Anomaliya va AI Tahlil:</strong> Harorat, namlik, daryo sarfi va model tafovutidagi keskin og'ishlar ajratilib, OpenAlex va Google Scholar adabiyotlari bilan bog'lanadi.",
          "<strong>Validatsiya va Kelajak Yo'nalishi:</strong> 1880–2020 meteorologik kuzatuvlar bilan hindcasting (RMSE, MAE, R²) hamda arxeologik qazishma faktlari (Ground Truth) asosida 3 tomonlama tekshiruv."
        ]
      },
      siteinfo: {
        title: "ℹ️ UzPaC Haqida (Site Info)",
        items: [
          "<strong>Platforma:</strong> UzPaC — O'zbekiston arxeologik yodgorliklari uchun yagona paleoiqlim, 4 fasl va agroekologiya tahlil tizimi.",
          "<strong>Muallif:</strong> Jamshidjon Kholdorov (Arxeometriya, Paleoiqlim, Agroekologiya, Bioarxeologiya va Geoarxeologiya yo'nalishi).",
          "<strong>4 Ustunli Ilmiy Maqsad:</strong> Paleoiqlim/Agroekologiya asosini Arxeobotanika (don, gulchang, fitolit), Arxeozoologiya (fauna va izotoplar) hamda Geoarxeologiya (paleo-o'zanlar, litologiya, seysmik yoriqlar) bilan birlashtirish.",
          "<strong>Iqtibos (How to Cite):</strong> Kholdorov, J. (2026). <em>UzPaC: Paleoclimate &amp; Agroecology Platform for Uzbekistan Archaeological Sites</em> (220 Sites Dataset &amp; Multi-Proxy ML Ensemble)."
        ]
      }
    },
    en: {
      sources: {
        title: "🌐 Open Scientific Data Sources",
        items: [
          "<strong>1. NOAA Paleoclimate Archives:</strong> Central Asian cave speleothems, Tien Shan tree rings, Guliya ice core, and solar/volcanic forcing (-300–2026 CE reconstruction).",
          "<strong>2. Copernicus ERA5-Land:</strong> Winter, Spring, Summer, and Autumn T_min, T_mean, T_max, and heatwave/cold-spell extremes.",
          "<strong>3. GloFAS &amp; ISRIC SoilGrids 2.0:</strong> River discharge (m³/s) and soil fertility scores (0–100) across oases and basins.",
          "<strong>4. FAO EcoCrop:</strong> Crop suitability modeling for Wheat, Barley, Millet, Rice, and Cotton under reconstructed climate regimes.",
          "<strong>5. PRIMAP-hist v2.8 (GHG):</strong> Anthropogenic greenhouse gas emissions (CO₂, CH₄, N₂O) for modern and scenario climate attribution.",
          "<strong>6. OpenStreetMap &amp; Wikidata:</strong> Georeferenced coordinates and oasis metadata for 220 archaeological sites in Uzbekistan."
        ]
      },
      methodology: {
        title: "🔬 Scientific Methodology",
        items: [
          "<strong>Top-3 ML Ensemble (RF • GBR • GPR):</strong> Random Forest, Gradient Boosting, and Gaussian Process models compute mean temperature and ±σ ensemble spread.",
          "<strong>4-Season &amp; Agroecological Synthesis:</strong> Annual and seasonal extremes, precipitation, river discharge, and crop suitability scores are evaluated jointly.",
          "<strong>Anomaly Detection &amp; AI Literature Bot:</strong> Multi-factor climate/hydrological outliers are identified and linked with OpenAlex and Google Scholar literature.",
          "<strong>Validation Roadmap:</strong> 1880–2020 instrumental hindcasting (RMSE, MAE, R²) and 3-way Trio validation against excavated archaeological Ground Truth."
        ]
      },
      siteinfo: {
        title: "ℹ️ About UzPaC (Site Info)",
        items: [
          "<strong>Platform:</strong> UzPaC — Integrated paleoclimate, 4-season, and agroecology platform for Uzbekistan archaeological sites.",
          "<strong>Author:</strong> Jamshidjon Kholdorov (Archaeometry, Paleoclimate, Agroecology, Bioarchaeology &amp; Geoarchaeology).",
          "<strong>4-Pillar Synthesis Vision:</strong> Integrating Paleoclimate/Agroecology with Archaeobotany (macroremains, pollen, phytoliths), Archaeozoology (fauna &amp; isotopes), and Geoarchaeology (paleochannels, lithology, active faults).",
          "<strong>How to Cite:</strong> Kholdorov, J. (2026). <em>UzPaC: Paleoclimate &amp; Agroecology Platform for Uzbekistan Archaeological Sites</em> (220 Sites Dataset &amp; Multi-Proxy ML Ensemble)."
        ]
      }
    }
  };

  let activeInfoKey = null;

  window.uzpToggleSidebar = function() {
    const sb = document.getElementById("uzpSidebar");
    const bd = document.getElementById("uzpSidebarBackdrop");
    if (!sb) return;
    const isOpen = sb.classList.toggle("open");
    if (bd) bd.classList.toggle("open", isOpen);
    if (!isOpen) window.uzpCloseInfoPanel();
  };

  window.uzpCloseInfoPanel = function() {
    activeInfoKey = null;
    const card = document.getElementById("uzpInfoDrawerCard");
    if (card) card.classList.remove("open");
  };

  window.uzpCloseAllSidebars = function() {
    const sb = document.getElementById("uzpSidebar");
    const bd = document.getElementById("uzpSidebarBackdrop");
    if (sb) sb.classList.remove("open");
    if (bd) bd.classList.remove("open");
    window.uzpCloseInfoPanel();
  };

  window.uzpOpenInfoPanel = function(key) {
    activeInfoKey = key;
    const lang = (typeof currentLang !== "undefined" && currentLang === "en") ? "en" : "uz";
    const data = (INFO_CONTENT[lang] && INFO_CONTENT[lang][key]) ? INFO_CONTENT[lang][key] : INFO_CONTENT.uz[key];
    const card = document.getElementById("uzpInfoDrawerCard");
    const body = document.getElementById("uzpInfoDrawerBody");
    if (!card || !body || !data) return;
    body.innerHTML = "<h4>" + data.title + "</h4><ul>" + data.items.map(i => "<li>" + i + "</li>").join("") + "</ul>";
    card.classList.add("open");
  };

  function syncSbLangButtons() {
    const lang = (typeof currentLang !== "undefined" && currentLang) ? currentLang : "uz";
    const uzBtn = document.getElementById("sbLangUz");
    const enBtn = document.getElementById("sbLangEn");
    if (uzBtn) uzBtn.classList.toggle("active", lang === "uz");
    if (enBtn) enBtn.classList.toggle("active", lang === "en");
    if (activeInfoKey) window.uzpOpenInfoPanel(activeInfoKey);
  }

  window.uzpSwitchLang = function(lang) {
    if (typeof setLang === "function") setLang(lang);
    setTimeout(syncSbLangButtons, 40);
  };

  window.uzpNavTo = function(section) {
    window.uzpCloseAllSidebars();
    if (section === "top") {
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    const selectors = {
      analysis: ["#btnRun", "#siteSelect", ".hero-card"],
      map: ["#map", "#sitesMap"],
      anomalies: ["[data-t='anom_title']", "#aiInput"],
      compare: ["#compareSiteSelect", "#btnCompare"]
    };
    for (const sel of (selectors[section] || [])) {
      const el = document.querySelector(sel);
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "start" });
        return;
      }
    }
  };

  window.addEventListener("DOMContentLoaded", syncSbLangButtons);
  setTimeout(syncSbLangButtons, 150);
})();
</script>

<div style="position:fixed; top:12px; right:16px; z-index:9999; background:#0f172a; border:1px solid #475569; border-radius:20px; padding:3px; display:flex; gap:3px; box-shadow:0 4px 14px rgba(15,23,42,.3);">
  <button type="button" id="btnLangUz" onclick="setLang('uz')" style="width:auto; min-width:38px; padding:4px 10px; border-radius:16px; font-size:11.5px; font-weight:700; background:#f59e0b; color:#0f172a;">UZ</button>
  <button type="button" id="btnLangEn" onclick="setLang('en')" style="width:auto; min-width:38px; padding:4px 10px; border-radius:16px; font-size:11.5px; font-weight:700; background:transparent; color:#e2e8f0;">EN</button>
</div>

<div id="welcomeView">
  <div style="background:#fffbeb; border:1px solid #fde68a; border-left:5px solid #f59e0b; border-radius:10px; padding:12px 16px; margin-bottom:16px; font-size:13px; color:#78350f; display:flex; align-items:center; gap:10px;">
    <span style="font-size:18px;">🎓</span>
    <div><b data-t="notice_lbl">O‘quv-Amaliyot Loyihasi Eslatmasi:</b> <span data-t="notice_txt">Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti) doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.</span></div>
  </div>

  <div class="hero">
    <div class="hero-badge" data-t="badge">O‘zbekiston Arxeologiyasi va Paleoiqlim Tadqiqotlari Uchun</div>
    <h1 data-t="hero_title">UzPaC — O‘zbekiston Yodgorliklari Uchun Paleoiqlim va Agroekologiya Platformasi</h1>
    <p data-t="hero_desc">Ushbu ilmiy-tahliliy tizim Markaziy Osiyo paleoiqlim arxivlari (g‘or speleotemlari, Tyan-Shan daraxt halqalari, Guliya muz o‘zagi, quyosh va vulqon faolligi) hamda sun’iy intellekt ansambli yordamida O‘zbekistonning qadimgi shahriston va manzilgohlari uchun yillik va 4 fasllik iqlim, suv resurslari hamda qishloq xo‘jaligi hosildorligini qayta tiklaydi.</p>
    <div style="display:flex; flex-wrap:wrap; gap:12px; align-items:center;">
      <button class="hero-btn" onclick="openAnalysis()" data-t="btn_launch">Tahlil Platformasiga O‘tish →</button>
      <button type="button" onclick="openSourcesView()" style="width:auto; background:rgba(255,255,255,.16); border:1px solid rgba(255,255,255,.35); color:#fff; font-size:14.5px; font-weight:600; padding:13px 22px; border-radius:10px;" data-t="btn_sources">Ochiq Ma’lumot Manbalari (10 ta) →</button>
    </div>
  </div>

  <div class="feat-grid">
    <div class="feat-card">
      <h4 data-t="f1_t">1. Multi-Proxy &amp; Top-3 ML Ansambl</h4>
      <p data-t="f1_d">Random Forest, Gradient Boosting va Gaussian Process algoritmlari asosida o‘rtacha havo harorati (±σ aniqlik bilan) va real his qilinadigan haroratni hisoblaydi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f2_t">2. 4 Fasl Extremum Rekonstruksiyasi</h4>
      <p data-t="f2_d">ERA5-Land bazasi asosida Qish, Bahor, Yoz va Kuz fasllari uchun minimal (T_min), o‘rtacha va maksimal (T_max) harorat hamda issiq/sovuq to‘lqinlarni modellashtiradi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f3_t">3. Self-Healing Tuproq &amp; Daryo Havzasi</h4>
      <p data-t="f3_d">ISRIC SoilGrids 2.0 tuproq boniteti (0–100) va GloFAS daryo suv sarfi (m³/s) hamda FAO EcoCrop bo‘yicha bug‘doy, arpa, tariq va paxta mosligini baholaydi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f4_t">4. Ochiq Yodgorliklar Bazasi &amp; Qiyoslash</h4>
      <p data-t="f4_d">OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.</p>
    </div>
  </div>

  <div class="card" style="margin-top:22px;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:17px; color:#0f172a;" data-t="wfb_title">Komment va Izohlar (Ma’lumotlarni Boyitish Bo‘yicha Takliflar)</h3>
      <span style="font-size:12px; background:#fef3c7; color:#92400e; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="wfb_badge">O‘quv-Amaliyot Platformasi</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:13px; color:#475569;" data-t="wfb_desc">Ushbu o‘quv-amaliyot loyihasi bo‘yicha fikrlaringiz, yangi yodgorlik koordinatalari yoki ma’lumotlarni boyitish bo‘yicha komment yozib qoldiring:</p>
    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-bottom:10px;">
      <div>
        <label data-t="lbl_author">Ismingiz / Lavozimingiz</label>
        <input id="wFbAuthor" placeholder="Ismingizni kiriting...">
      </div>
      <div>
        <label data-t="lbl_wcat">Mavzu / Yo‘nalish</label>
        <select id="wFbCategory">
          <option value="Umumiy komment / Fikr" data-t="cat_w1">Umumiy komment va baholash</option>
          <option value="Yangi yodgorlik qo‘shish" data-t="cat_w2">Yangi arxeologik yodgorlik qo‘shish</option>
          <option value="Paleoiqlim va Proksi ma’lumotlar" data-t="cat_w3">Paleoiqlim va arxeobotanik ma’lumotlar</option>
          <option value="Texnik va ilmiy taklif" data-t="cat_w4">Texnik va ilmiy taklif</option>
        </select>
      </div>
    </div>
    <div style="margin-bottom:10px;">
      <label data-t="lbl_wtext">Komment / Izoh matni</label>
      <textarea id="wFbText" rows="3" placeholder="Kommentingizni shu yerga yozing..."></textarea>
    </div>
    <button type="button" onclick="submitWelcomeFeedback()" id="wFbBtn" style="width:auto; background:#0f766e; padding:10px 20px;" data-t="btn_wfb">Komment Qoldirish</button>
    <div id="wFbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>
  </div>

  <div style="margin-top:18px; padding:14px 18px; background:#fff; border:1px solid #e2e8f0; border-radius:12px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:12.5px; color:#475569;">
      <div class="ack-box">
    <div class="ack-head">
      <h4 data-t="ack_title">Ma’lumot Manbalari Tashkilotlari (Acknowledgments)</h4>
      <span data-t="ack_sub">Ochiq ilmiy ma’lumotlar uchun minnatdorchilik</span>
    </div>
    <div class="ack-grid">
      <a class="ack-card" href="https://www.ncei.noaa.gov/products/paleoclimatology" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#0f4c81"/><path d="M5 20c5-7 13-7 26 0" stroke="#38bdf8" stroke-width="2.5" fill="none"/><path d="M7 24c6-5 15-5 22 0" stroke="#ffffff" stroke-width="2" fill="none"/></svg>
        <span class="ack-name">NOAA Paleoclimate</span>
      </a>
      <a class="ack-card" href="https://cds.climate.copernicus.eu/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#1e3a8a"/><circle cx="18" cy="18" r="8" stroke="#fbbf24" stroke-width="2.5" fill="none"/><circle cx="26" cy="11" r="3.2" fill="#38bdf8"/></svg>
        <span class="ack-name">Copernicus ERA5 / GloFAS</span>
      </a>
      <a class="ack-card" href="https://soilgrids.org/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><rect x="4" y="6" width="28" height="7" rx="3" fill="#78350f"/><rect x="4" y="15" width="28" height="7" rx="3" fill="#b45309"/><rect x="4" y="24" width="28" height="6" rx="3" fill="#15803d"/></svg>
        <span class="ack-name">ISRIC SoilGrids</span>
      </a>
      <a class="ack-card" href="https://www.fao.org/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#0284c7"/><path d="M18 9v18M12 15l6-4 6 4M13 21l5 4 5-4" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <span class="ack-name">FAO EcoCrop</span>
      </a>
      <a class="ack-card" href="https://www.openstreetmap.org/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><rect x="4" y="4" width="28" height="28" rx="7" fill="#ecfdf5" stroke="#10b981" stroke-width="2"/><path d="M10 26L16 12l5 8 5-10" stroke="#047857" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <span class="ack-name">OpenStreetMap</span>
      </a>
      <a class="ack-card" href="https://www.wikidata.org/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><rect x="5" y="7" width="3" height="22" fill="#dc2626"/><rect x="10" y="7" width="1.5" height="22" fill="#16a34a"/><rect x="13.5" y="7" width="3.5" height="22" fill="#16a34a"/><rect x="19" y="7" width="1.5" height="22" fill="#2563eb"/><rect x="22.5" y="7" width="2.5" height="22" fill="#dc2626"/><rect x="27" y="7" width="4" height="22" fill="#16a34a"/></svg>
        <span class="ack-name">Wikidata</span>
      </a>
    </div>
  </div>
  </div>

<div>
      <b style="color:#0f172a;" data-t="auth_lbl">Muallif / Tadqiqotchi:</b> <span style="color:#1e293b; font-weight:600;">Jamshidjon Kholdorov</span>
      <span style="margin:0 8px; color:#cbd5e1;">•</span>
      <span data-t="auth_role">Arxeometriya, Paleoiqlim va Agroekologiya (O‘quv-Amaliyot Loyihasi)</span>
    </div>
    <div style="font-size:12px; color:#64748b;" data-t="auth_note">UzPaC • Ochiq Ilmiy va O‘quv-Amaliyot Platformasi</div>
  </div>
</div>

<div id="sourcesView" style="display:none; max-width:1160px; margin:28px auto;">
  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <h1 data-t="src_page_t">Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)</h1>
      <p data-t="src_page_d">Har bir manba kartochkasini bosing — batafsil ilmiy tavsif va rasmiy bazaga to‘g‘ridan-to‘g‘ri havola (Direct Link) ochiladi</p>
    </div>
    <div style="display:flex; gap:10px;">
      <button class="back-btn" onclick="showWelcome()" data-t="btn_home">← Bosh sahifa</button>
      <button class="hero-btn" style="padding:8px 16px; font-size:13px;" onclick="openAnalysis()" data-t="btn_to_an">Tahlil Platformasi →</button>
    </div>
  </div>
  <div class="card">
    <div class="src-grid" id="interactiveSrcGrid"></div>
  </div>
</div>

<div id="sourceSingleView" style="display:none; max-width:1040px; margin:28px auto;">
  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <span id="ssTag" style="display:inline-block; background:rgba(255,255,255,.18); padding:4px 10px; border-radius:12px; font-size:12px; font-weight:600; margin-bottom:6px;"></span>
      <h1 id="ssTitle" style="margin:0; font-size:22px;"></h1>
    </div>
    <div style="display:flex; gap:10px;">
      <button class="back-btn" onclick="openSourcesView()" data-t="btn_back_src">← Barcha manbalarga qaytish</button>
      <button class="hero-btn" style="padding:8px 16px; font-size:13px;" onclick="openAnalysis()" data-t="btn_to_an">Tahlil Platformasi →</button>
    </div>
  </div>
  <div class="card" style="padding:26px 28px;">
    <h3 style="margin:0 0 10px 0; font-size:16px; color:#0f172a;" data-t="ss_meth_t">Ilmiy Tavsif va Metodologiya</h3>
    <p id="ssDesc" style="margin:0 0 18px 0; font-size:14.5px; color:#334155; line-height:1.7;"></p>
    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-left:5px solid #1d4ed8; border-radius:10px; padding:16px 18px; margin-bottom:20px;" id="ssRoleBox">
      <div style="font-size:12.5px; font-weight:700; color:#475569; margin-bottom:4px;" data-t="ss_role_t">UZPALEOCLIM TIZIMIDAGI VAZIFASI VA QO‘LLANILISHI</div>
      <div id="ssRole" style="font-size:14px; color:#0f172a; line-height:1.6;"></div>
    </div>
    <h3 style="margin:0 0 10px 0; font-size:15.5px; color:#0f172a;" data-t="ss_links_t">Rasmiy Ilmiy Arxiv va To‘g‘ridan-to‘g‘ri Havolalar (Direct Links)</h3>
    <div id="ssLinks" style="display:flex; flex-wrap:wrap; gap:12px;"></div>
  </div>
</div>

<div class="container" id="analysisView" style="display:none;">
  <div style="background:#fffbeb; border:1px solid #fde68a; border-left:5px solid #f59e0b; border-radius:10px; padding:12px 16px; margin-bottom:16px; font-size:13px; color:#78350f; display:flex; align-items:center; gap:10px;">
    <span style="font-size:18px;">🎓</span>
    <div><b data-t="notice_lbl">O‘quv-Amaliyot Loyihasi Eslatmasi:</b> <span data-t="notice_txt">Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti) doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.</span></div>
  </div>

  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <h1 data-t="an_title">UzPaC — Yagona Paleoiqlim, 4 Fasl va Agroekologiya Platformasi</h1>
      <p data-t="an_sub">Multi-Proxy (Speleotem + Tyan-Shan daraxt halqalari + Guliya muz o'zagi + Quyosh/Vulqon) • Top-3 ML Ansambl • ERA5-Land 4 Fasl • Self-Healing SoilGrids &amp; GloFAS</p>
    </div>
    <button class="back-btn" onclick="showWelcome()" data-t="btn_welcome">← Tanishuv sahifasi</button>
  </div>

  <div class="card">
    <div class="grid">
      <div>
        <label data-t="lbl_preset">O'zbekiston yodgorligi (Preset)</label>
        <select id="preset" onchange="applyPreset()">
          __OPTIONS_HTML__
        </select>
      </div>
      <div>
        <label data-t="lbl_name">Joy nomi</label>
        <input id="siteName" value="Axsikent (Farg'ona vodiysi)">
      </div>
      <div>
        <label data-t="lbl_lat">Kenglik (Lat °N)</label>
        <input id="lat" type="number" step="0.01" value="40.88">
      </div>
      <div>
        <label data-t="lbl_lon">Uzunlik (Lon °E)</label>
        <input id="lon" type="number" step="0.01" value="71.45">
      </div>
      <div>
        <label data-t="lbl_start">Boshlanish (CE)</label>
        <input id="start" type="number" value="300">
      </div>
      <div>
        <label data-t="lbl_end">Tugash (CE)</label>
        <input id="end" type="number" value="400">
      </div>
      <div>
        <label data-t="lbl_step">Qadam (yil)</label>
        <input id="step" type="number" value="10" min="1">
      </div>
      <div>
        <button onclick="runAll()" id="runBtn" data-t="btn_run">Barchasini Hisoblash</button>

<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<div id="uzpaleoclim-map-card" style="display:block !important;grid-column:1 / -1 !important;width:100% !important;max-width:1280px;margin:18px auto;box-sizing:border-box;padding:16px 18px;background:#ffffff;border-radius:14px;box-shadow:0 4px 18px rgba(15,23,42,0.07);border:1px solid #e2e8f0;font-family:system-ui,-apple-system,sans-serif;">
  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
    <div>
      <span style="font-size:15px;font-weight:700;color:#0f172a;">Yodgorliklar Interaktiv Xaritasi (220 ta Arxeologik Obyekt)</span>
      <span id="map-count-badge" style="margin-left:8px;font-size:11px;background:#e0f2fe;color:#0369a1;padding:3px 8px;border-radius:999px;font-weight:600;">Yuklanmoqda...</span>
    </div>
    <div style="display:flex;align-items:center;gap:8px;">
      <span id="map-selected-label" style="font-size:12px;color:#334155;font-weight:600;">Markerni bosing</span>
      <button type="button" id="map-fit-all-btn" style="padding:5px 11px;border-radius:8px;border:1px solid #cbd5e1;background:#f8fafc;color:#0f172a;font-size:12px;font-weight:600;cursor:pointer;">Barchasini ko‘rish</button>
    </div>
  </div>
  <div id="uzpaleoclim-leaflet-map" style="display:block;height:430px;width:100%;min-height:430px;border-radius:10px;border:1px solid #cbd5e1;background:#e2e8f0;position:relative;z-index:1;"></div>
</div>
<script>
(function() {
  let mapInstance = null;
  let allBounds = null;

  function syncMapSize() {
    if (!mapInstance) return;
    mapInstance.invalidateSize({ pan: false, debounceMoveend: true });
  }

  function moveCardOutOfNarrowGrid() {
    const card = document.getElementById("uzpaleoclim-map-card");
    const runBtn = document.getElementById("runBtn");
    if (!card || !runBtn) return;
    let p = runBtn.parentElement;
    while (p && p.parentElement && p.parentElement !== document.body) {
      const style = getComputedStyle(p);
      const rect = p.getBoundingClientRect();
      if (rect.width > 650 && (style.backgroundColor.includes("255") || p.tagName === "SECTION" || p.tagName === "DIV")) {
        break;
      }
      p = p.parentElement;
    }
    if (p && p.parentElement && card.parentNode !== p.parentElement) {
      p.parentElement.insertBefore(card, p.nextSibling);
    }
  }

  function fillFormFromSite(s) {
    const nameEl = document.getElementById("siteName");
    const latEl = document.getElementById("lat");
    const lonEl = document.getElementById("lon");
    if (nameEl) nameEl.value = s.name;
    if (latEl) latEl.value = s.lat;
    if (lonEl) lonEl.value = s.lon;
    const lbl = document.getElementById("map-selected-label");
    if (lbl) lbl.textContent = s.name + " (" + s.lat + ", " + s.lon + ")";
  }

  function initInteractiveMap() {
    moveCardOutOfNarrowGrid();
    const el = document.getElementById("uzpaleoclim-leaflet-map");
    if (!el || typeof L === "undefined") return;

    if (!mapInstance) {
      const osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18,
        attribution: "&copy; OpenStreetMap"
      });
      const carto = L.tileLayer("https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; CARTO"
      });
      const sat = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
        maxZoom: 18,
        attribution: "&copy; Esri"
      });

      mapInstance = L.map("uzpaleoclim-leaflet-map", {
        center: [41.2, 68.5],
        zoom: 6,
        layers: [osm]
      });

      L.control.layers({
        "OpenStreetMap": osm,
        "Yengil xarita (CARTO)": carto,
        "Sun'iy yo'ldosh": sat
      }).addTo(mapInstance);

      const group = L.featureGroup().addTo(mapInstance);
      const markerMap = {};

      fetch("/api/sites_map")
        .then(r => r.json())
        .then(data => {
          const validSites = (data.sites || []).filter(s => {
            const lat = Number(s.lat);
            const lon = Number(s.lon);
            return !Number.isNaN(lat) && !Number.isNaN(lon) &&
                   lat >= 34.0 && lat <= 48.0 && lon >= 54.0 && lon <= 82.0;
          }).map(s => ({
            ...s,
            lat: Number(s.lat),
            lon: Number(s.lon)
          }));

          const badge = document.getElementById("map-count-badge");
          if (badge) badge.textContent = validSites.length + " ta yodgorlik";

          validSites.forEach(s => {
            const s1 = parseFloat(s.s1 || 0);
            const color = s1 >= 2.0 ? "#dc2626" : (s1 >= 1.2 ? "#f59e0b" : "#2563eb");
            const marker = L.circleMarker([s.lat, s.lon], {
              radius: 5.5,
              fillColor: color,
              color: "#ffffff",
              weight: 1.3,
              opacity: 1,
              fillOpacity: 0.9
            });
            const anomHtml = (s.s1 || s.s2 || s.s3)
              ? "<div style='margin-top:4px;font-size:11px;color:#334155;'>Anomaliya: <b>S1=" + (s.s1 || "-") + "</b> | <b>S2=" + (s.s2 || "-") + "</b> | <b>S3=" + (s.s3 || "-") + "</b></div>"
              : "";
            marker.bindPopup(
              "<div style='min-width:180px;font-family:system-ui,sans-serif;'>" +
              "<div style='font-weight:700;font-size:13px;color:#0f172a;'>" + s.name + "</div>" +
              "<div style='font-size:12px;color:#475569;margin-top:2px;'>Lat: <b>" + s.lat + "</b>, Lon: <b>" + s.lon + "</b></div>" +
              anomHtml +
              "</div>"
            );
            marker.on("click", () => fillFormFromSite(s));
            marker.addTo(group);
            markerMap[s.name] = marker;
          });

          if (validSites.length > 0) {
            allBounds = group.getBounds().pad(0.08);
            syncMapSize();
            mapInstance.fitBounds(allBounds);
          }

          const fitBtn = document.getElementById("map-fit-all-btn");
          if (fitBtn && allBounds) {
            fitBtn.onclick = () => {
              syncMapSize();
              mapInstance.fitBounds(allBounds);
            };
          }

          const presetEl = document.getElementById("presetSelect") || document.querySelector("select");
          if (presetEl) {
            presetEl.addEventListener("change", () => {
              const chosen = (presetEl.options[presetEl.selectedIndex]?.text || "").split("(")[0].trim();
              const m = markerMap[chosen] || markerMap[presetEl.value];
              if (m) {
                syncMapSize();
                mapInstance.setView(m.getLatLng(), 10);
                m.openPopup();
              }
            });
          }
        })
        .catch(err => {
          const badge = document.getElementById("map-count-badge");
          if (badge) badge.textContent = "Yuklashda xato";
          console.error(err);
        });
    }

    [100, 350, 800, 1500].forEach(ms => setTimeout(syncMapSize, ms));
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initInteractiveMap);
  } else {
    initInteractiveMap();
  }
  window.addEventListener("load", initInteractiveMap);
  window.addEventListener("resize", syncMapSize);
  document.addEventListener("scroll", syncMapSize, { passive: true });
})();
</script></script>

      </div>
    </div>
  </div>

  <div id="outputArea" style="display:none;">
    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <h3 id="resTitle" style="margin:0; font-size:16px;"></h3>
        <div id="downloadLinks"></div>
      </div>
      <div class="kpi-row" id="kpiRow"></div>
      <div class="charts">
        <div class="chart-box">
          <div class="chart-title" data-t="ch1_t">1. Havo T (°C) va Real his qilinadigan T (°C)</div>
          <svg id="tempChart" viewBox="0 0 420 185" width="100%"></svg>
        </div>
        <div class="chart-box">
          <div class="chart-title" data-t="ch2_t">2. Yog'ingarchilik (mm) va Daryo oqimi (m³/s)</div>
          <svg id="precipChart" viewBox="0 0 420 185" width="100%"></svg>
        </div>
        <div class="chart-box">
          <div class="chart-title" data-t="ch3_t">3. Fasllar: Yoz Max (°C) va Qish Min (°C)</div>
          <svg id="seasonChart" viewBox="0 0 420 185" width="100%"></svg>
        </div>
      </div>
      <div class="tabs">
        <button class="tab-btn active" id="btnTab1" onclick="switchTab(1)" data-t="tab1">Top-3 ML Ansambl va Agroekologiya</button>
        <button class="tab-btn" id="btnTab2" onclick="switchTab(2)" data-t="tab2">4 Fasl: T_min / T_o'rt / T_max</button>
        <button class="tab-btn" id="btnTab3" onclick="switchTab(3)" data-t="tab3">Ikkala jadvalni birga ko'rish</button>
      </div>
      <div id="tab1Wrap" style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th data-t="th_yr">Yil (CE)</th><th>RF T</th><th>GBR T</th><th>GPR T</th>
              <th data-t="th_ens">Ansambl T (±σ)</th><th data-t="th_feels">Real his qil. T</th>
              <th data-t="th_p">Yog'in (mm)</th><th data-t="th_q">Daryo Q</th><th data-t="th_crop">Eng mos ekin</th>
            </tr>
          </thead>
          <tbody id="mlTable"></tbody>
        </table>
      </div>
      <div id="tab2Wrap" style="overflow-x:auto; display:none; margin-top:14px;">
        <table>
          <thead>
            <tr>
              <th data-t="th_yr">Yil (CE)</th>
              <th data-t="th_w">Qish (Min / O'rt / Max)</th>
              <th data-t="th_sp">Bahor (Min / O'rt / Max)</th>
              <th data-t="th_su">Yoz (Min / O'rt / Max)</th>
              <th data-t="th_au">Kuz (Min / O'rt / Max)</th>
            </tr>
          </thead>
          <tbody id="seasonTable"></tbody>
        </table>
      </div>
    </div>
  </div>

    <div class="card" id="anomalyDetectorCard" style="border-top:4px solid #dc2626;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;" data-t="anom_title">Alohida Iqlimiy va Gidrologik Anomaliyalar (Anomaly Detection)</h3>
      <span style="font-size:12px; background:#fee2e2; color:#991b1b; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="anom_badge">Extremes &amp; Outliers</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;" data-t="anom_desc">
      Tanlangan yillar oralig‘ida kutilmagan sovuq qish, anomal issiq yoz, yog‘in yoki daryo oqimining keskin og‘ishi hamda ML noaniqligi yuqori bo‘lgan yillarni avtomatik ajratib ko‘rsatadi:
    </p>
    <div id="anomalyListBox" style="display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap:10px;">
      <div style="font-size:12.5px; color:#64748b; font-style:italic;" data-t="anom_wait">Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.</div>
    </div>
  </div>

  <div class="card" id="aiArticleBotCard" style="border-top:4px solid #1d4ed8;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;">AI Tahlil &amp; Ilmiy Maqolalar Boti (Bepul)</h3>
      <span style="font-size:12px; background:#dbeafe; color:#1e40af; padding:3px 10px; border-radius:12px; font-weight:600;">OpenAlex + Local Paleo AI</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;">
      Tanlangan yodgorlik va hisob-kitob natijalari asosida qisqa tahliliy xulosa tuzadi hamda shu joy va paleoiqlim/arxeologiya mavzusidagi maqolalarga havolalar beradi:
    </p>
    <div style="display:grid; grid-template-columns: 2fr 1fr auto; gap:10px; align-items:end; margin-bottom:12px;">
      <div>
        <label>Savol yoki qo‘shimcha kalit so‘z (ixtiyoriy)</label>
        <input id="botQueryInput" placeholder="Masalan: ceramics, irrigation, pollen, Fergana, Sogd...">
      </div>
      <div>
        <label>Mavzu yo‘nalishi</label>
        <select id="botTopicSelect">
          <option value="archaeology paleoclimate">Arxeologiya va Paleoiqlim</option>
          <option value="archaeobotany agriculture irrigation">Arxeobotanika, Dehqonchilik va Sug‘orish</option>
          <option value="geoarchaeology paleohydrology">Geoarxeologiya va Gidrologiya</option>
        </select>
      </div>
      <div>
        <button type="button" onclick="runFreeAiBot()" id="botRunBtn" style="width:auto; background:#1d4ed8; padding:10px 18px;">Tahlil va Maqolalar</button>
      </div>
    </div>
    <div id="botOutputBox" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:14px 16px; font-size:13px; color:#1e293b; line-height:1.6;">
      <em>Tahlil natijasi chiqqach, ushbu tugmani bosing yoki avtomatik tahlil va maqolalar ro‘yxatini ko‘ring.</em>
    </div>
  </div>

<div class="card">
    <h3 style="margin:0 0 6px 0; font-size:16px;" data-t="cmp_t">Vohalararo Qiyosiy Tahlil (Barcha yodgorliklar ro'yxati va barcha aspektlar bo'yicha)</h3>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;" data-t="cmp_d">Yuqoridagi ro'yxat kabi istalgan yodgorlikni tanlab qo'shing (Boshlanish, Tugash va Qadam yillari yuqoridagi paneldan olinadi):</p>
    <div style="display:grid; grid-template-columns: 2fr 1fr 1fr; gap:10px; align-items:end; margin-bottom:12px;">
      <div>
        <label data-t="lbl_cmpsel">Yodgorlikni tanlang (To'liq ro'yxat)</label>
        <select id="cmpSiteSelect">__OPTIONS_HTML__</select>
      </div>
      <div><button type="button" onclick="addSiteToCompare()" style="background:#334155;" data-t="btn_add">+ Ro'yxatga qo'shish</button></div>
      <div><button type="button" onclick="runCompare()" id="cmpBtn" style="background:#0f766e;" data-t="btn_cmp">Tanlanganlarni Solishtirish</button></div>
    </div>
    <div id="selectedChips" style="display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px;"></div>
    <div id="compareResultArea" style="display:none; margin-top:16px; border-top:1px solid #e2e8f0; padding-top:14px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
        <b id="cmpTitle" style="font-size:15px;"></b>
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <label style="margin:0;" data-t="lbl_m1">1-Grafik aspekti:</label>
          <select id="metricLeft" onchange="redrawCompareCharts()" style="width:auto;">
            <option value="T" data-t="m_t">O'rtacha Havo Harorati (°C)</option>
            <option value="Feels" data-t="m_feels">Real his qilinadigan T (°C)</option>
            <option value="YozMax" data-t="m_ymax">Yozgi Maksimal T (°C)</option>
            <option value="QishMin" data-t="m_wmin">Qishki Minimal T (°C)</option>
            <option value="BahorMean" data-t="m_sp">Bahorgi O'rtacha T (°C)</option>
            <option value="KuzMean" data-t="m_au">Kuzgi O'rtacha T (°C)</option>
          </select>
          <label style="margin:0;" data-t="lbl_m2">2-Grafik aspekti:</label>
          <select id="metricRight" onchange="redrawCompareCharts()" style="width:auto;">
            <option value="P" data-t="m_p">Yillik Yog'ingarchilik (mm)</option>
            <option value="Q" data-t="m_q">Daryo Suv Sarfi (m³/s)</option>
            <option value="YozMax" data-t="m_ymax">Yozgi Maksimal T (°C)</option>
            <option value="QishMin" data-t="m_wmin">Qishki Minimal T (°C)</option>
          </select>
          <span id="cmpDownloads"></span>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:14px;">
        <div class="chart-box"><div class="chart-title" id="cmpLeftTitle">1-Aspekt</div><svg id="cmpTempSvg" viewBox="0 0 460 195" width="100%"></svg></div>
        <div class="chart-box"><div class="chart-title" id="cmpRightTitle">2-Aspekt</div><svg id="cmpPrecipSvg" viewBox="0 0 460 195" width="100%"></svg></div>
      </div>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th data-t="ct_site">Yodgorlik</th><th data-t="ct_soil">Tuproq boniteti</th><th data-t="ct_t">O'rtacha Havo T</th>
              <th data-t="ct_feels">His qilinadigan T</th><th data-t="ct_w">Qish (Min / O'rt)</th><th data-t="ct_sp">Bahor O'rt</th>
              <th data-t="ct_su">Yoz (O'rt / Max)</th><th data-t="ct_au">Kuz O'rt</th><th data-t="ct_p">Yillik Yog'in</th>
              <th data-t="ct_q">Daryo Oqimi</th><th data-t="ct_crop">Dominant Ekin</th>
            </tr>
          </thead>
          <tbody id="cmpTableBody"></tbody>
        </table>
      </div>
    </div>
  </div>

    <div class="card" id="allResultsExportCard" style="border-top:4px solid #7c3aed;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;" data-t="exp_title">Barcha Erishilgan Natijalarni Eksport Qilish (All Results Export)</h3>
      <span style="font-size:12px; background:#ede9fe; color:#5b21b6; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="exp_badge">CSV • HTML • JSON</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;" data-t="exp_desc">
      Joriy sessiyada hisoblangan ML ansambl, 4 fasl ekstremumlari, vohalararo qiyosiy tahlil, anomaliyalar va bot tahlili natijalarini yuklab oling:
    </p>
    <div id="exportStatusSummary" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px 12px; font-size:12.5px; color:#334155; margin-bottom:12px;">
      <em>Hozircha yuklangan natijalar holati tekshirilmoqda...</em>
    </div>
    <div id="allExportButtons" style="display:flex; flex-wrap:wrap; gap:10px; align-items:center;">
      <button type="button" onclick="exportAllResultsPdf()" style="width:auto; background:#be123c; padding:9px 16px;" data-t="btn_exp_pdf">PDF Qilib Eksport Qilish</button>
      <button type="button" onclick="downloadFullSessionJson()" style="width:auto; background:#7c3aed; padding:9px 16px;" data-t="btn_exp_json">Barcha Natijalarni JSON Qilib Yuklash</button>
      <button type="button" onclick="refreshExportPanel()" style="width:auto; background:#334155; padding:9px 14px;" data-t="btn_exp_ref">Holatni Yangilash</button>
      <span id="exportFileLinks" style="display:flex; flex-wrap:wrap; gap:8px;"></span>
    </div>
  </div>

<div class="card">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px;" data-t="fb_title">Ma’lumotlarni Boyitish Bo‘yicha Takliflar va Izohlar</h3>
      <span style="font-size:12px; background:#fef3c7; color:#92400e; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="fb_badge">O‘quv-Amaliyot Hamkorligi</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:13px; color:#475569;" data-t="fb_desc">Yangi arxeologik yodgorlik koordinatalari, mahalliy tuproq/gidrologiya ma’lumotlari yoki platformani takomillashtirish bo‘yicha takliflaringizni qoldiring:</p>
    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-bottom:10px;">
      <div>
        <label data-t="lbl_author">Ismingiz / Lavozimingiz</label>
        <input id="fbAuthor" placeholder="Masalan: Tadqiqotchi / Talaba">
      </div>
      <div>
        <label data-t="lbl_cat">Taklif yo‘nalishi</label>
        <select id="fbCategory">
          <option value="Yangi yodgorlik qo‘shish" data-t="cat_1">Yangi arxeologik yodgorlik koordinatasi</option>
          <option value="Paleoiqlim va Proksi ma’lumotlar" data-t="cat_2">Paleoiqlim / Daraxt halqalari / Palinologiya</option>
          <option value="Tuproq va Daryo havzasi" data-t="cat_3">Tuproq boniteti va Suv resurslari</option>
          <option value="Interfeys va Tahlil metodikasi" data-t="cat_4">Interfeys va Tahlil metodikasi bo‘yicha taklif</option>
        </select>
      </div>
    </div>
    <div style="margin-bottom:10px;">
      <label data-t="lbl_text">Taklif yoki izoh matni</label>
      <textarea id="fbText" rows="3" placeholder="Ma’lumotlarni boyitish bo‘yicha fikr va takliflaringizni shu yerga yozing..."></textarea>
    </div>
    <button type="button" onclick="submitFeedback()" id="fbBtn" style="width:auto; background:#1d4ed8; padding:9px 18px;" data-t="btn_save_fb">Taklifni Saqlash</button>
    <div id="fbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>
  </div>
</div>

<script>
const PRESETS = __PRESETS_JSON__;
let currentLang = localStorage.getItem("uzpaleoclim_lang") || "uz";

const I18N = {
  uz: {
    anom_badge: "Ekstremal Qiymatlar va Chetlanishlar",
    anom_title: "Alohida Iqlimiy va Gidrologik Anomaliyalar (Anomaly Detection)",
    anom_desc: "Tanlangan yillar oralig‘ida kutilmagan sovuq qish, anomal issiq yoz, yog‘in yoki daryo oqimining keskin og‘ishi hamda ML noaniqligi yuqori bo‘lgan yillarni avtomatik ajratib ko‘rsatadi:",
    anom_wait: "Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.",
    exp_badge: "CSV • HTML • JSON",
    exp_title: "Barcha Erishilgan Natijalarni Eksport Qilish (All Results Export)",
    exp_desc: "Joriy sessiyada hisoblangan ML ansambl, 4 fasl ekstremumlari, vohalararo qiyosiy tahlil, anomaliyalar va bot tahlili natijalarini yuklab oling:",
    btn_exp_json: "Barcha Natijalarni JSON Qilib Yuklash",
    btn_exp_pdf: "PDF Qilib Eksport Qilish",
    btn_exp_ref: "Holatni Yangilash",
    notice_lbl: "O‘quv-Amaliyot Loyihasi Eslatmasi:",
    notice_txt: "Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti) doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.",
    badge: "O‘zbekiston Arxeologiyasi va Paleoiqlim Tadqiqotlari Uchun",
    hero_title: "UzPaC — O‘zbekiston Yodgorliklari Uchun Paleoiqlim va Agroekologiya Platformasi",
    hero_desc: "Ushbu ilmiy-tahliliy tizim Markaziy Osiyo paleoiqlim arxivlari (g‘or speleotemlari, Tyan-Shan daraxt halqalari, Guliya muz o‘zagi, quyosh va vulqon faolligi) hamda sun’iy intellekt ansambli yordamida O‘zbekistonning qadimgi shahriston va manzilgohlari uchun yillik va 4 fasllik iqlim, suv resurslari hamda qishloq xo‘jaligi hosildorligini qayta tiklaydi.",
    btn_launch: "Tahlil Platformasiga O‘tish →",
    btn_sources: "Ochiq Ma’lumot Manbalari (10 ta) →",
    f1_t: "1. Multi-Proxy & Top-3 ML Ansambl",
    f1_d: "Random Forest, Gradient Boosting va Gaussian Process algoritmlari asosida o‘rtacha havo harorati (±σ aniqlik bilan) va real his qilinadigan haroratni hisoblaydi.",
    f2_t: "2. 4 Fasl Extremum Rekonstruksiyasi",
    f2_d: "ERA5-Land bazasi asosida Qish, Bahor, Yoz va Kuz fasllari uchun minimal (T_min), o‘rtacha va maksimal (T_max) harorat hamda issiq/sovuq to‘lqinlarni modellashtiradi.",
    f3_t: "3. Self-Healing Tuproq & Daryo Havzasi",
    f3_d: "ISRIC SoilGrids 2.0 tuproq boniteti (0–100) va GloFAS daryo suv sarfi (m³/s) hamda FAO EcoCrop bo‘yicha bug‘doy, arpa, tariq va paxta mosligini baholaydi.",
    f4_t: "4. Ochiq Yodgorliklar Bazasi & Qiyoslash",
    f4_d: "OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.",
    wfb_title: "Komment va Izohlar (Ma’lumotlarni Boyitish Bo‘yicha Takliflar)",
    wfb_badge: "O‘quv-Amaliyot Platformasi",
    wfb_desc: "Ushbu o‘quv-amaliyot loyihasi bo‘yicha fikrlaringiz, yangi yodgorlik koordinatalari yoki ma’lumotlarni boyitish bo‘yicha komment yozib qoldiring:",
    lbl_author: "Ismingiz / Lavozimingiz",
    lbl_wcat: "Mavzu / Yo‘nalish",
    cat_w1: "Umumiy komment va baholash",
    cat_w2: "Yangi arxeologik yodgorlik qo‘shish",
    cat_w3: "Paleoiqlim va arxeobotanik ma’lumotlar",
    cat_w4: "Texnik va ilmiy taklif",
    lbl_wtext: "Komment / Izoh matni",
    btn_wfb: "Komment Qoldirish",
    empty_fb: "Hozircha kommentlar yozilmagan. Birinchi bo‘lib fikr qoldiring!",
    src_page_t: "Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)",
    src_page_d: "Har bir manba kartochkasini bosing — batafsil ilmiy tavsif va rasmiy bazaga to‘g‘ridan-to‘g‘ri havola (Direct Link) ochiladi",
    btn_home: "← Bosh sahifa",
    btn_to_an: "Tahlil Platformasi →",
    btn_back_src: "← Barcha manbalarga qaytish",
    ss_meth_t: "Ilmiy Tavsif va Metodologiya",
    ss_role_t: "UZPALEOCLIM TIZIMIDAGI VAZIFASI VA QO‘LLANILISHI",
    ss_links_t: "Rasmiy Ilmiy Arxiv va To‘g‘ridan-to‘g‘ri Havolalar (Direct Links)",
    card_link_lbl: "Batafsil va Link →",
    an_title: "UzPaC — Yagona Paleoiqlim, 4 Fasl va Agroekologiya Platformasi",
    an_sub: "Multi-Proxy (Speleotem + Tyan-Shan daraxt halqalari + Guliya muz o'zagi + Quyosh/Vulqon) • Top-3 ML Ansambl • ERA5-Land 4 Fasl • Self-Healing SoilGrids & GloFAS",
    btn_welcome: "← Tanishuv sahifasi",
    lbl_preset: "O'zbekiston yodgorligi (Preset)",
    lbl_name: "Joy nomi",
    lbl_lat: "Kenglik (Lat °N)",
    lbl_lon: "Uzunlik (Lon °E)",
    lbl_start: "Boshlanish (CE)",
    lbl_end: "Tugash (CE)",
    lbl_step: "Qadam (yil)",
    btn_run: "Barchasini Hisoblash",
    ch1_t: "1. Havo T (°C) va Real his qilinadigan T (°C)",
    ch2_t: "2. Yog'ingarchilik (mm) va Daryo oqimi (m³/s)",
    ch3_t: "3. Fasllar: Yoz Max (°C) va Qish Min (°C)",
    tab1: "Top-3 ML Ansambl va Agroekologiya",
    tab2: "4 Fasl: T_min / T_o'rt / T_max",
    tab3: "Ikkala jadvalni birga ko'rish",
    th_yr: "Yil (CE)", th_ens: "Ansambl T (±σ)", th_feels: "Real his qil. T", th_p: "Yog'in (mm)", th_q: "Daryo Q", th_crop: "Eng mos ekin",
    th_w: "Qish (Min / O'rt / Max)", th_sp: "Bahor (Min / O'rt / Max)", th_su: "Yoz (Min / O'rt / Max)", th_au: "Kuz (Min / O'rt / Max)",
    cmp_t: "Vohalararo Qiyosiy Tahlil (Barcha yodgorliklar ro'yxati va barcha aspektlar bo'yicha)",
    cmp_d: "Yuqoridagi ro'yxat kabi istalgan yodgorlikni tanlab qo'shing (Boshlanish, Tugash va Qadam yillari yuqoridagi paneldan olinadi):",
    lbl_cmpsel: "Yodgorlikni tanlang (To'liq ro'yxat)",
    btn_add: "+ Ro'yxatga qo'shish",
    btn_cmp: "Tanlanganlarni Solishtirish",
    lbl_m1: "1-Grafik aspekti:", lbl_m2: "2-Grafik aspekti:",
    m_t: "O'rtacha Havo Harorati (°C)", m_feels: "Real his qilinadigan T (°C)", m_ymax: "Yozgi Maksimal T (°C)",
    m_wmin: "Qishki Minimal T (°C)", m_sp: "Bahorgi O'rtacha T (°C)", m_au: "Kuzgi O'rtacha T (°C)",
    m_p: "Yillik Yog'ingarchilik (mm)", m_q: "Daryo Suv Sarfi (m³/s)",
    ct_site: "Yodgorlik", ct_soil: "Tuproq boniteti", ct_t: "O'rtacha Havo T", ct_feels: "His qilinadigan T",
    ct_w: "Qish (Min / O'rt)", ct_sp: "Bahor O'rt", ct_su: "Yoz (O'rt / Max)", ct_au: "Kuz O'rt",
    ct_p: "Yillik Yog'in", ct_q: "Daryo Oqimi", ct_crop: "Dominant Ekin",
    fb_title: "Ma’lumotlarni Boyitish Bo‘yicha Takliflar va Izohlar",
    fb_badge: "O‘quv-Amaliyot Hamkorligi",
    fb_desc: "Yangi arxeologik yodgorlik koordinatalari, mahalliy tuproq/gidrologiya ma’lumotlari yoki platformani takomillashtirish bo‘yicha takliflaringizni qoldiring:",
    lbl_cat: "Taklif yo‘nalishi",
    cat_1: "Yangi arxeologik yodgorlik koordinatasi",
    cat_2: "Paleoiqlim / Daraxt halqalari / Palinologiya",
    cat_3: "Tuproq boniteti va Suv resurslari",
    cat_4: "Interfeys va Tahlil metodikasi bo‘yicha taklif",
    lbl_text: "Taklif yoki izoh matni",
    btn_save_fb: "Taklifni Saqlash",
    ph_author: "Ismingizni kiriting...",
    ph_wtext: "Kommentingizni shu yerga yozing...",
    ph_fbauthor: "Masalan: Tadqiqotchi / Talaba",
    ph_fbtext: "Ma’lumotlarni boyitish bo‘yicha fikr va takliflaringizni shu yerga yozing...",
    auth_lbl: "Muallif / Tadqiqotchi:",
    auth_role: "Arxeometriya, Paleoiqlim va Agroekologiya (O‘quv-Amaliyot Loyihasi)",
    auth_note: "UzPaC • Ochiq Ilmiy va O‘quv-Amaliyot Platformasi",
    ack_title: "Ma’lumot Manbalari Tashkilotlari (Acknowledgments)",
    ack_sub: "Ochiq ilmiy ma’lumotlar uchun minnatdorchilik"
  },
  en: {
    anom_badge: "Extremes & Outliers",
    anom_title: "Distinct Climatic & Hydrological Anomalies (Anomaly Detection)",
    anom_desc: "Automatically highlights years in the selected range with unexpected cold winters, anomalous hot summers, sharp deviations in precipitation or river flow, and high ML uncertainty.",
    anom_wait: "Anomalies are detected automatically once the analysis is complete.",
    exp_badge: "CSV • HTML • JSON",
    exp_title: "Export All Results",
    exp_desc: "Download the ML ensemble, 4-season extremes, cross-site comparison, anomalies and bot analysis results computed in the current session:",
    btn_exp_json: "Export All Results as JSON",
    btn_exp_pdf: "Export as PDF",
    btn_exp_ref: "Refresh Status",
    notice_lbl: "Educational & Research Practice Notice:",
    notice_txt: "This web platform was developed as an educational and research practice project in archaeometry, paleoclimate, and agroecology; suggestions to enrich the database are welcome.",
    badge: "For Uzbekistan Archaeology & Paleoclimate Research",
    hero_title: "UzPaC — Paleoclimate & Agroecology Platform for Uzbekistan Sites",
    hero_desc: "This analytical system reconstructs annual and 4-season climate, water resources, and agricultural productivity for ancient cities and settlements of Uzbekistan using Central Asian paleoclimate archives (cave speleothems, Tien Shan tree rings, Guliya ice core, solar and volcanic forcing) and a machine learning ensemble.",
    btn_launch: "Launch Analysis Platform →",
    btn_sources: "Open Data Sources (10) →",
    f1_t: "1. Multi-Proxy & Top-3 ML Ensemble",
    f1_d: "Computes mean air temperature (with ±σ uncertainty) and apparent feels-like temperature using Random Forest, Gradient Boosting, and Gaussian Process models.",
    f2_t: "2. 4-Season Extremes Reconstruction",
    f2_d: "Models minimum (T_min), mean, and maximum (T_max) temperatures along with heatwaves and cold spells across Winter, Spring, Summer, and Autumn based on ERA5-Land.",
    f3_t: "3. Self-Healing Soil & River Basin",
    f3_d: "Evaluates ISRIC SoilGrids 2.0 soil fertility scores (0–100), GloFAS river discharge (m³/s), and FAO EcoCrop suitability for wheat, barley, millet, and cotton.",
    f4_t: "4. Open Sites Database & Multi-Site Comparison",
    f4_d: "Selects multiple oases from Uzbekistan's archaeological sites loaded via OpenStreetMap and Wikidata to compare all climatic and agro-ecological metrics side by side.",
    wfb_title: "Comments & Suggestions (Enriching Dataset & Methodology)",
    wfb_badge: "Educational Practice Platform",
    wfb_desc: "Leave your feedback on this educational practice project, new archaeological site coordinates, or suggestions to enrich the dataset:",
    lbl_author: "Your Name / Affiliation",
    lbl_wcat: "Topic / Category",
    cat_w1: "General Comment & Review",
    cat_w2: "Add New Archaeological Site",
    cat_w3: "Paleoclimate & Archaeobotanical Data",
    cat_w4: "Technical & Scientific Suggestion",
    lbl_wtext: "Comment / Suggestion Text",
    btn_wfb: "Post Comment",
    empty_fb: "No comments posted yet. Be the first to leave feedback!",
    src_page_t: "Open Scientific Data Sources Used in UzPaC",
    src_page_d: "Click any source card to open a dedicated page with detailed scientific methodology and direct links to official repositories",
    btn_home: "← Home",
    btn_to_an: "Analysis Platform →",
    btn_back_src: "← Back to All Sources",
    ss_meth_t: "Scientific Description & Methodology",
    ss_role_t: "ROLE & APPLICATION IN UZPALEOCLIM",
    ss_links_t: "Official Scientific Archives & Direct Links",
    card_link_lbl: "Details & Direct Link →",
    an_title: "UzPaC — Unified Paleoclimate, 4-Season & Agroecology Platform",
    an_sub: "Multi-Proxy (Speleothems + Tien Shan Tree Rings + Guliya Ice Core + Solar/Volcanic) • Top-3 ML Ensemble • ERA5-Land 4 Seasons • Self-Healing SoilGrids & GloFAS",
    btn_welcome: "← Welcome Page",
    lbl_preset: "Uzbekistan Archaeological Site (Preset)",
    lbl_name: "Site Name",
    lbl_lat: "Latitude (Lat °N)",
    lbl_lon: "Longitude (Lon °E)",
    lbl_start: "Start Year (CE)",
    lbl_end: "End Year (CE)",
    lbl_step: "Step (years)",
    btn_run: "Run Full Analysis",
    ch1_t: "1. Air Temp (°C) & Apparent Feels-Like Temp (°C)",
    ch2_t: "2. Precipitation (mm) & River Discharge (m³/s)",
    ch3_t: "3. Seasons: Summer Max (°C) & Winter Min (°C)",
    tab1: "Top-3 ML Ensemble & Agroecology",
    tab2: "4 Seasons: T_min / T_mean / T_max",
    tab3: "View Both Tables Together",
    th_yr: "Year (CE)", th_ens: "Ensemble T (±σ)", th_feels: "Feels-Like T", th_p: "Precip (mm)", th_q: "River Q", th_crop: "Best Crop",
    th_w: "Winter (Min / Mean / Max)", th_sp: "Spring (Min / Mean / Max)", th_su: "Summer (Min / Mean / Max)", th_au: "Autumn (Min / Mean / Max)",
    cmp_t: "Cross-Oasis Comparative Analysis (All Sites & All Climate/Agro Aspects)",
    cmp_d: "Select and add any archaeological site from the full list below (Start, End, and Step years are taken from the top panel):",
    lbl_cmpsel: "Select Archaeological Site (Full List)",
    btn_add: "+ Add to List",
    btn_cmp: "Compare Selected Sites",
    lbl_m1: "Chart 1 Metric:", lbl_m2: "Chart 2 Metric:",
    m_t: "Mean Air Temperature (°C)", m_feels: "Apparent Feels-Like T (°C)", m_ymax: "Summer Maximum T (°C)",
    m_wmin: "Winter Minimum T (°C)", m_sp: "Spring Mean T (°C)", m_au: "Autumn Mean T (°C)",
    m_p: "Annual Precipitation (mm)", m_q: "River Discharge (m³/s)",
    ct_site: "Site", ct_soil: "Soil Fertility", ct_t: "Mean Air T", ct_feels: "Feels-Like T",
    ct_w: "Winter (Min / Mean)", ct_sp: "Spring Mean", ct_su: "Summer (Mean / Max)", ct_au: "Autumn Mean",
    ct_p: "Annual Precip", ct_q: "River Discharge", ct_crop: "Dominant Crop",
    fb_title: "Suggestions & Comments for Enriching Data",
    fb_badge: "Academic Practice Collaboration",
    fb_desc: "Submit new archaeological site coordinates, local soil/hydrology data, or methodological suggestions:",
    lbl_cat: "Suggestion Category",
    cat_1: "New Archaeological Site Coordinates",
    cat_2: "Paleoclimate / Tree Rings / Palynology",
    cat_3: "Soil Fertility & Water Resources",
    cat_4: "Interface & Analytical Methodology Suggestion",
    lbl_text: "Suggestion or Comment Text",
    btn_save_fb: "Save Suggestion",
    ph_author: "Enter your name...",
    ph_wtext: "Write your comment or suggestion here...",
    ph_fbauthor: "e.g., Researcher / Student",
    ph_fbtext: "Write your suggestions to enrich the dataset here...",
    auth_lbl: "Author / Researcher:",
    auth_role: "Archaeometry, Paleoclimate & Agroecology (Educational Practice)",
    auth_note: "UzPaC • Open-Source Research & Educational Practice",
    ack_title: "Data Provider Organizations (Acknowledgments)",
    ack_sub: "Gratitude for open scientific datasets"
  }
};

const OPEN_SOURCES_DATA = [
  {
    color: "#1d4ed8",
    uz: {
      tag: "Paleo-Proksi • NOAA NCEI",
      title: "1. Markaziy Osiyo G‘or Speleotemlari (δ¹⁸O va δ¹³C)",
      short: "Kesang va Tonnelnaya g‘orlari stalagmit izotop yozuvlari asosida so‘nggi ming yilliklardagi yog‘ingarchilik rejimi va g‘arbiy havo oqimlari namligini tiklaydi.",
      desc: "Karst g‘orlaridagi stalagmitlarning kislorod (δ¹⁸O) va uglerod (δ¹³C) izotoplari yuqori xronologik (U-Th) aniqlikda mintaqadagi namgarchilik, bug‘lanish va g‘arbiy siklonlar (Westerlies) faolligini ko‘rsatadi.",
      role: "Yillik yog‘ingarchilik anomaliyalari (mm) va nam/qurg‘oqchil davrlar indeksini kalibrlashda asosiy proksi sifatida ishlatiladi."
    },
    en: {
      tag: "Paleo-Proxy • NOAA NCEI",
      title: "1. Central Asian Cave Speleothems (δ¹⁸O & δ¹³C)",
      short: "Reconstructs multi-millennial precipitation regimes and Westerlies moisture dynamics from Kesang and Tonnelnaya cave stalagmite isotope records.",
      desc: "Oxygen (δ¹⁸O) and carbon (δ¹³C) isotopes from U-Th dated stalagmites capture long-term hydroclimate variability, moisture balance, and Westerlies storm-track intensity across Central Asia.",
      role: "Calibrates annual precipitation anomalies (mm) and wet/dry multi-decadal phases."
    },
    links: [
      { label: "NOAA Speleothem Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/speleothem" },
      { label: "Kesang Cave δ¹⁸O Dataset ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/study/13163" }
    ]
  },
  {
    color: "#059669",
    uz: {
      tag: "Dendroxronologiya • ITRDB",
      title: "2. Tyan-Shan va Pomir Daraxt Halqalari",
      short: "Qadimgi archa va qoraqarag‘ay daraxtlarining yillik halqa kengligi master-xronologiyalari orqali vegetatsiya davri harorati va qurg‘oqchilik indekslarini aniqlaydi.",
      desc: "ITRDB master-xronologiyalari Tyan-Shan va Pomir-Oloy tog‘laridagi ko‘p asrlik archa va qoraqarag‘ay daraxtlari orqali har bir yil uchun aniq harorat va namlik signalini beradi.",
      role: "Yillik va yozgi harorat tebranishlarini hamda qurg‘oqchilik yillarini 1 yillik aniqlikda rekonstruksiya qiladi."
    },
    en: {
      tag: "Dendrochronology • ITRDB",
      title: "2. Tien Shan & Pamir Tree-Ring Chronologies",
      short: "Determines growing-season temperatures and drought indices using ancient juniper and spruce master ring-width chronologies.",
      desc: "ITRDB master chronologies from ancient Juniperus and Schrenk spruce stands in the Tien Shan and Pamir-Alay ranges preserve annual-resolution thermal and drought signals.",
      role: "Reconstructs annual and warm-season temperature fluctuations and severe drought years at 1-year resolution."
    },
    links: [
      { label: "ITRDB / NOAA Tree-Ring Database ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring" },
      { label: "PAGES 2k Central Asia Portal ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/" }
    ]
  },
  {
    color: "#0284c7",
    uz: {
      tag: "Glatsiologiya • NOAA Ice Core",
      title: "3. Guliya Muz O‘zagi (Guliya Ice Core)",
      short: "Yuqori tog‘ muzliklaridagi kislorod izotoplari (δ¹⁸O) va aerozol qatlamlari yordamida uzoq davrli mintaqaviy sovish va isish bosqichlarini kalibrlaydi.",
      desc: "Guliya muzlik gumbazidan (6200 m) olingan muz o‘zagi kislorod izotoplari (δ¹⁸O) va chang qatlamlari Markaziy Osiyo baland tog‘ atmosferasidagi termik o‘zgarishlarni aks ettiradi.",
      role: "Uzoq davrli harorat trendlarini me’yorlashtirish uchun xizmat qiladi."
    },
    en: {
      tag: "Glaciology • NOAA Ice Core",
      title: "3. Guliya Ice Core (Western Kunlun / Tibet)",
      short: "Calibrates long-term regional cooling and warming epochs via high-altitude glacial δ¹⁸O isotopes and dust layers.",
      desc: "Extracted at 6,200 m elevation on the Guliya ice cap, this ice core provides high-altitude atmospheric δ¹⁸O and aerosol records reflecting broad Central Asian thermal regimes.",
      role: "Normalizes centennial-scale thermal trends across historical climate epochs."
    },
    links: [
      { label: "NOAA Ice Core Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/ice-core" },
      { label: "Guliya Ice Core δ¹⁸O Dataset ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/study/14116" }
    ]
  },
  {
    color: "#d97706",
    uz: {
      tag: "Astronomik & Vulqon • Sigl et al.",
      title: "4. Quyosh Radiatsiyasi (TSI) va Vulqon Aerozollari",
      short: "Tarixiy yirik vulqon otilishlari (jumladan 536 CE «vulqon qishi») va quyosh faolligi sikllarining keskin harorat pasayishiga ta’sirini modellashtiradi.",
      desc: "Stratosferik vulqon sulfat aerozollari (eVolv2k / Sigl et al.) va quyosh nurlanishi (TSI) rekonstruksiyalari keskin sovish va qurg‘oqchilikni modellashtiradi.",
      role: "536–545 CE kabi yirik vulqon otilishlari davridagi keskin harorat tushishini ML ansambliga kiritadi."
    },
    en: {
      tag: "Solar & Volcanic • Sigl et al.",
      title: "4. Total Solar Irradiance (TSI) & Volcanic Aerosols",
      short: "Models abrupt cooling triggered by major historical eruptions (including the 536 CE volcanic winter) and solar activity cycles.",
      desc: "Stratospheric volcanic sulfate aerosol forcing (eVolv2k / Sigl et al.) and solar irradiance reconstructions quantify radiative perturbations causing sudden multi-year cooling.",
      role: "Injects volcanic cooling spikes (e.g., 536–545 CE) with ±σ uncertainty into the ML ensemble."
    },
    links: [
      { label: "NOAA Solar Variability Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/solar-variability" },
      { label: "eVolv2k Volcanic Dataset ↗", url: "https://doi.pangaea.de/10.1594/PANGAEA.871249" }
    ]
  },
  {
    color: "#7c3aed",
    uz: {
      tag: "Iqlim Bazasi • Copernicus ECMWF",
      title: "5. ERA5-Land Kunlik va Oylik Reanaliz (1950–2024)",
      short: "Har bir yodgorlik koordinatasi uchun zamonaviy bazaviy harorat (T_min, T_o‘rt, T_max), shamol va yog‘ingarchilik etaloni sifatida xizmat qiladi.",
      desc: "ECMWF Copernicus tomonidan yaratilgan ERA5-Land (~9 km) yer yuzasi harorati, yog‘ingarchilik va shamol tezligining ishonchli reanaliz bazasidir.",
      role: "Har bir yodgorlik uchun zamonaviy bazaviy va 4 fasllik T_min / T_max etalonini beradi."
    },
    en: {
      tag: "Climate Baseline • Copernicus ECMWF",
      title: "5. ERA5-Land Daily & Monthly Reanalysis (1950–2024)",
      short: "Provides modern baseline temperature (T_min, T_mean, T_max), wind, and precipitation calibration for each site coordinate.",
      desc: "Produced by ECMWF Copernicus at ~9 km spatial resolution, ERA5-Land offers consistent land-surface climate variables.",
      role: "Supplies site-specific modern climatology baselines and 4-season T_min / T_max extremes via Open-Meteo API."
    },
    links: [
      { label: "Copernicus ERA5-Land ↗", url: "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land" },
      { label: "Open-Meteo ERA5 API ↗", url: "https://open-meteo.com/en/docs/historical-weather-api" }
    ]
  },
  {
    color: "#0f766e",
    uz: {
      tag: "Tuproq & Gidrologiya • ISRIC / GloFAS",
      title: "6. SoilGrids 2.0 va GloFAS Daryo Oqimi API",
      short: "ISRIC SoilGrids (250 m) orqali tuproq gumusi (SOC), loy/qum tarkibi va pH darajasini; GloFAS 3×3 tarmog‘i orqali daryo oqimini baholaydi.",
      desc: "ISRIC SoilGrids 2.0 tuproq qatlamlarini (0–30 sm), Copernicus GloFAS esa daryo havzalari suv sarfini (m³/s) hisoblaydi.",
      role: "Self-Healing kesh bilan tuproq bonitetini (0–100) va 3×3 katakcha qidiruvi orqali daryo oqimini aniqlaydi."
    },
    en: {
      tag: "Soil & Hydrology • ISRIC / GloFAS",
      title: "6. ISRIC SoilGrids 2.0 & Copernicus GloFAS River API",
      short: "Evaluates soil organic carbon (SOC), clay/sand texture, and pH at 250 m resolution alongside 3×3 snapped river discharge (m³/s).",
      desc: "ISRIC SoilGrids 2.0 maps global soil properties at 0–30 cm depth, while Copernicus GloFAS simulates river basin discharge.",
      role: "Computes self-healing soil fertility scores (0–100) and snaps to the nearest river channel across a 3×3 grid."
    },
    links: [
      { label: "ISRIC SoilGrids 2.0 ↗", url: "https://soilgrids.org/" },
      { label: "Copernicus GloFAS ↗", url: "https://www.globalfloods.eu/" },
      { label: "Open-Meteo Flood API ↗", url: "https://open-meteo.com/en/docs/flood-api" }
    ]
  },
  {
    color: "#be123c",
    uz: {
      tag: "Agroekologiya & GIS • FAO / OSM / Wikidata",
      title: "7. FAO EcoCrop, OpenStreetMap va Wikidata",
      short: "FAO EcoCrop chegaralari asosida arxeobotanik ekinlar mosligini hisoblaydi; OSM Overpass va Wikidata’dan O‘zbekiston yodgorliklarini yuklaydi.",
      desc: "FAO EcoCrop ekinlarning ekologik chegaralarini belgilaydi; OpenStreetMap va Wikidata esa O‘zbekiston yodgorliklari koordinatalarini taqdim etadi.",
      role: "Ekinlar mosligini (0–100) hisoblaydi va yodgorliklar ro‘yxatini shakllantiradi."
    },
    en: {
      tag: "Agroecology & GIS • FAO / OSM / Wikidata",
      title: "7. FAO EcoCrop, OpenStreetMap & Wikidata",
      short: "Calculates archaeobotanical crop suitability and loads Uzbekistan archaeological site coordinates.",
      desc: "FAO EcoCrop defines thermal and rainfall thresholds for crops, while OpenStreetMap Overpass and Wikidata provide geospatial site data.",
      role: "Scores crop suitability (0–100) and populates site presets and GeoJSON layers."
    },
    links: [
      { label: "FAO EcoCrop / GAEZ ↗", url: "https://gaez.fao.org/" },
      { label: "OpenStreetMap Overpass ↗", url: "https://overpass-turbo.eu/" },
      { label: "Wikidata Query Service ↗", url: "https://query.wikidata.org/" }
    ]
  }
];

function tStr(key) {
  return (I18N[currentLang] && I18N[currentLang][key]) || (I18N.uz[key]) || key;
}

function translateCrop(cropStr) {
  if (currentLang !== "en" || !cropStr) return cropStr;
  return cropStr
    .replace("Bug'doy", "Wheat")
    .replace("Arpa", "Barley")
    .replace("Tariq", "Millet")
    .replace("Paxta", "Cotton")
    .replace("Uzum", "Grape");
}

function translateSiteName(nameStr) {
  if (currentLang !== "en" || !nameStr) return nameStr;
  return nameStr
    .replace("Farg'ona vodiysi", "Fergana Valley")
    .replace("Toshkent vohasi", "Tashkent Oasis")
    .replace("Samarqand / So'g'd", "Samarkand / Sogd")
    .replace("Buxoro vohasi", "Bukhara Oasis")
    .replace(/Surxondaryo \\/ Baqtriya/g, "Surkhandarya / Bactria")
    .replace("Xorazm vohasi", "Khorezm Oasis");
}

// === UNIVERSAL UZ <-> EN TRANSLATION ENGINE ===
const UNIVERSAL_I18N_PAIRS = [
    ["Ochiq Manbalar", "Open Sources"],
    ["Metodologiya", "Methodology"],
    ["Sayt Haqida (Info)", "Site Info"],
    ["Ma'lumot va Metodika", "Data & Methodology"],
    ["Bo'limlar", "Sections"],

    ["Yodgorliklar Interaktiv Xaritasi (220 ta Arxeologik Obyekt)", "Interactive Sites Map (220 Archaeological Sites)"],
    ["Yodgorliklar Interaktiv Xaritasi", "Interactive Sites Map"],
    ["220 ta Arxeologik Obyekt", "220 Archaeological Sites"],
    ["220 ta yodgorlik", "220 sites"],
    ["Markerni bosing", "Click a marker"],
    ["Barchasini ko'rish", "Show All"],
    ["Barchasini ko‘rish", "Show All"],

    ["AI Tahlil & Ilmiy Maqolalar Boti (Bepul)", "AI Analysis & Scientific Papers Bot (Free)"],
    ["AI Tahlil & Ilmiy Maqolalar Boti", "AI Analysis & Scientific Papers Bot"],
    ["Tanlangan yodgorlik va hisob-kitob natijalari asosida qisqa tahliliy xulosa tuzadi hamda shu joy va paleoiqlim/arxeologiya mavzusidagi maqolalarga havolalar beradi:", "Generates a concise analytical summary from the selected site and model results, and provides paper links on this site and paleoclimate/archaeology:"],
    ["Savol yoki qo'shimcha kalit so'z (ixtiyoriy)", "Question or extra keyword (optional)"],
    ["Masalan: ceramics, irrigation, pollen, Fergana, Sogd...", "e.g. ceramics, irrigation, pollen, Fergana, Sogd..."],
    ["Mavzu yo'nalishi", "Topic / Domain"],
    ["Arxeologiya va Paleoiqlim", "Archaeology & Paleoclimate"],
    ["Tahlil va Maqolalar", "Analyze & Papers"],
    ["Tahlil natijasi chiqqach, ushbu tugmani bosing yoki avtomatik tahlil va maqolalar ro'yxatini ko'ring.", "Once analysis results appear, click this button or view the automatic analysis and paper list."],
    ["AI Tahliliy Xulosa", "AI Analytical Summary"],
    ["Ilmiy Maqolalar", "Scientific Papers"],

    ["Tanlangan yillar oralig'ida kutilmagan sovuq qish, anomal issiq yoz, yog'in yoki daryo oqimining keskin og'ishi hamda ML noaniqligi yuqori bo'lgan yillarni avtomatik ajratib ko'rsatadi:", "Automatically highlights years with unexpected cold winters, anomalous hot summers, sharp precipitation or river discharge shifts, and high ML uncertainty over the selected period:"],
    ["Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.", "Anomalies will be detected automatically once the analysis runs."],
    ["AI Tahlil & Ilmiy Maqolalar Boti (Bepul)", "AI Analysis & Scientific Papers Bot (Free)"],
    ["Tanlangan yodgorlik va hisob-kitob natijalari asosida qisqa tahliliy xulosa tuzadi hamda shu joy va paleoiqlim/arxeologiya mavzusidagi maqolalarga havolalar beradi:", "Generates a concise analytical summary from the selected site and model results, and provides paper links on this site and paleoclimate/archaeology:"],
    ["Savol yoki qo'shimcha kalit so'z (ixtiyoriy)", "Question or extra keyword (optional)"],
    ["Masalan: ceramics, irrigation, pollen, Fergana, Sogd...", "e.g. ceramics, irrigation, pollen, Fergana, Sogd..."],
    ["Mavzu yo'nalishi", "Topic / Domain"],
    ["Arxeologiya va Paleoiqlim", "Archaeology & Paleoclimate"],
    ["Tahlil va Maqolalar", "Analyze & Papers"],
    ["Tahlil natijasi chiqqach, ushbu tugmani bosing yoki avtomatik tahlil va maqolalar ro'yxatini ko'ring.", "Once analysis results appear, click this button or view the automatic analysis and paper list."],
    ["Barcha Erishilgan Natijalarni Eksport Qilish", "Export All Computed Results"],
    ["Joriy sessiyada hisoblangan ML ansambl, 4 fasl ekstremumlari, vohalararo qiyosiy tahlil, anomaliyalar va bot tahlili natijalarini yuklab oling:", "Download results computed in the current session across ML ensemble, 4-season extremes, cross-oasis comparison, anomalies, and bot analysis:"],
    ["Hozircha yuklangan natijalar holati tekshirilmoqda...", "Checking status of loaded results..."],

  ["Bug'doy", "Wheat"],
  ["Bug‘doy", "Wheat"],
  ["Arpa", "Barley"],
  ["Tariq", "Millet"],
  ["Sholi", "Rice"],
  ["Paxta", "Cotton"],
  ["Uzum", "Grape"],
  ["Qish", "Winter"],
  ["Bahor", "Spring"],
  ["Yoz", "Summer"],
  ["Kuz", "Autumn"],
  ["Dominant Ekin", "Dominant Crop"],
  ["Tuproq boniteti", "Soil Quality Score"],
  ["O'rtacha Yillik T / Yog'in", "Mean Annual T / Precip"],
  ["O‘rtacha Yillik T / Yog‘in", "Mean Annual T / Precip"],
  ["Daryo Oqimi", "River Discharge"],
  ["Yillik Yog'in", "Annual Precip"],
  ["Real his qilinadigan T", "Apparent Feels-Like T"],
  ["Sovuq Qish Anomaliyasi", "Cold Winter Anomaly"],
  ["Jazirama Yoz Anomaliyasi", "Hot Summer Anomaly"],
  ["Qurg'oqchil Yog'in Anomaliyasi", "Dry Precipitation Anomaly"],
  ["Yuqori Namlik Anomaliyasi", "High Moisture Anomaly"],
  ["Daryo Oqimi Og'ishi", "River Discharge Anomaly"],
  ["Alohida Iqlimiy va Gidrologik Anomaliyalar", "Distinct Climatic & Hydrological Anomalies"],
  ["Vohalararo Qiyosiy Tahlil", "Cross-Oasis Comparative Analysis"],
  ["Anomaliyalar va Bot Tahlili", "Anomalies & Bot Analysis"],
  ["Bot va Anomaliyalar: Tayyor", "Bot & Anomalies: Ready"],
  ["Bot va Anomaliyalar: Kutilmoqda", "Bot & Anomalies: Pending"]
];

function translateUniversalString(text, targetLang) {
  if (!text || typeof text !== "string") return text;
  const toEn = (targetLang === "en");
  const ordered = [...UNIVERSAL_I18N_PAIRS].sort(
    (a, b) => (toEn ? b[0].length - a[0].length : b[1].length - a[1].length)
  );
  let result = text;
  for (const [uz, en] of ordered) {
    const fromVal = toEn ? uz : en;
    const toVal = toEn ? en : uz;
    if (result.includes(fromVal)) {
      result = result.split(fromVal).join(toVal);
    }
  }
  return result;
}

function runUniversalDomSync(targetLang) {
  if (typeof document === "undefined" || !document.body) return;
  const lang = targetLang || ((typeof currentLang !== "undefined" && currentLang) ? currentLang : "uz");
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
  let node;
  while ((node = walker.nextNode())) {
    const tag = node.parentElement ? node.parentElement.tagName : "";
    if (tag === "SCRIPT" || tag === "STYLE" || tag === "TEXTAREA" || tag === "INPUT") continue;
    const cur = node.nodeValue;
    if (!cur || !cur.trim()) continue;
    const upd = translateUniversalString(cur, lang);
    if (node.parentElement && node.parentElement.hasAttribute("placeholder")) {
          const ph = node.parentElement.getAttribute("placeholder");
          const phNext = translateUniversalString(ph, lang);
          if (phNext !== ph) node.parentElement.setAttribute("placeholder", phNext);
        }
        if (upd !== cur) {
      node.nodeValue = upd;
    }
  }
}

if (typeof window !== "undefined" && !window.__uzpCleanUniversalBound) {
  window.__uzpCleanUniversalBound = true;
  let syncTimer = null;
  const domObs = new MutationObserver(() => {
    clearTimeout(syncTimer);
    syncTimer = setTimeout(() => {
      const lang = (typeof currentLang !== "undefined" && currentLang) ? currentLang : "uz";
      runUniversalDomSync(lang);
    }, 70);
  });
  window.addEventListener("DOMContentLoaded", () => {
    if (document.body) {
      domObs.observe(document.body, { childList: true, subtree: true });
      const lang = (typeof currentLang !== "undefined" && currentLang) ? currentLang : "uz";
      runUniversalDomSync(lang);
    }
  });
}
// === END UNIVERSAL UZ <-> EN TRANSLATION ENGINE ===

function applyLangToDom() {
  document.documentElement.lang = currentLang;
  document.querySelectorAll("[data-t]").forEach(el => {
    const k = el.getAttribute("data-t");
    if (I18N[currentLang] && I18N[currentLang][k] !== undefined) {
      el.innerText = I18N[currentLang][k];
    }
  });
  const phMap = {
    wFbAuthor: "ph_author",
    wFbText: "ph_wtext",
    fbAuthor: "ph_fbauthor",
    fbText: "ph_fbtext"
  };
  Object.entries(phMap).forEach(([id, key]) => {
    const el = document.getElementById(id);
    if (el) el.placeholder = tStr(key);
  });
  if (lastAnalysisData) renderAnalysisData(lastAnalysisData);
  if (lastCompareData) renderCompareData(lastCompareData);
  if (lastFeedbackItems) renderFeedbackItems(lastFeedbackItems);
  if (document.getElementById("sourcesView").style.display === "block") renderSourcesCards();
  if (document.getElementById("sourceSingleView").style.display === "block" && activeSourceIdx !== null) {
    showSourceDetail(activeSourceIdx);
  }
}

function setLang(lang) {
  currentLang = lang;
  localStorage.setItem("uzpaleoclim_lang", lang);
  document.getElementById("btnLangUz").style.background = lang === "uz" ? "#f59e0b" : "transparent";
  document.getElementById("btnLangUz").style.color = lang === "uz" ? "#0f172a" : "#e2e8f0";
  document.getElementById("btnLangEn").style.background = lang === "en" ? "#f59e0b" : "transparent";
  document.getElementById("btnLangEn").style.color = lang === "en" ? "#0f172a" : "#e2e8f0";
  applyLangToDom();
}

let activeSourceIdx = null;
function renderSourcesCards() {
  const grid = document.getElementById("interactiveSrcGrid");
  if (!grid) return;
  grid.innerHTML = OPEN_SOURCES_DATA.map((s, idx) => {
    const loc = s[currentLang] || s.uz;
    return `<div class="src-item" onclick="showSourceDetail(${idx})" style="border-left-color:${s.color}; cursor:pointer;">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <span class="src-tag">${loc.tag}</span>
        <span style="font-size:11.5px; color:#1d4ed8; font-weight:600;">${tStr("card_link_lbl")}</span>
      </div>
      <h5>${loc.title}</h5>
      <p>${loc.short}</p>
    </div>`;
  }).join("");
}

function showSourceDetail(idx) {
  activeSourceIdx = idx;
  const s = OPEN_SOURCES_DATA[idx];
  if (!s) return;
  const loc = s[currentLang] || s.uz;
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("sourcesView").style.display = "none";
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "block";
  document.getElementById("ssTag").innerText = loc.tag;
  document.getElementById("ssTitle").innerText = loc.title;
  document.getElementById("ssDesc").innerText = loc.desc;
  document.getElementById("ssRole").innerText = loc.role;
  document.getElementById("ssRoleBox").style.borderLeftColor = s.color;
  document.getElementById("ssLinks").innerHTML = s.links.map(l =>
    `<a href="${l.url}" target="_blank" rel="noopener noreferrer" style="display:inline-flex; align-items:center; gap:8px; background:${s.color}; color:#fff; text-decoration:none; padding:11px 18px; border-radius:9px; font-size:13.5px; font-weight:600;">${l.label}</a>`
  ).join("");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function openSourcesView() {
  const newWin = window.open("", "_blank");
  if (newWin) {
    const cardsHtml = OPEN_SOURCES_DATA.map((s, idx) => {
      const loc = s[currentLang] || s.uz;
      const linksHtml = s.links.map(l =>
        `<a href="${l.url}" target="_blank" rel="noopener noreferrer" style="display:inline-block; margin:6px 8px 0 0; background:${s.color}; color:#fff; text-decoration:none; padding:8px 14px; border-radius:8px; font-size:12.5px; font-weight:600;">${l.label}</a>`
      ).join("");
      return `<div style="background:#f8fafc; border:1px solid #e2e8f0; border-left:4px solid ${s.color}; border-radius:10px; padding:16px 18px; margin-bottom:14px;">
        <span style="display:inline-block; font-size:11px; font-weight:700; color:#1e40af; background:#dbeafe; padding:2px 8px; border-radius:6px; margin-bottom:6px;">${loc.tag}</span>
        <h3 style="margin:4px 0 8px 0; font-size:16px; color:#0f172a;">${loc.title}</h3>
        <p style="margin:0 0 8px 0; font-size:13.5px; color:#334155; line-height:1.55;">${loc.desc}</p>
        <div style="background:#fff; border:1px solid #e2e8f0; border-radius:8px; padding:10px 12px; font-size:12.5px; color:#1e293b; margin-bottom:8px;">
          <b>${currentLang === "en" ? "Role in UzPaC:" : "UzPaC tizimidagi vazifasi:"}</b> ${loc.role}
        </div>
        <div>${linksHtml}</div>
      </div>`;
    }).join("");

    newWin.document.write(`<!doctype html><html lang="${currentLang}"><head><meta charset="utf-8"><title>UzPaC — Open Data Sources</title>
<style>body{font-family:system-ui,-apple-system,sans-serif;background:#f1f5f9;color:#0f172a;margin:0;padding:24px}.box{max-width:1040px;margin:auto;background:#fff;padding:26px 30px;border-radius:14px;box-shadow:0 4px 18px rgba(15,23,42,.08)}h1{margin:0 0 8px 0;font-size:22px}.sub{margin:0 0 20px 0;color:#475569;font-size:13.5px}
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

</style></head>
<body><div class="box">
<h1>${currentLang === "en" ? "Open Scientific Data Sources (Direct Links)" : "Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Direct Links)"}</h1>
<p class="sub">${currentLang === "en" ? "Detailed scientific methodology and direct repository links for all 7 open sources used in UzPaC." : "UzPaC platformasida foydalanilgan 7 ta ochiq manbaning batafsil tavsifi va to‘g‘ridan-to‘g‘ri havolalari."}</p>
${cardsHtml}
</div>
<style id="uzpDesktopLayoutFix">
@media (min-width: 960px) {
  body > div, body > main, body > section,
  .container, .main-container, .page-container, .app-container, .wrapper {
    max-width: 1280px !important;
    width: 92% !important;
  }
  .hero, .hero-card, [class*="hero"] {
    max-width: 1280px !important;
    width: 100% !important;
  }
}
</style>
<style id="uzpThemeBg">
body {
  background-color: #0b1f2a !important;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='1440' height='900' viewBox='0 0 1440 900'><defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0%' stop-color='%230b1f2a'/><stop offset='55%' stop-color='%23123842'/><stop offset='100%' stop-color='%23194a45'/></linearGradient><pattern id='grid' width='80' height='80' patternUnits='userSpaceOnUse'><path d='M 80 0 L 0 0 0 80' fill='none' stroke='%23ffffff' stroke-opacity='0.04' stroke-width='1'/></pattern></defs><rect width='1440' height='900' fill='url(%23g)'/><rect width='1440' height='900' fill='url(%23grid)'/><path d='M0 640 Q 360 540, 720 630 T 1440 600' fill='none' stroke='%235eead4' stroke-opacity='0.14' stroke-width='2'/><path d='M0 700 Q 400 620, 780 690 T 1440 660' fill='none' stroke='%23fbbf24' stroke-opacity='0.10' stroke-width='1.5'/><path d='M0 760 Q 320 690, 700 750 T 1440 720' fill='none' stroke='%2393c5fd' stroke-opacity='0.12' stroke-width='1.5'/></svg>") !important;
  background-size: cover !important;
  background-position: center center !important;
  background-attachment: fixed !important;
  background-repeat: no-repeat !important;
}
</style>
<style id="uzpExternalBg">
body {
  background-color: #0b1f2a !important;
  background-image: linear-gradient(rgba(11, 31, 42, 0.72), rgba(18, 56, 66, 0.78)), url("https://...") !important;
  background-size: cover !important;
  background-position: center center !important;
  background-attachment: fixed !important;
  background-repeat: no-repeat !important;
}
</style>

<script id="uzpSafeTableToggle">
window.uzpToggleNextTable = function(btn) {
  var tbl = btn && btn.parentElement ? btn.parentElement.nextElementSibling : null;
  if (!tbl || tbl.tagName !== "TABLE") return;
  var isHidden = tbl.style.display === "none";
  tbl.style.display = isHidden ? "" : "none";
  btn.textContent = isHidden ? "Yig'ish" : "Ochish";
};
<\\/script>
<script>
// === CLEAR OLD CACHE & CONNECT SITES TO OPENSTREETMAP (OSM) ===
(function () {
  const CACHE_VER = "1797020347";
  try {
    if (window.caches && caches.keys) {
      caches.keys().then((keys) => keys.forEach((k) => caches.delete(k)));
    }
  } catch (e) {}

  function ensureOsmLayerAndSites(mapObj, sitesList) {
    if (!mapObj || typeof L === "undefined") return;
    let hasOsm = false;
    mapObj.eachLayer((layer) => {
      if (layer && layer._url && String(layer._url).includes("openstreetmap.org")) {
        hasOsm = true;
      }
    });
    if (!hasOsm) {
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png?v=" + CACHE_VER, {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors"
      }).addTo(mapObj);
    }
    if (Array.isArray(sitesList) && sitesList.length) {
      const pts = [];
      sitesList.forEach((s) => {
        const lat = Number(s.lat ?? s.latitude);
        const lon = Number(s.lon ?? s.longitude);
        if (Number.isFinite(lat) && Number.isFinite(lon)) {
          pts.push([lat, lon]);
          const label = s.name || s.site || "Site";
          L.circleMarker([lat, lon], { radius: 5, weight: 1.5, fillOpacity: 0.85 })
            .bindPopup(`<strong>${label}</strong><br/>OSM: ${lat.toFixed(4)}, ${lon.toFixed(4)}`)
            .addTo(mapObj);
        }
      });
      if (pts.length) {
        mapObj.fitBounds(pts, { padding: [24, 24] });
      }
    }
  }

  window.addEventListener("DOMContentLoaded", () => {
    const candidateMap = window.map || window.sitesMap || window.leafletMap || null;
    const candidateSites = window.MASTER_220_SITES || window.UZB_SITES || window.allSites || null;
    if (candidateMap) {
      ensureOsmLayerAndSites(candidateMap, candidateSites);
    }
  });
})();
// === END CLEAR OLD CACHE & OSM CONNECTION ===
</script>
<script>
// === OSM 220 SITES DIRECT BINDING ===
(function () {
  const OSM_SITES = [{"site_id": 1, "name": "Axsikent (Farg'ona vodiysi)", "lat": 40.88, "lon": 71.45, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Axsikent_-300_2026_CE.csv", "ml_rows": 233, "avg_T_C": 15.675, "avg_Feels_C": 13.741, "base_status": "unified_with_ml"}, {"site_id": 2, "name": "Qanqa (Toshkent vohasi)", "lat": 40.87, "lon": 69.0, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Qanqa__Toshkent_vohasi_-300_2026_CE.csv", "ml_rows": 233, "avg_T_C": 15.003, "avg_Feels_C": 13.151, "base_status": "unified_with_ml"}, {"site_id": 3, "name": "Chilhujra (Ustrushona)", "lat": 39.75, "lon": 68.78, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Chilhujra__Ustrushona_0_400_CE.csv", "ml_rows": 41, "avg_T_C": 7.14, "avg_Feels_C": 4.762, "base_status": "unified_with_ml"}, {"site_id": 4, "name": "Afrosiyob (Samarqand)", "lat": 39.67, "lon": 66.99, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Afrosiyob_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 12.913, "avg_Feels_C": 10.8, "base_status": "unified_with_ml"}, {"site_id": 5, "name": "Poykent (Buxoro vohasi)", "lat": 39.58, "lon": 64.01, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Poykent__Buxoro_vohasi_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 6, "name": "Dalvarzintepa (Surxondaryo)", "lat": 38.22, "lon": 67.91, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 7, "name": "Sopollitepa (Sherobod)", "lat": 37.65, "lon": 66.95, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 8, "name": "Mizdaxkon (Xorazm)", "lat": 42.4, "lon": 59.38, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Mizdaxkon__Xorazm_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 13.042, "avg_Feels_C": 10.087, "base_status": "unified_with_ml"}, {"site_id": 9, "name": "Abdubimozor", "lat": 40.75692, "lon": 71.97876, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 10, "name": "Abdullabiytepa II", "lat": 40.75331, "lon": 72.7153, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Abdullabiytepa_II_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 11, "name": "Adamli qala", "lat": 41.74052, "lon": 61.12193, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 12, "name": "Ajdohotepa", "lat": 39.39736, "lon": 67.36065, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Ajdohotepa_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 11.529, "avg_Feels_C": 9.458, "base_status": "unified_with_ml"}, {"site_id": 13, "name": "Angilak", "lat": 39.283, "lon": 66.217, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 14, "name": "Antiochia in Scythia", "lat": 40.25, "lon": 69.63333, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Antiochia_in_Scythia_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 15, "name": "Aqchatepa", "lat": 40.73163, "lon": 72.60808, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Aqchatepa_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 16, "name": "Aqchaxon-Qal'a", "lat": 41.8281, "lon": 60.71907, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 17, "name": "Ashqoltepa", "lat": 40.85201, "lon": 72.83256, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 18, "name": "Avliyobobotepa (Samarqand viloyati, Urgut tumani)", "lat": 39.46231, "lon": 67.42979, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 19, "name": "Ayoz qalʼa", "lat": 42.00972, "lon": 61.02722, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 20, "name": "Balandtepa (Namangan viloyati, Pop tumani)", "lat": 40.83333, "lon": 71.03333, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 21, "name": "Baraktom qal’asi", "lat": 43.24202, "lon": 58.67069, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 22, "name": "Beshqoʻrgʻontepa", "lat": 40.71248, "lon": 72.64325, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Beshqoʻrgʻontepa_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 23, "name": "Bobo-tepa", "lat": 37.6925, "lon": 67.01679, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 24, "name": "Bolaliktepa", "lat": 37.37615, "lon": 67.25112, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 25, "name": "Boʻztepa", "lat": 40.88684, "lon": 71.86252, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 26, "name": "Burquttepa", "lat": 40.13823, "lon": 65.39405, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Burquttepa_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 27, "name": "Buston VI Necropolis", "lat": 37.44857, "lon": 67.10471, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 28, "name": "Changal mozortepa", "lat": 40.86739, "lon": 71.69794, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 29, "name": "Chayantepa", "lat": 40.60021, "lon": 72.17743, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 30, "name": "Chigʻatoy oqtepasi", "lat": 41.35025, "lon": 69.18592, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 31, "name": "Chilla mozortepa", "lat": 40.84853, "lon": 71.11185, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Chilla_mozortepa_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 32, "name": "Chilonzor oqtepasi", "lat": 41.3082, "lon": 69.20633, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 33, "name": "Chor Bakr meʼmoriy majmuasi", "lat": 39.77444, "lon": 64.33444, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 34, "name": "Chordonatepa", "lat": 40.79026, "lon": 72.3244, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 35, "name": "Choshtepa", "lat": 41.3736, "lon": 69.31442, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Choshtepa_0_400_CE.csv", "ml_rows": 41, "avg_T_C": 14.356, "avg_Feels_C": 13.59, "base_status": "unified_with_ml"}, {"site_id": 36, "name": "Choshtepa (Samarqand viloyati, Urgut tumani)", "lat": 39.42447, "lon": 67.23249, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Choshtepa_0_400_CE.csv", "ml_rows": 41, "avg_T_C": 14.356, "avg_Feels_C": 13.59, "base_status": "unified_with_ml"}, {"site_id": 37, "name": "Dalvarzin", "lat": 40.82299, "lon": 72.77765, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 38, "name": "Dalvarzintepa", "lat": 38.10111, "lon": 67.86056, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 39, "name": "Dardaqtepa", "lat": 40.79992, "lon": 72.66508, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 40, "name": "Daxmatepa", "lat": 40.88476, "lon": 71.83778, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 41, "name": "Deggaron", "lat": 40.15547, "lon": 65.01114, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 42, "name": "Devatagitepaligi", "lat": 40.68939, "lon": 72.14237, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 43, "name": "Devatepa", "lat": 40.74184, "lon": 72.96267, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 44, "name": "Devatepa", "lat": 40.76087, "lon": 72.4674, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 45, "name": "Devatepa I", "lat": 40.74913, "lon": 72.82727, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 46, "name": "Eshontepa", "lat": 40.70965, "lon": 72.66504, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 47, "name": "Eski mozortepa", "lat": 40.86478, "lon": 72.18915, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 48, "name": "Eylaton shahristoni", "lat": 40.92215, "lon": 72.16552, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 49, "name": "Fayoztepa", "lat": 37.28627, "lon": 67.18803, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 50, "name": "Foziltepa", "lat": 41.27786, "lon": 69.16135, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 51, "name": "Goʻdakmozor", "lat": 40.82654, "lon": 72.72679, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 52, "name": "Guldursun qalʼasi", "lat": 41.69308, "lon": 60.9815, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 53, "name": "Gurovontepaligi", "lat": 40.74969, "lon": 72.05991, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 54, "name": "Gʻalabatepa", "lat": 40.65785, "lon": 72.97731, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 55, "name": "Gʻalabatepa (Yovkesaktepa)", "lat": 40.64829, "lon": 72.73405, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 56, "name": "Gʻishtitepa", "lat": 40.12956, "lon": 64.79673, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 57, "name": "Gʻoztepa", "lat": 40.56644, "lon": 72.66445, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 58, "name": "Hakka dukka II", "lat": 40.52229, "lon": 72.3135, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 59, "name": "Hammom qoldiqlari (Ark majmuasi)", "lat": 39.77846, "lon": 64.41019, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 60, "name": "Hayrabodtepa", "lat": 37.2767, "lon": 67.28562, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 61, "name": "Hiyobon tepa", "lat": 41.33986, "lon": 69.22284, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 62, "name": "Ijtimoyattepa", "lat": 40.77, "lon": 72.76747, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 63, "name": "Jalil-bobotepa-1", "lat": 39.48071, "lon": 67.14088, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 64, "name": "Jannatbuloqtepaligi", "lat": 40.74909, "lon": 72.80372, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 65, "name": "Jannatmakontepaligi", "lat": 40.76698, "lon": 72.91448, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 66, "name": "Janubiytepa", "lat": 40.70632, "lon": 72.97214, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 67, "name": "Jarqoʻton", "lat": 37.62806, "lon": 66.95944, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 68, "name": "Jazmontepa-2", "lat": 39.41095, "lon": 67.00529, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 69, "name": "Jiydamozor", "lat": 40.79796, "lon": 72.74673, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 70, "name": "Jiydamozor II", "lat": 40.55131, "lon": 72.34146, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 71, "name": "Jiydamozortepa", "lat": 40.7691, "lon": 72.68506, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 72, "name": "Jiydamozortepa", "lat": 40.95357, "lon": 72.29298, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 73, "name": "Jonbos IV", "lat": 41.98443, "lon": 61.08545, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 74, "name": "Jumalak-tepe", "lat": 37.37204, "lon": 67.20168, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 75, "name": "Juntepa", "lat": 40.47575, "lon": 72.28661, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 76, "name": "Juntepa II (Eshonbuva qabristoni)", "lat": 40.7814, "lon": 71.99528, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 77, "name": "Kamoltepa", "lat": 40.69096, "lon": 72.01472, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 78, "name": "Kampirtepa", "lat": 37.4105, "lon": 67.02812, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 79, "name": "Kardaran Khas", "lat": 41.27663, "lon": 60.72478, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 80, "name": "Kattatepa (Samarqand viloyati, Urgut tumani)", "lat": 39.43946, "lon": 67.09624, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 81, "name": "Kichkina polvontepa", "lat": 40.74298, "lon": 72.63485, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 82, "name": "Kindiktepa", "lat": 40.91992, "lon": 72.26651, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 83, "name": "Kindyktepa", "lat": 37.85333, "lon": 67.36194, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 84, "name": "Kofir-qal’a Samarqand", "lat": 39.57203, "lon": 67.02155, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 85, "name": "Kojtepa", "lat": 39.60556, "lon": 66.67139, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 86, "name": "Koktepa", "lat": 40.41629, "lon": 66.17124, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 87, "name": "Koʻknoritepa-2", "lat": 39.5257, "lon": 67.11602, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 88, "name": "Koʻktepa (Payariq tumani)", "lat": 39.89333, "lon": 66.91806, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 89, "name": "Koʻktoʻnlik ota", "lat": 40.95792, "lon": 72.49068, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 90, "name": "Koʻlbuloq makoni", "lat": 41.00868, "lon": 70.00635, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 91, "name": "Ko‘ksaroy (saroy)", "lat": 39.65472, "lon": 66.96889, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 92, "name": "Kuchuktepa", "lat": 37.35816, "lon": 67.16619, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 93, "name": "Kugaittepa", "lat": 41.25439, "lon": 69.22133, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 94, "name": "Kuyovqoʻrgʻon", "lat": 37.42715, "lon": 67.16465, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 95, "name": "Lotkontepa", "lat": 40.59516, "lon": 72.68363, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 96, "name": "Loʻlitepa (Nomsiztepa)", "lat": 40.56997, "lon": 72.34349, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 97, "name": "Loʻlitepa I", "lat": 40.55035, "lon": 72.27475, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 98, "name": "Loʻmbitepa", "lat": 40.50051, "lon": 72.29947, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 99, "name": "Lugʻumbektepa", "lat": 40.96125, "lon": 72.22701, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 100, "name": "Mangʻitobodtepa (Samarqand viloyati, Urgut tumani, Mangʻitobod, I—IV VI—VII, X asrlar)", "lat": 39.31684, "lon": 66.95015, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 101, "name": "Mangʻitobodtepa (Samarqand viloyati, Urgut tumani, Mangʻitobod, Soʻnggi antik va Ilk oʻrta asrlar)", "lat": 39.50581, "lon": 67.1592, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 102, "name": "Maracanda", "lat": 39.6564, "lon": 66.9472, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 103, "name": "Mingoʻrik", "lat": 41.29833, "lon": 69.28611, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 104, "name": "Mirishkor", "lat": 40.60659, "lon": 72.30801, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 105, "name": "Mondaktepa (Choʻmbogʻishtepa)", "lat": 40.90357, "lon": 72.20866, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 106, "name": "Mozortepa", "lat": 40.55403, "lon": 72.36527, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Chilla_mozortepa_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 107, "name": "Mozortepa", "lat": 40.6723, "lon": 72.22381, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Chilla_mozortepa_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 108, "name": "Mozortepa (Samarqand viloyati, Urgut tumani, A’loxotin)", "lat": 39.36393, "lon": 67.40789, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 109, "name": "Mozortepa (Samarqand viloyati, Urgut tumani, Kenagas)", "lat": 39.49555, "lon": 67.11765, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 110, "name": "Mozortepa I", "lat": 40.56041, "lon": 72.47617, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 111, "name": "Moʻyi muborak", "lat": 40.50389, "lon": 70.94937, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 112, "name": "Mugʻtepa, Koson shahristoni", "lat": 41.27608, "lon": 71.54015, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 113, "name": "Munchoqtepa", "lat": 40.73801, "lon": 72.50378, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 114, "name": "Mushuktepa", "lat": 40.74938, "lon": 72.40889, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 115, "name": "Navjur shaharchasi", "lat": 40.97593, "lon": 72.21341, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 116, "name": "Nomozliktepa", "lat": 40.73011, "lon": 72.83422, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 117, "name": "Nomsiztepa", "lat": 40.66534, "lon": 72.57358, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 118, "name": "Nomsiztepa", "lat": 40.73339, "lon": 72.87823, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 119, "name": "Nomsiztepa-2 (Samarqand viloyati, Urgut tumani)", "lat": 39.52531, "lon": 67.09494, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 120, "name": "Nomsiztepa-3 (Samarqand viloyati, Urgut tumani)", "lat": 39.53753, "lon": 67.35728, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 121, "name": "Nomsiztepa-8 (Samarqand viloyati, Urgut tumani)", "lat": 39.46459, "lon": 67.12053, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 122, "name": "Noraztepa", "lat": 41.36734, "lon": 69.24444, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 123, "name": "Odamxoʻrtepa", "lat": 39.52346, "lon": 67.28297, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 124, "name": "Old Termez", "lat": 37.26398, "lon": 67.19249, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 125, "name": "Oltintepa qadimiy manzilgohi", "lat": 41.31687, "lon": 69.34148, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 126, "name": "Omonqoʻton gʻori", "lat": 39.47751, "lon": 67.21318, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 127, "name": "Oq Ota shahristoni (Oqil ota)", "lat": 41.35504, "lon": 69.27976, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 128, "name": "Oq boʻyratepa", "lat": 40.67791, "lon": 72.20742, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 129, "name": "Oq echkitepa", "lat": 40.73169, "lon": 72.65884, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 130, "name": "Oq toʻnli ota", "lat": 40.53734, "lon": 72.34542, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 131, "name": "Oq toʻnlik mozortepa", "lat": 40.69359, "lon": 72.12149, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 132, "name": "Oqboshtepa", "lat": 40.55633, "lon": 72.25752, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 133, "name": "Oqtepa I", "lat": 40.78787, "lon": 72.72964, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 134, "name": "Oqtoshmomotepaligi", "lat": 40.58987, "lon": 72.51411, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 135, "name": "Oqtuyatepa", "lat": 40.75141, "lon": 72.36141, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 136, "name": "Ovul-tepa", "lat": 39.06586, "lon": 67.02908, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 137, "name": "Ovushko ota", "lat": 40.94814, "lon": 72.51017, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 138, "name": "Rabottepa-1", "lat": 39.48273, "lon": 67.26842, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 139, "name": "Ravottepa-3", "lat": 39.49756, "lon": 67.27794, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 140, "name": "Rovathoʻjatepa", "lat": 39.41025, "lon": 67.34724, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 141, "name": "Sadoqat tepa", "lat": 41.34972, "lon": 69.37589, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 142, "name": "Said Vaqqos ota maqbarasi", "lat": 41.3039, "lon": 69.14994, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 143, "name": "Sanchiqultepa-1", "lat": 39.49788, "lon": 67.25649, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 144, "name": "Saratepa", "lat": 39.62614, "lon": 66.94844, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 145, "name": "Sariqoʻrgʻon", "lat": 40.3348, "lon": 71.02155, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 146, "name": "Sarmishsoy rasmlari", "lat": 40.2833, "lon": 65.5833, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 147, "name": "Shahrukhiya", "lat": 40.76611, "lon": 68.90139, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 148, "name": "Sharq yulduzi tepa", "lat": 40.89249, "lon": 72.1674, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 149, "name": "Sharq yulduzi tepaligi", "lat": 40.74464, "lon": 72.48701, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 150, "name": "Sherqoʻrgʻonmozor", "lat": 40.78182, "lon": 71.96083, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 151, "name": "Shimoliy tepa", "lat": 40.70765, "lon": 72.68637, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 152, "name": "Shimoliy uchtepa", "lat": 40.62228, "lon": 72.43217, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 153, "name": "Shoshtepa", "lat": 41.23194, "lon": 69.18889, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 154, "name": "Shoxnishintepa", "lat": 41.32352, "lon": 69.20335, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 155, "name": "Shoʻrqishloq", "lat": 40.53816, "lon": 72.29487, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 156, "name": "Sigirtepa-1", "lat": 39.46117, "lon": 67.26976, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 157, "name": "Sigirtepa-2", "lat": 39.44625, "lon": 67.43236, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 158, "name": "Siypantosh", "lat": 39.25, "lon": 66.6667, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Siypantosh_0_2000_CE.csv", "ml_rows": 201, "avg_T_C": 14.191, "avg_Feels_C": 13.41, "base_status": "unified_with_ml"}, {"site_id": 159, "name": "Softepa II", "lat": 40.63151, "lon": 72.55646, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 160, "name": "Sovgʻontepa (Samarqand viloyati, Urgut tumani, Quyiqishloq)", "lat": 39.51313, "lon": 67.29506, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 161, "name": "Sulaymontepa", "lat": 39.38081, "lon": 67.24189, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 162, "name": "Sultonobod", "lat": 40.76634, "lon": 72.98546, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 163, "name": "Sultonsupatepaligi", "lat": 40.76897, "lon": 72.95913, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 164, "name": "Sumalangan tepaligi", "lat": 40.94026, "lon": 72.24705, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 165, "name": "Sutkontepaligi", "lat": 40.78409, "lon": 72.95684, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 166, "name": "Tabirkon ota", "lat": 40.60683, "lon": 72.53624, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 167, "name": "Tagisken", "lat": 44.26806, "lon": 63.65549, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 168, "name": "Tayakitepa", "lat": 40.61137, "lon": 72.51513, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 169, "name": "Tegirmontepa", "lat": 40.58941, "lon": 72.47606, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 170, "name": "Tepa qoʻrgʻon", "lat": 40.54619, "lon": 70.93703, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 171, "name": "Teshik qal’a (Yerikli qala)", "lat": 43.18778, "lon": 58.64563, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 172, "name": "Teshik-Tosh", "lat": 37.96596, "lon": 67.15651, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 173, "name": "Toshadevatepaligi", "lat": 40.77514, "lon": 72.74485, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 174, "name": "Toshtepa", "lat": 40.66695, "lon": 72.16842, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 175, "name": "Toshtepa-jingirtepa", "lat": 40.5865, "lon": 72.45365, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 176, "name": "Toulditepa", "lat": 40.84852, "lon": 72.16574, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 177, "name": "Toʻngiztepa", "lat": 40.76997, "lon": 72.01252, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 178, "name": "Toʻrtkoʻltepa", "lat": 40.50015, "lon": 72.27972, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 179, "name": "Toʻrtkoʻltepa I", "lat": 40.9272, "lon": 72.41526, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 180, "name": "Toʻrtkoʻltepa II", "lat": 40.88682, "lon": 72.18938, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 181, "name": "Tugunbuloq (qadimiy shahar)", "lat": 39.70324, "lon": 68.26573, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 182, "name": "Tuproqqalʼa", "lat": 41.92861, "lon": 60.82083, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 183, "name": "Tusqovultepa", "lat": 40.66049, "lon": 72.06022, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 184, "name": "Uchtepa", "lat": 40.83069, "lon": 72.14837, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 185, "name": "Ugirtepa", "lat": 40.5907, "lon": 72.66687, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 186, "name": "Ulugʻqozontepaligi", "lat": 40.77308, "lon": 72.82861, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 187, "name": "Urguttepa", "lat": 40.70423, "lon": 72.62713, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 188, "name": "Uzun-qishloqtepa", "lat": 39.48271, "lon": 67.33433, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 189, "name": "Uzunchoqtepa", "lat": 40.62119, "lon": 72.49526, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 190, "name": "Varaxsha", "lat": 39.86293, "lon": 64.07318, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 191, "name": "Vardonze", "lat": 40.16028, "lon": 64.43556, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 192, "name": "Xidirshatepa II", "lat": 40.73272, "lon": 72.93684, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 193, "name": "Xirmontepa", "lat": 41.28758, "lon": 69.20673, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 194, "name": "Xolchayon", "lat": 38.29361, "lon": 67.97889, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 195, "name": "Xonobodtepa", "lat": 41.2222, "lon": 69.27107, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 196, "name": "Xovoskon ota", "lat": 40.95631, "lon": 72.42499, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 197, "name": "Xoʻjatepa", "lat": 40.52641, "lon": 72.36054, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 198, "name": "Yakka Porson", "lat": 43.27614, "lon": 58.61679, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 199, "name": "Yakkatepa", "lat": 40.7726, "lon": 72.30939, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 200, "name": "Yangiobodtepa", "lat": 40.762, "lon": 72.78357, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 201, "name": "Yangizamontepa", "lat": 40.92259, "lon": 72.29657, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 202, "name": "Yapaloqtepa", "lat": 40.83887, "lon": 72.41464, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 203, "name": "Yigʻloqtepa", "lat": 40.49934, "lon": 72.35083, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 204, "name": "Yodgorliktepa", "lat": 40.75425, "lon": 72.95454, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 205, "name": "Yonchashmatepa", "lat": 39.51049, "lon": 67.35991, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 206, "name": "Yorbektepa", "lat": 39.40765, "lon": 67.19981, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 207, "name": "Yormattepa", "lat": 40.51577, "lon": 72.29705, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 208, "name": "Yortepa", "lat": 40.5902, "lon": 72.7502, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 209, "name": "Yoshliktepa", "lat": 40.63441, "lon": 72.36264, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 210, "name": "Yumaloqtepa", "lat": 40.80186, "lon": 72.09055, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 211, "name": "Zahakiraman kurgan", "lat": 38.82079, "lon": 65.78335, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 212, "name": "Zangi ota", "lat": 40.55854, "lon": 72.6492, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 213, "name": "Zarautsoy rasmlari", "lat": 37.85807, "lon": 66.73466, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 214, "name": "Zargʻaldaqtepa", "lat": 40.78444, "lon": 72.10783, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 215, "name": "Zargʻaldaqtepa", "lat": 40.61569, "lon": 72.46949, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 216, "name": "Zartepa", "lat": 37.4103, "lon": 67.15352, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": true, "ml_file": "ML_TOP3_Zartepa_300_400_CE.csv", "ml_rows": 11, "avg_T_C": 14.338, "avg_Feels_C": 13.57, "base_status": "unified_with_ml"}, {"site_id": 217, "name": "Zirktepa", "lat": 40.58354, "lon": 72.19666, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 218, "name": "Крепость Мык", "lat": 39.64833, "lon": 68.41389, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 219, "name": "Кулял-тепе", "lat": 37.31887, "lon": 67.39405, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}, {"site_id": 220, "name": "Сарык-тепе", "lat": 39.28383, "lon": 65.08952, "region": "", "period_start_ce": "", "period_end_ce": "", "has_ml_csv": false, "ml_file": "", "ml_rows": 0, "avg_T_C": "", "avg_Feels_C": "", "base_status": "unified_ready"}];
  const OSM_VER = String(Date.now());

  function findLeafletMap() {
    if (typeof L === "undefined") return null;
    for (const k of Object.keys(window)) {
      try {
        const v = window[k];
        if (v && typeof v.eachLayer === "function" && typeof v.setView === "function") {
          return v;
        }
      } catch (e) {}
    }
    return null;
  }

  function bindOsmSites() {
    const mapObj = findLeafletMap();
    if (!mapObj || mapObj.__uzpOsmBound) return;
    mapObj.__uzpOsmBound = true;

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png?v=" + OSM_VER, {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors"
    }).addTo(mapObj);

    const group = L.layerGroup().addTo(mapObj);
    const bounds = [];
    (OSM_SITES || []).forEach((s) => {
      const lat = Number(s.lat ?? s.latitude);
      const lon = Number(s.lon ?? s.longitude);
      if (Number.isFinite(lat) && Number.isFinite(lon)) {
        bounds.push([lat, lon]);
        const title = s.name || s.site || "Site";
        L.circleMarker([lat, lon], { radius: 4.5, weight: 1.4, fillOpacity: 0.85 })
          .bindPopup(`<strong>${title}</strong><br/>OSM: ${lat.toFixed(4)}, ${lon.toFixed(4)}`)
          .addTo(group);
      }
    });
    if (bounds.length) {
      try { mapObj.fitBounds(bounds, { padding: [20, 20] }); } catch (e) {}
    }
  }

  const timer = setInterval(bindOsmSites, 400);
  setTimeout(() => clearInterval(timer), 12000);
  window.addEventListener("load", bindOsmSites);
})();
// === END OSM 220 SITES DIRECT BINDING ===
</script>
</body></html>`);
    newWin.document.close();
    return;
  }
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "none";
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourcesView").style.display = "block";
  renderSourcesCards();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

let initializedAnalysis = false;
function openAnalysis() {
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("sourcesView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "none";
  document.getElementById("analysisView").style.display = "block";
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (!initializedAnalysis) {
    initializedAnalysis = true;
    renderCompareChips();
    loadFeedback();
    document.getElementById("outputArea").style.display = "none";
  }
}

function showWelcome() {
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourcesView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "none";
  document.getElementById("welcomeView").style.display = "block";
  loadFeedback();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function applyPreset() {
  const k = document.getElementById("preset").value;
  if (PRESETS[k]) {
    const p = PRESETS[k];
    document.getElementById("sitename").value = p.name;
    document.getElementById("lat").value = p.lat;
    document.getElementById("lon").value = p.lon;
    const out = document.getElementById("outputArea");
    if (out) out.style.display = "none";
    const titleEl = document.getElementById("resTitle");
    if (titleEl) {
      const disp = typeof translateSiteName === "function" ? translateSiteName(p.name) : p.name;
      titleEl.innerText = `${disp} (${p.lat}°N, ${p.lon}°E)`;
    }
  }
}

function switchTab(t) {
  document.getElementById("btnTab1").className = "tab-btn" + (t === 1 ? " active" : "");
  document.getElementById("btnTab2").className = "tab-btn" + (t === 2 ? " active" : "");
  document.getElementById("btnTab3").className = "tab-btn" + (t === 3 ? " active" : "");
  document.getElementById("tab1Wrap").style.display = (t === 1 || t === 3) ? "block" : "none";
  document.getElementById("tab2Wrap").style.display = (t === 2 || t === 3) ? "block" : "none";
}

function drawLineChart(svgId, labels, s1, s2, c1, c2, l1, l2) {
  const svg = document.getElementById(svgId);
  const w = 420, h = 185, padL = 40, padR = 14, padT = 22, padB = 26;
  const all = s1.concat(s2);
  let minV = Math.min(...all), maxV = Math.max(...all);
  if (maxV - minV < 0.5) { minV -= 0.5; maxV += 0.5; }
  const xStep = (w - padL - padR) / Math.max(labels.length - 1, 1);
  const yScale = v => padT + (h - padT - padB) * (1 - (v - minV) / (maxV - minV));
  let p1 = "", p2 = "", dots = "";
  const labelEvery = Math.max(1, Math.ceil(labels.length / 8));
  labels.forEach((yr, i) => {
    const x = padL + i * xStep;
    const y1 = yScale(s1[i]), y2 = yScale(s2[i]);
    p1 += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y1.toFixed(1) + " ";
    p2 += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y2.toFixed(1) + " ";
    dots += `<circle cx="${x.toFixed(1)}" cy="${y1.toFixed(1)}" r="3.2" fill="${c1}"><title>${yr} CE | ${l1}: ${s1[i].toFixed(2)}</title></circle>`;
    dots += `<circle cx="${x.toFixed(1)}" cy="${y2.toFixed(1)}" r="3.2" fill="${c2}"><title>${yr} CE | ${l2}: ${s2[i].toFixed(2)}</title></circle>`;
    if (i % labelEvery === 0 || i === labels.length - 1) {
      dots += `<text x="${x.toFixed(1)}" y="${h - 7}" font-size="9.5" fill="#475569" text-anchor="middle">${yr}</text>`;
    }
  });
  svg.innerHTML = `<line x1="${padL}" y1="${padT}" x2="${padL}" y2="${h-padB}" stroke="#cbd5e1"/><line x1="${padL}" y1="${h-padB}" x2="${w-padR}" y2="${h-padB}" stroke="#cbd5e1"/><text x="5" y="${padT+6}" font-size="10" fill="#64748b">${maxV.toFixed(1)}</text><text x="5" y="${h-padB}" font-size="10" fill="#64748b">${minV.toFixed(1)}</text><path d="${p1}" fill="none" stroke="${c1}" stroke-width="2.1"/><path d="${p2}" fill="none" stroke="${c2}" stroke-width="2.1" stroke-dasharray="4,2"/>${dots}<rect x="${padL+6}" y="4" width="9" height="4" fill="${c1}"/><text x="${padL+18}" y="10" font-size="10" fill="#334155">${l1}</text><rect x="${padL+145}" y="4" width="9" height="4" fill="${c2}"/><text x="${padL+157}" y="10" font-size="10" fill="#334155">${l2}</text>`;
}

let lastAnalysisData = null;

function detectAndRenderAnomalies(data) {
  const box = document.getElementById("anomalyListBox");
  if (!box || !data || !data.ml_records || !data.ml_records.length) return;
  const ml = data.ml_records;
  const sn = data.season_records || [];
  const isEn = currentLang === "en";
  const anomalies = [];

  const mean = arr => arr.reduce((a, b) => a + b, 0) / Math.max(arr.length, 1);
  const std = (arr, m) => Math.sqrt(arr.reduce((a, b) => a + Math.pow(b - m, 2), 0) / Math.max(arr.length, 1));
  const findMlByYear = yr => ml.find(r => r.year_CE === yr) || ml[0];

  if (sn.length) {
    const wMins = sn.map(r => r.Qish_min);
    const wM = mean(wMins), wS = std(wMins, wM);
    const minWRow = sn.reduce((best, r) => r.Qish_min < best.Qish_min ? r : best, sn[0]);
    if (minWRow.Qish_min <= wM - 0.8 * wS || minWRow.Qish_min < -2.0) {
      const mRow = findMlByYear(minWRow.year_CE);
      anomalies.push({
        type: isEn ? "Unexpected Cold Winter" : "Kutilmagan Sovuq Qish",
        year: `${minWRow.year_CE} CE`,
        detail: isEn
          ? `Winter min reached ${minWRow.Qish_min}°C (season mean ${wM.toFixed(1)}°C).`
          : `Qish minimal harorati ${minWRow.Qish_min}°C ga tushgan (davr o‘rtachasi ${wM.toFixed(1)}°C).`,
        reason: isEn
          ? `Likely driven by cold air advection / cooling signal (ensemble mean T ${mRow.Ensemble_T_C.toFixed(2)}°C, spread ±${mRow.Uncertainty_C.toFixed(2)}°C).`
          : `Sovuq havo massalari kirib kelishi yoki termik proksi pasayishi bilan bog‘liq (shu yil ansambl T: ${mRow.Ensemble_T_C.toFixed(2)}°C, ±${mRow.Uncertainty_C.toFixed(2)}°C).`,
        color: "#0284c7",
        bg: "#eff6ff"
      });
    }

    const yMaxs = sn.map(r => r.Yoz_max);
    const yM = mean(yMaxs), yS = std(yMaxs, yM);
    const maxYRow = sn.reduce((best, r) => r.Yoz_max > best.Yoz_max ? r : best, sn[0]);
    if (maxYRow.Yoz_max >= yM + 0.8 * yS || maxYRow.Yoz_max > 35.0) {
      const mRow = findMlByYear(maxYRow.year_CE);
      anomalies.push({
        type: isEn ? "Extreme Hot Summer" : "Anomal Issiq Yoz",
        year: `${maxYRow.year_CE} CE`,
        detail: isEn
          ? `Summer max reached ${maxYRow.Yoz_max}°C (season mean ${yM.toFixed(1)}°C).`
          : `Yoz maksimal harorati ${maxYRow.Yoz_max}°C ga yetgan (davr o‘rtachasi ${yM.toFixed(1)}°C).`,
        reason: isEn
          ? `Associated with warm thermal regime and summer heat buildup (feels-like ${mRow.Ensemble_Feels_C.toFixed(2)}°C, precip ${mRow.Ensemble_P_mm.toFixed(1)} mm).`
          : `Yozgi radiatsion isish va nisbatan quruqroq sharoit bilan bog‘liq (his qilinadigan T: ${mRow.Ensemble_Feels_C.toFixed(2)}°C, yog‘in: ${mRow.Ensemble_P_mm.toFixed(1)} mm).`,
        color: "#dc2626",
        bg: "#fef2f2"
      });
    }
  }

  const ps = ml.map(r => r.Ensemble_P_mm);
  const pM = mean(ps), pS = std(ps, pM);
  const dryRow = ml.reduce((best, r) => r.Ensemble_P_mm < best.Ensemble_P_mm ? r : best, ml[0]);
  const wetRow = ml.reduce((best, r) => r.Ensemble_P_mm > best.Ensemble_P_mm ? r : best, ml[0]);

  if (pS > 0.2 && dryRow.Ensemble_P_mm <= pM - 0.9 * pS) {
    anomalies.push({
      type: isEn ? "Dry Precipitation Anomaly" : "Qurg‘oqchil Yog‘in Anomaliyasi",
      year: `${dryRow.year_CE} CE`,
      detail: isEn
        ? `Precipitation dropped to ${dryRow.Ensemble_P_mm.toFixed(1)} mm vs ${pM.toFixed(1)} mm mean.`
        : `Yog‘ingarchilik ${dryRow.Ensemble_P_mm.toFixed(1)} mm gacha pasaygan (o‘rtacha ${pM.toFixed(1)} mm).`,
      reason: isEn
        ? `Reflects weaker moisture transport / drier speleothem-proxy signal and river flow of ${dryRow.River_Q_m3s.toFixed(1)} m³/s.`
        : `Namlik oqimining zaiflashuvi / quruqroq proksi signali bilan bog‘liq; shu yil daryo oqimi ${dryRow.River_Q_m3s.toFixed(1)} m³/s bo‘lgan.`,
      color: "#d97706",
      bg: "#fffbeb"
    });
  }
  if (pS > 0.2 && wetRow.Ensemble_P_mm >= pM + 0.9 * pS) {
    anomalies.push({
      type: isEn ? "High Moisture Anomaly" : "Yuqori Namlik Anomaliyasi",
      year: `${wetRow.year_CE} CE`,
      detail: isEn
        ? `Precipitation rose to ${wetRow.Ensemble_P_mm.toFixed(1)} mm vs ${pM.toFixed(1)} mm mean.`
        : `Yog‘ingarchilik ${wetRow.Ensemble_P_mm.toFixed(1)} mm gacha ko‘tarilgan (o‘rtacha ${pM.toFixed(1)} mm).`,
      reason: isEn
        ? `Reflects stronger westerly moisture inflow / wetter proxy anomaly and river flow of ${wetRow.River_Q_m3s.toFixed(1)} m³/s.`
        : `Nam havo oqimining kuchayishi / namroq proksi signali bilan bog‘liq; shu yil daryo oqimi ${wetRow.River_Q_m3s.toFixed(1)} m³/s bo‘lgan.`,
      color: "#2563eb",
      bg: "#eff6ff"
    });
  }

  const qs = ml.map(r => r.River_Q_m3s);
  const qM = mean(qs), qS = std(qs, qM);
  const lowQRow = ml.reduce((best, r) => r.River_Q_m3s < best.River_Q_m3s ? r : best, ml[0]);
  if (qS > 0.5 && lowQRow.River_Q_m3s <= qM - 0.9 * qS) {
    anomalies.push({
      type: isEn ? "Low River Discharge" : "Daryo Oqimining Keskin Kamayishi",
      year: `${lowQRow.year_CE} CE`,
      detail: isEn
        ? `River flow fell to ${lowQRow.River_Q_m3s.toFixed(1)} m³/s vs ${qM.toFixed(1)} m³/s mean.`
        : `Daryo oqimi ${lowQRow.River_Q_m3s.toFixed(1)} m³/s gacha kamaygan (o‘rtacha ${qM.toFixed(1)} m³/s).`,
      reason: isEn
        ? `Driven by lower basin precipitation (${lowQRow.Ensemble_P_mm.toFixed(1)} mm) and reduced upstream runoff.`
        : `Havzadagi kamroq yog‘ingarchilik (${lowQRow.Ensemble_P_mm.toFixed(1)} mm) va yuqori oqim suvining kamayishi bilan bog‘liq.`,
      color: "#7c3aed",
      bg: "#f5f3ff"
    });
  }

  const uncRow = ml.reduce((best, r) => r.Uncertainty_C > best.Uncertainty_C ? r : best, ml[0]);
  if (uncRow.Uncertainty_C > 0.35) {
    anomalies.push({
      type: isEn ? "High ML Spread (±σ)" : "ML Ansamblda Yuqori Noaniqlik (±σ)",
      year: `${uncRow.year_CE} CE`,
      detail: isEn
        ? `Ensemble spread reached ±${uncRow.Uncertainty_C.toFixed(2)}°C (RF/GBR/GPR dispersion).`
        : `Model tafovuti ±${uncRow.Uncertainty_C.toFixed(2)}°C ga yetgan (RF, GBR va GPR algoritmlari farqi).`,
      reason: isEn
        ? `Caused by stronger proxy/forcing variability in this year, increasing divergence among the Top-3 ML models.`
        : `Shu yildagi proksi yoki tashqi forse (quyosh/vulqon/namlik) signallarining keskin o‘zgarishi modellarda tafovutni oshirgan.`,
      color: "#0f766e",
      bg: "#f0fdfa"
    });
  }

  if (!anomalies.length) {
    box.innerHTML = `<div style="font-size:13px; color:#334155;">${isEn ? "No sharp anomalies exceeded thresholds in this period." : "Ushbu davrda keskin chegaradan chiqqan anomaliya aniqlanmadi."}</div>`;
    return;
  }

  const reasonLbl = isEn ? "Cause:" : "Sababi:";
  box.innerHTML = anomalies.map(a => `
    <div style="background:${a.bg}; border:1px solid #e2e8f0; border-left:4px solid ${a.color}; border-radius:10px; padding:11px 13px; display:flex; flex-direction:column; justify-content:space-between; gap:6px;">
      <div>
        <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
          <b style="font-size:13px; color:#0f172a;">${a.type}</b>
          <span style="font-size:11.5px; font-weight:700; color:${a.color}; background:#fff; padding:2px 8px; border-radius:8px; border:1px solid #e2e8f0;">${a.year}</span>
        </div>
        <div style="font-size:12.5px; color:#334155; line-height:1.45;">${a.detail}</div>
      </div>
      <div style="font-size:12px; color:#1e293b; background:rgba(255,255,255,.75); padding:7px 9px; border-radius:7px; border:1px dashed #cbd5e1; line-height:1.4;">
        <b>${reasonLbl}</b> ${a.reason}
      </div>
    </div>
  `).join("");
}


function refreshExportPanel() {
  const sumBox = document.getElementById("exportStatusSummary");
  const linksBox = document.getElementById("exportFileLinks");
  if (!sumBox || !linksBox) return;
  const isEn = currentLang === "en";

  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  const botText = document.getElementById("botOutputBox")?.innerText?.trim() || "";
  const hasBot = !!(hasSite && botText && !botText.includes("Avval tahlil natijalarini hisoblang"));

  const st1 = hasSite
    ? (isEn ? `Site Analysis: Ready (${lastAnalysisData.label}, ${lastAnalysisData.start}–${lastAnalysisData.end} CE)` : `Yakka yodgorlik tahlili: Tayyor (${lastAnalysisData.label}, ${lastAnalysisData.start}–${lastAnalysisData.end} CE)`)
    : (isEn ? "Site Analysis: Not run yet" : "Yakka yodgorlik tahlili: Hali bajarilmagan");

  const st2 = hasCmp
    ? (isEn ? `Comparison: Ready (${lastCompareData.summary.length} sites)` : `Qiyosiy tahlil: Tayyor (${lastCompareData.summary.length} ta yodgorlik)`)
    : (isEn ? "Comparison: Not run yet" : "Qiyosiy tahlil: Hali bajarilmagan");

  const st3 = hasBot
    ? (isEn ? "Bot & Anomalies: Ready" : "Bot va Anomaliyalar: Tayyor")
    : (isEn ? "Bot & Anomalies: Pending" : "Bot va Anomaliyalar: Kutilmoqda");

  sumBox.innerHTML = `<b>${isEn ? "Available Results:" : "Mavjud natijalar:"}</b> ${st1} &nbsp;|&nbsp; ${st2} &nbsp;|&nbsp; ${st3}`;

  let linksHtml = "";
  if (hasSite) {
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#059669;" href="/download?file=${encodeURIComponent(lastAnalysisData.ml_csv)}">ML CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#0284c7;" href="/download?file=${encodeURIComponent(lastAnalysisData.season_csv)}">4-Season CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#2563eb;" href="/download?file=${encodeURIComponent(lastAnalysisData.ml_html)}" target="_blank">Site HTML</a>`;
  }
  if (hasCmp) {
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#0f766e;" href="/download?file=${encodeURIComponent(lastCompareData.csv)}">Compare CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#4f46e5;" href="/download?file=${encodeURIComponent(lastCompareData.html)}" target="_blank">Compare HTML</a>`;
  }
  linksBox.innerHTML = linksHtml;
}


function exportAllResultsPdf() {
  const isEn = currentLang === "en";
  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  if (!hasSite && !hasCmp) {
    alert(isEn ? "Run site analysis or comparison first." : "Avval kamida bitta tahlil yoki solishtirishni bajaring.");
    return;
  }


  function localizeBotHtmlForReport(rawHtml, lang) {
    if (lang !== "en" || !rawHtml) return rawHtml || "";
    return rawHtml
      .replace("Fasllik Natijalar Tahlili", "Seasonal Results Analysis")
      .replace("Fasllik harorat rejimi[^:]*:", "Seasonal temperature regime (Min / Mean / Max):")
      .replace("Qish:", "Winter:")
      .replace("Bahor:", "Spring:")
      .replace("Yoz:", "Summer:")
      .replace("Kuz:", "Autumn:")
      .replace("o[‘’']rtacha", "mean")
      .replace("maksimal o[‘’']rtacha", "mean max")
      .replace("diapazon:", "range:")
      .replace("eng sovuq qish:", "coldest winter:")
      .replace("eng issiq yoz:", "hottest summer:")
      .replace("davr oxirida qish min o[‘’']zgarishi:", "end-of-period winter min change:")
      .replace("davr oxirida yoz max o[‘’']zgarishi:", "end-of-period summer max change:")
      .replace("Yog[‘’']in va daryo oqimi:", "Precipitation & river discharge:")
      .replace("Yillik o[‘’']rtacha yog[‘’']ingarchilik", "Mean annual precipitation")
      .replace("o[‘’']zgarish:", "change:")
      .replace("eng nam:", "wettest:")
      .replace("eng qurg[‘’']oqchil:", "driest:")
      .replace("Daryo oqimi o[‘’']rtacha", "Mean river discharge")
      .replace("Tuproq, ekin va ML aniqligi:", "Soil, crop & ML accuracy:")
      .replace("Tuproq boniteti", "Soil suitability score")
      .replace("dominant tavsiya etilgan ekin", "dominant recommended crop")
      .replace("davrda", "periods")
      .replace("Top-3 ML ansambl o[‘’']rtacha noaniqligi", "Top-3 ML ensemble mean uncertainty")
      .replace("Mavzuga oid manba qidiruvi:", "Topic literature search:")
      .replace("da ", " at ");
  }

  const botHtml = localizeBotHtmlForReport(document.getElementById("botOutputBox")?.innerHTML || "", currentLang);
  const anomHtml = document.getElementById("anomalyListBox")?.innerHTML || "";

  let siteBlock = "";
  if (hasSite) {
    const ml = lastAnalysisData.ml_records;
    const sn = lastAnalysisData.season_records || [];
    const avgT = (ml.reduce((a, b) => a + b.Ensemble_T_C, 0) / ml.length).toFixed(2);
    const avgP = (ml.reduce((a, b) => a + b.Ensemble_P_mm, 0) / ml.length).toFixed(1);
    const avgQ = (ml.reduce((a, b) => a + b.River_Q_m3s, 0) / ml.length).toFixed(1);

    const mlRows = ml.map(r => `
      <tr>
        <td>${r.year_CE} CE</td>
        <td><b>${r.Ensemble_T_C.toFixed(2)} ±${r.Uncertainty_C.toFixed(2)}°C</b></td>
        <td>${r.Ensemble_Feels_C.toFixed(2)}°C</td>
        <td>${r.Ensemble_P_mm.toFixed(1)} mm</td>
        <td>${r.River_Q_m3s.toFixed(1)} m³/s</td>
        <td>${translateCrop(r.Best_Crop)}</td>
      </tr>
    `).join("");

    const snRows = sn.map(r => `
      <tr>
        <td>${r.year_CE} CE</td>
        <td>${r.Qish_min}° / ${r.Qish_mean}° / ${r.Qish_max}°</td>
        <td>${r.Bahor_min}° / ${r.Bahor_mean}° / ${r.Bahor_max}°</td>
        <td>${r.Yoz_min}° / ${r.Yoz_mean}° / ${r.Yoz_max}°</td>
        <td>${r.Kuz_min}° / ${r.Kuz_mean}° / ${r.Kuz_max}°</td>
      </tr>
    `).join("");

    siteBlock = `
      <h2>1. ${translateSiteName(lastAnalysisData.label)} (${lastAnalysisData.start}–${lastAnalysisData.end} CE)</h2>
      <p><b>${isEn ? "Coordinates:" : "Koordinatalar:"}</b> ${lastAnalysisData.lat}°N, ${lastAnalysisData.lon}°E |
      <b>${isEn ? "Soil:" : "Tuproq:"}</b> ${uzpFmtScore(lastAnalysisData.soil_score)}/100 |
      <b>${isEn ? "Mean T / Precip / Q:" : "O‘rtacha T / Yog‘in / Q:"}</b> ${avgT}°C | ${avgP} mm | ${avgQ} m³/s</p>
      <table>
        <thead><tr><th>CE</th><th>Ensemble T (±σ)</th><th>Feels-Like</th><th>Precip</th><th>River Q</th><th>Best Crop</th></tr></thead>
        <tbody>${mlRows}</tbody>
      </table>
      <h3>${isEn ? "4-Season Extremes (Min / Mean / Max °C)" : "4 Fasl Ekstremumlari (Min / O‘rt / Max °C)"}</h3>
      <table>
        <thead><tr><th>CE</th><th>${isEn ? "Winter" : "Qish"}</th><th>${isEn ? "Spring" : "Bahor"}</th><th>${isEn ? "Summer" : "Yoz"}</th><th>${isEn ? "Autumn" : "Kuz"}</th></tr></thead>
        <tbody>${snRows}</tbody>
      </table>
    `;
  }

  let cmpBlock = "";
  if (hasCmp) {
    const cmpRows = lastCompareData.summary.map(r => `
      <tr>
        <td><b>${translateSiteName(r.name)}</b></td>
        <td>${uzpFmtScore(r.soil_score)}/100</td>
        <td>${r.avg_T_C}°C</td>
        <td>${r.qish_min_C}° / ${r.qish_mean_C}°</td>
        <td>${r.yoz_mean_C}° / ${r.yoz_max_C}°</td>
        <td>${r.avg_P_mm} mm</td>
        <td>${r.avg_River_Q} m³/s</td>
        <td>${translateCrop(r.best_crop)}</td>
      </tr>
    `).join("");

    cmpBlock = `
      <h2>2. ${isEn ? "Cross-Oasis Comparison" : "Vohalararo Qiyosiy Tahlil"} (${lastCompareData.start}–${lastCompareData.end} CE)</h2>
      <table>
        <thead><tr><th>Site</th><th>Soil</th><th>Mean T</th><th>Winter</th><th>Summer</th><th>Precip</th><th>River Q</th><th>Crop</th></tr></thead>
        <tbody>${cmpRows}</tbody>
      </table>
    `;
  }

  const win = window.open("", "_blank");
  if (!win) {
    alert(isEn ? "Allow pop-ups for localhost." : "Pop-up oynalarga ruxsat bering.");
    return;
  }

  win.document.write(`<!doctype html><html lang="${currentLang}"><head><meta charset="utf-8"><title>UzPaC Report</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; color: #0f172a; margin: 20px; font-size: 11.5px; }
    h1 { font-size: 19px; margin: 0 0 6px 0; }
    h2 { font-size: 14px; margin: 16px 0 6px 0; border-bottom: 1px solid #cbd5e1; padding-bottom: 3px; }
    h3 { font-size: 12.5px; margin: 12px 0 6px 0; }
    table { width: 100%; border-collapse: collapse; margin-top: 6px; }
    th, td { border: 1px solid #cbd5e1; padding: 5px 7px; text-align: center; }
    th { background: #f1f5f9; }
    .no-print { margin-bottom: 12px; }
    @media print { .no-print { display: none; } body { margin: 8px; } }
  </style></head><body>
    <div class="no-print"><button onclick="window.print()" style="padding:8px 16px; font-weight:700;">PDF / Print</button></div>
    <h1>UzPaC — ${isEn ? "Analytical Report" : "Tahliliy Hisobot"}</h1>
    <div style="color:#64748b; margin-bottom:10px;">${new Date().toLocaleString()}</div>
    ${siteBlock}
    ${cmpBlock}
    <h2>3. ${isEn ? "Anomalies & Bot Analysis" : "Anomaliyalar va Bot Tahlili"}</h2>
    <div>${anomHtml}</div>
    <div style="margin-top:10px;">${botHtml}</div>
  </body></html>`);
  win.document.close();
  win.focus();
  setTimeout(() => { try { win.print(); } catch (e) {} }, 250);
}

function downloadFullSessionJson() {
  const botText = document.getElementById("botOutputBox")?.innerText?.trim() || "";
  const anomCards = Array.from(document.querySelectorAll("#anomalyListBox > div")).map(d => d.innerText.trim());
  const payload = {
    exported_at: new Date().toISOString(),
    language: currentLang,
    site_analysis: lastAnalysisData || null,
    multi_site_comparison: lastCompareData || null,
    bot_analysis_text: botText,
    anomalies_summary: anomCards
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "uzpaleoclim_all_results.json";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

function renderAnalysisData(data) {
  lastAnalysisData = data;
  detectAndRenderAnomalies(data);
  document.getElementById("outputArea").style.display = "block";
  const siteDisp = translateSiteName(data.label);
  document.getElementById("resTitle").innerText = `${siteDisp} (${data.lat}°N, ${data.lon}°E) — ${data.start}–${data.end} CE`;
  document.getElementById("downloadLinks").innerHTML = `
    <a class="btn-sec" style="background:#059669;" href="/download?file=${encodeURIComponent(data.ml_csv)}">${currentLang === "en" ? "ML Ensemble CSV" : "ML Ansambl CSV"}</a>
    <a class="btn-sec" style="background:#0284c7;" href="/download?file=${encodeURIComponent(data.season_csv)}">${currentLang === "en" ? "4-Season CSV" : "4 Fasl CSV"}</a>
    <a class="btn-sec" style="background:#7c3aed;" href="/download?file=${encodeURIComponent(data.ml_html)}" target="_blank">${currentLang === "en" ? "Full HTML Report" : "To'liq HTML Hisobot"}</a>
  `;
  const ml = data.ml_records, sn = data.season_records;
  const avgT = (ml.reduce((a, b) => a + b.Ensemble_T_C, 0) / ml.length).toFixed(2);
  const avgP = (ml.reduce((a, b) => a + b.Ensemble_P_mm, 0) / ml.length).toFixed(1);
  const maxYoz = Math.max(...sn.map(r => r.Yoz_max)).toFixed(1);
  const minQish = Math.min(...sn.map(r => r.Qish_min)).toFixed(1);
  const extLbl = currentLang === "en" ? "ext:" : "ekst:";

  document.getElementById("kpiRow").innerHTML = `
    <div class="kpi"><div class="k-lbl">${tStr("ct_soil")}</div><div class="k-val">${uzpFmtScore(data.soil_score)}/100</div></div>
    <div class="kpi"><div class="k-lbl">${currentLang === "en" ? "Mean Annual T / Precip" : "O'rtacha Yillik T / Yog'in"}</div><div class="k-val">${avgT}°C | ${avgP} mm</div></div>
    <div class="kpi"><div class="k-lbl">${currentLang === "en" ? "Winter Min .. Summer Max" : "Qish Min .. Yoz Max"}</div><div class="k-val">${minQish}°C .. ${maxYoz}°C</div></div>
    <div class="kpi"><div class="k-lbl">${tStr("ct_crop")}</div><div class="k-val">${translateCrop(ml[0].Best_Crop)}</div></div>
  `;

  document.getElementById("mlTable").innerHTML = ml.map(r => `
    <tr>
      <td><b>${r.year_CE} CE</b></td><td>${r.RF_T_C.toFixed(2)}°</td><td>${r.GBR_T_C.toFixed(2)}°</td><td>${r.GPR_T_C.toFixed(2)}°</td>
      <td style="background:#dcfce7;"><b>${r.Ensemble_T_C.toFixed(2)} ±${r.Uncertainty_C.toFixed(2)} °C</b></td>
      <td style="background:#fef3c7;"><b>${r.Ensemble_Feels_C.toFixed(2)} °C</b></td>
      <td><b>${r.Ensemble_P_mm.toFixed(1)} mm</b></td><td>${r.River_Q_m3s.toFixed(1)} m³/s</td>
      <td>${translateCrop(r.Best_Crop)}</td>
    </tr>
  `).join("");

  document.getElementById("seasonTable").innerHTML = sn.map(r => `
    <tr>
      <td><b>${r.year_CE} CE</b></td>
      <td style="background:#eff6ff;">${r.Qish_min}° / <b>${r.Qish_mean}°</b> / ${r.Qish_max}° <small style="color:#64748b">(${extLbl} ${r.Qish_ext_min}°)</small></td>
      <td style="background:#f0fdf4;">${r.Bahor_min}° / <b>${r.Bahor_mean}°</b> / ${r.Bahor_max}°</td>
      <td style="background:#fef2f2;">${r.Yoz_min}° / <b>${r.Yoz_mean}°</b> / ${r.Yoz_max}° <small style="color:#64748b">(${extLbl} ${r.Yoz_ext_max}°)</small></td>
      <td style="background:#fffbeb;">${r.Kuz_min}° / <b>${r.Kuz_mean}°</b> / ${r.Kuz_max}°</td>
    </tr>
  `).join("");

  drawLineChart("tempChart", ml.map(r => r.year_CE), ml.map(r => r.Ensemble_T_C), ml.map(r => r.Ensemble_Feels_C), "#dc2626", "#d97706", currentLang === "en" ? "Air T (°C)" : "Havo T (°C)", currentLang === "en" ? "Feels-Like (°C)" : "His qil. T (°C)");
  drawLineChart("precipChart", ml.map(r => r.year_CE), ml.map(r => r.Ensemble_P_mm), ml.map(r => r.River_Q_m3s), "#2563eb", "#059669", currentLang === "en" ? "Precip (mm)" : "Yog'in (mm)", currentLang === "en" ? "River Q (m³/s)" : "Daryo Q (m³/s)");
  drawLineChart("seasonChart", sn.map(r => r.year_CE), sn.map(r => r.Yoz_max), sn.map(r => r.Qish_min), "#e11d48", "#0284c7", currentLang === "en" ? "Summer Max (°C)" : "Yoz Max (°C)", currentLang === "en" ? "Winter Min (°C)" : "Qish Min (°C)");
}

async function runAll() {
  const btn = document.getElementById("runBtn");
  btn.disabled = true; btn.innerText = currentLang === "en" ? "Computing..." : "Hisoblanmoqda...";
  const q = new URLSearchParams({
    name: document.getElementById("siteName").value, lat: document.getElementById("lat").value,
    lon: document.getElementById("lon").value, start: document.getElementById("start").value,
    end: document.getElementById("end").value, step: document.getElementById("step").value
  });
  try {
    const resp = await fetch("/api/run_all?" + q.toString());
    const data = await resp.json();
    renderAnalysisData(data);
    runFreeAiBot();
    refreshExportPanel();
  } catch (e) {
    alert("Error: " + e);
  } finally {
    btn.disabled = false; btn.innerText = tStr("btn_run");
  }
}

function drawMultiSeries(svgId, seriesObj, metricKey) {
  const svg = document.getElementById(svgId);
  const colors = ["#dc2626", "#2563eb", "#059669", "#d97706", "#7c3aed", "#0891b2", "#be123c"];
  const names = Object.keys(seriesObj);
  if (!names.length) return;
  const years = seriesObj[names[0]].years;
  let allVals = [];
  names.forEach(n => { allVals = allVals.concat(seriesObj[n][metricKey]); });
  let minV = Math.min(...allVals), maxV = Math.max(...allVals);
  if (maxV - minV < 0.5) { minV -= 0.5; maxV += 0.5; }
  const w = 460, h = 195, padL = 42, padR = 14, padT = 26, padB = 26;
  const xStep = (w - padL - padR) / Math.max(years.length - 1, 1);
  const yScale = v => padT + (h - padT - padB) * (1 - (v - minV) / (maxV - minV));
  let paths = "", legends = "", xLabels = "";
  names.forEach((n, idx) => {
    const c = colors[idx % colors.length];
    const arr = seriesObj[n][metricKey];
    let d = "";
    arr.forEach((val, i) => {
      const x = padL + i * xStep, y = yScale(val);
      d += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y.toFixed(1) + " ";
      paths += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.7" fill="${c}"><title>${translateSiteName(n)} (${years[i]} CE): ${val}</title></circle>`;
    });
    paths += `<path d="${d}" fill="none" stroke="${c}" stroke-width="2"/>`;
    const lx = padL + (idx % 3) * 138, ly = idx < 3 ? 10 : 21;
    legends += `<rect x="${lx}" y="${ly-5}" width="8" height="4" fill="${c}"/><text x="${lx+11}" y="${ly}" font-size="9.5" fill="#1e293b">${translateSiteName(n).split(" ")[0]}</text>`;
  });
  const labelEvery = Math.max(1, Math.ceil(years.length / 7));
  years.forEach((yr, i) => {
    if (i % labelEvery === 0 || i === years.length - 1) {
      const x = padL + i * xStep;
      xLabels += `<text x="${x.toFixed(1)}" y="${h - 7}" font-size="9.5" fill="#475569" text-anchor="middle">${yr}</text>`;
    }
  });
  svg.innerHTML = `<line x1="${padL}" y1="${padT}" x2="${padL}" y2="${h-padB}" stroke="#cbd5e1"/><line x1="${padL}" y1="${h-padB}" x2="${w-padR}" y2="${h-padB}" stroke="#cbd5e1"/><text x="5" y="${padT+6}" font-size="10" fill="#64748b">${maxV.toFixed(1)}</text><text x="5" y="${h-padB}" font-size="10" fill="#64748b">${minV.toFixed(1)}</text>${paths}${legends}${xLabels}`;
}

let selectedCompareKeys = ["site_0", "site_1", "site_2", "site_3", "site_4"];
let lastCompareData = null;

function renderCompareChips() {
  const box = document.getElementById("selectedChips");
  if (!box) return;
  box.innerHTML = selectedCompareKeys.map(k => {
    const label = PRESETS[k] ? translateSiteName(PRESETS[k].name) : k;
    return `<span style="background:#e0f2fe;color:#0369a1;padding:5px 10px;border-radius:16px;font-size:12px;font-weight:600;display:inline-flex;align-items:center;gap:6px;">${label} <b onclick="removeCompareKey('${k}')" style="cursor:pointer;color:#be123c;">×</b></span>`;
  }).join("");
}

function addSiteToCompare() {
  const k = document.getElementById("cmpSiteSelect").value;
  if (k && k !== "custom" && !selectedCompareKeys.includes(k)) {
    selectedCompareKeys.push(k);
    renderCompareChips();
  }
}

function removeCompareKey(k) {
  selectedCompareKeys = selectedCompareKeys.filter(x => x !== k);
  renderCompareChips();
}

function redrawCompareCharts() {
  if (!lastCompareData) return;
  const mL = document.getElementById("metricLeft");
  const mR = document.getElementById("metricRight");
  document.getElementById("cmpLeftTitle").innerText = mL.options[mL.selectedIndex].text;
  document.getElementById("cmpRightTitle").innerText = mR.options[mR.selectedIndex].text;
  drawMultiSeries("cmpTempSvg", lastCompareData.series, mL.value);
  drawMultiSeries("cmpPrecipSvg", lastCompareData.series, mR.value);
  refreshExportPanel();
}

function renderCompareData(data) {
  lastCompareData = data;
  document.getElementById("compareResultArea").style.display = "block";
  document.getElementById("cmpTitle").innerText = currentLang === "en"
    ? `${data.summary.length} Sites Comparative Results (${data.start}–${data.end} CE)`
    : `${data.summary.length} ta Yodgorlik Qiyosiy Natijasi (${data.start}–${data.end} CE)`;
  document.getElementById("cmpDownloads").innerHTML = `
    <a class="btn-sec" style="background:#059669;" href="/download?file=${encodeURIComponent(data.csv)}">CSV</a>
    <a class="btn-sec" style="background:#7c3aed;" href="/download?file=${encodeURIComponent(data.html)}" target="_blank">HTML</a>
  `;
  document.getElementById("cmpTableBody").innerHTML = data.summary.map(r => `
    <tr>
      <td><b>${translateSiteName(r.name)}</b><br><small style="color:#64748b">${r.lat}°N, ${r.lon}°E</small></td>
      <td><b>${uzpFmtScore(r.soil_score)}</b>/100</td>
      <td style="background:#fef2f2;"><b>${r.avg_T_C}°C</b></td>
      <td>${r.avg_Feels_C}°C</td>
      <td style="background:#eff6ff;">${r.qish_min_C}° / <b>${r.qish_mean_C}°</b></td>
      <td style="background:#f0fdf4;">${r.bahor_mean_C}°C</td>
      <td style="background:#fff1f2;"><b>${r.yoz_mean_C}°</b> / ${r.yoz_max_C}°</td>
      <td style="background:#fffbeb;">${r.kuz_mean_C}°C</td>
      <td style="background:#ecfdf5;"><b>${r.avg_P_mm} mm</b></td>
      <td><b>${r.avg_River_Q} m³/s</b></td>
      <td><b>${translateCrop(r.best_crop)}</b></td>
    </tr>
  `).join("");
  redrawCompareCharts();
}

async function runCompare() {
  if (selectedCompareKeys.length < 2) { alert(currentLang === "en" ? "Select at least 2 sites." : "Kamida 2 ta yodgorlikni tanlang."); return; }
  const btn = document.getElementById("cmpBtn");
  btn.disabled = true; btn.innerText = currentLang === "en" ? "Comparing..." : "Solishtirilmoqda...";
  const q = new URLSearchParams({
    sites: selectedCompareKeys.join(","),
    start: document.getElementById("start").value,
    end: document.getElementById("end").value,
    step: document.getElementById("step").value
  });
  try {
    const resp = await fetch("/api/compare?" + q.toString());
    const data = await resp.json();
    renderCompareData(data);
  } catch (e) {
    alert("Error: " + e);
  } finally {
    btn.disabled = false; btn.innerText = tStr("btn_cmp");
  }
}

let lastFeedbackItems = null;
function renderFeedbackItems(items) {
  lastFeedbackItems = items;
  const boxes = [document.getElementById("fbList"), document.getElementById("wFbList")].filter(Boolean);
  if (!boxes.length) return;
  if (!items.length) {
    boxes.forEach(b => b.innerHTML = `<div style="font-size:12.5px; color:#64748b; font-style:italic;">${tStr("empty_fb")}</div>`);
    return;
  }
  const htmlStr = items.map(it => `
    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-left:4px solid #0f766e; border-radius:8px; padding:11px 14px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px; flex-wrap:wrap; gap:6px;">
        <div><b style="font-size:13px; color:#0f172a;">${it.author}</b> <span style="font-size:11px; background:#e0f2fe; color:#0369a1; padding:2px 8px; border-radius:10px; margin-left:6px;">${it.category}</span></div>
        <span style="font-size:11.5px; color:#64748b;">${it.created_at}</span>
      </div>
      <div style="font-size:13px; color:#334155; line-height:1.5; white-space:pre-wrap;">${it.text}</div>
    </div>
  `).join("");
  boxes.forEach(b => b.innerHTML = htmlStr);
}

async function loadFeedback() {
  try {
    const resp = await fetch("/api/feedback");
    const items = await resp.json();
    renderFeedbackItems(items);
  } catch (e) {}
}

async function submitFeedback() {
  const author = (document.getElementById("fbAuthor").value || (currentLang === "en" ? "Anonymous Researcher" : "Anonim tadqiqotchi")).trim();
  const category = document.getElementById("fbCategory").value;
  const text = document.getElementById("fbText").value.trim();
  if (!text) return;
  const resp = await fetch("/api/feedback", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ author, category, text })
  });
  if (resp.ok) { document.getElementById("fbText").value = ""; await loadFeedback(); }
}

async function submitWelcomeFeedback() {
  const author = (document.getElementById("wFbAuthor").value || (currentLang === "en" ? "Anonymous User" : "Anonim foydalanuvchi")).trim();
  const category = document.getElementById("wFbCategory").value;
  const text = document.getElementById("wFbText").value.trim();
  if (!text) return;
  const resp = await fetch("/api/feedback", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ author, category, text })
  });
  if (resp.ok) { document.getElementById("wFbText").value = ""; await loadFeedback(); }
}


async 
  function translateBotTextToEn(str) {
    if (!str) return "";
    return str
      .replace("Fasllik Natijalar Tahlili", "Seasonal Results Analysis")
      // fixed syntax error line
      .replace("Qish:", "Winter:")
      .replace("Bahor:", "Spring:")
      .replace("Yoz:", "Summer:")
      .replace("Kuz:", "Autumn:")
      .replace("o[‘’']rtacha", "mean")
      .replace("maksimal o[‘’']rtacha", "mean max")
      .replace("diapazon:", "range:")
      .replace("eng sovuq qish:", "coldest winter:")
      .replace("eng issiq yoz:", "hottest summer:")
      .replace("davr oxirida qish min o[‘’']zgarishi:", "end-of-period winter min change:")
      .replace("davr oxirida yoz max o[‘’']zgarishi:", "end-of-period summer max change:")
      .replace("Yog[‘’']in va daryo oqimi:", "Precipitation & river discharge:")
      .replace("Yillik o[‘’']rtacha yog[‘’']ingarchilik", "Mean annual precipitation")
      .replace("o[‘’']zgarish:", "change:")
      .replace("eng nam:", "wettest:")
      .replace("eng qurg[‘’']oqchil:", "driest:")
      .replace("Daryo oqimi o[‘’']rtacha", "Mean river discharge")
      .replace("Tuproq, ekin va ML aniqligi:", "Soil, crop & ML accuracy:")
      .replace("Tuproq boniteti", "Soil suitability score")
      .replace("dominant tavsiya etilgan ekin", "dominant recommended crop")
      .replace("davrda", "periods")
      .replace("Top-3 ML ansambl o[‘’']rtacha noaniqligi", "Top-3 ML ensemble mean uncertainty")
      .replace("Mavzuga oid manba qidiruvi:", "Topic literature search:")
      .replace("\bda\b", "at");
  }
function runFreeAiBot() {
  const enBotText = (s) => (currentLang === 'en' ? translateBotTextToEn(s) : s);
  const isEn = (currentLang === "en");
  const out = document.getElementById("botOutputBox");
  const btn = document.getElementById("botRunBtn");
  const siteRaw = (document.getElementById("siteName")?.value || "Axsikent").trim();
  const cleanPlace = siteRaw.replace(/\\(.*?\\)/g, "").trim();
  const qRaw = (document.getElementById("botQueryInput")?.value || "").trim().toLowerCase();
  const topic = document.getElementById("botTopicSelect")?.value || "archaeology paleoclimate";

  if (!lastAnalysisData || !lastAnalysisData.ml_records || !lastAnalysisData.ml_records.length) {
    out.innerHTML = `<div style="color:#b45309;"><b>Diqqat:</b> Avval tahlil natijalarini hisoblang (<b>Barchasini Hisoblash</b>), shundan so‘ng bot aynan o‘sha natija raqamlarini tahlil qiladi.</div>`;
    return;
  }

  const ml = lastAnalysisData.ml_records;
  const sn = lastAnalysisData.season_records || [];
  const n = ml.length;

  const precips = ml.map(r => r.Ensemble_P_mm);
  const rivers = ml.map(r => r.River_Q_m3s);
  const uncerts = ml.map(r => r.Uncertainty_C);

  const avgP = (precips.reduce((a, b) => a + b, 0) / n).toFixed(1);
  const deltaP = (precips[n - 1] - precips[0]).toFixed(1);
  const wetRow = ml.reduce((best, r) => r.Ensemble_P_mm > best.Ensemble_P_mm ? r : best, ml[0]);
  const dryRow = ml.reduce((best, r) => r.Ensemble_P_mm < best.Ensemble_P_mm ? r : best, ml[0]);

  const avgQ = (rivers.reduce((a, b) => a + b, 0) / n).toFixed(1);
  const deltaQ = (rivers[n - 1] - rivers[0]).toFixed(1);
  const avgUnc = (uncerts.reduce((a, b) => a + b, 0) / n).toFixed(2);

  let seasonalTempHtml = "";
  let minWinter = null, maxSummer = null;
  if (sn.length) {
    const sCount = sn.length;
    const wMinAvg = (sn.reduce((a, b) => a + b.Qish_min, 0) / sCount).toFixed(1);
    const wMeanAvg = (sn.reduce((a, b) => a + b.Qish_mean, 0) / sCount).toFixed(1);
    const wMaxAvg = (sn.reduce((a, b) => a + b.Qish_max, 0) / sCount).toFixed(1);

    const spMinAvg = (sn.reduce((a, b) => a + b.Bahor_min, 0) / sCount).toFixed(1);
    const spMeanAvg = (sn.reduce((a, b) => a + b.Bahor_mean, 0) / sCount).toFixed(1);
    const spMaxAvg = (sn.reduce((a, b) => a + b.Bahor_max, 0) / sCount).toFixed(1);

    const suMinAvg = (sn.reduce((a, b) => a + b.Yoz_min, 0) / sCount).toFixed(1);
    const suMeanAvg = (sn.reduce((a, b) => a + b.Yoz_mean, 0) / sCount).toFixed(1);
    const suMaxAvg = (sn.reduce((a, b) => a + b.Yoz_max, 0) / sCount).toFixed(1);

    const auMinAvg = (sn.reduce((a, b) => a + b.Kuz_min, 0) / sCount).toFixed(1);
    const auMeanAvg = (sn.reduce((a, b) => a + b.Kuz_mean, 0) / sCount).toFixed(1);
    const auMaxAvg = (sn.reduce((a, b) => a + b.Kuz_max, 0) / sCount).toFixed(1);

    const dSummer = (sn[sCount - 1].Yoz_max - sn[0].Yoz_max).toFixed(1);
    const dWinter = (sn[sCount - 1].Qish_min - sn[0].Qish_min).toFixed(1);

    minWinter = sn.reduce((best, r) => r.Qish_min < best.Qish_min ? r : best, sn[0]);
    maxSummer = sn.reduce((best, r) => r.Yoz_max > best.Yoz_max ? r : best, sn[0]);

    seasonalTempHtml = `
      <div>
        <b>1. Fasllik harorat rejimi (Min / O‘rt / Max):</b>
        <ul style="margin:5px 0 6px 18px; padding:0;">
          <li><b>Qish:</b> o‘rtacha <b>${wMeanAvg}°C</b> (diapazon: <b>${wMinAvg}°C .. ${wMaxAvg}°C</b>; eng sovuq qish: <b>${minWinter.year_CE} CE</b> da <b>${minWinter.Qish_min}°C</b>, davr oxirida qish min o‘zgarishi: <b>${Number(dWinter) >= 0 ? "+" : ""}${dWinter}°C</b>).</li>
          <li><b>Bahor:</b> o‘rtacha <b>${spMeanAvg}°C</b> (diapazon: <b>${spMinAvg}°C .. ${spMaxAvg}°C</b>).</li>
          <li><b>Yoz:</b> o‘rtacha <b>${suMeanAvg}°C</b>, maksimal o‘rtacha <b>${suMaxAvg}°C</b> (diapazon: <b>${suMinAvg}°C .. ${suMaxAvg}°C</b>; eng issiq yoz: <b>${maxSummer.year_CE} CE</b> da <b>${maxSummer.Yoz_max}°C</b>, davr oxirida yoz max o‘zgarishi: <b>${Number(dSummer) >= 0 ? "+" : ""}${dSummer}°C</b>).</li>
          <li><b>Kuz:</b> o‘rtacha <b>${auMeanAvg}°C</b> (diapazon: <b>${auMinAvg}°C .. ${auMaxAvg}°C</b>).</li>
        </ul>
      </div>
    `;
  }

  const cropCounts = {};
  ml.forEach(r => {
    const c = translateCrop(r.Best_Crop);
    cropCounts[c] = (cropCounts[c] || 0) + 1;
  });
  const topCrop = Object.entries(cropCounts).sort((a, b) => b[1] - a[1])[0];

  let focusSection = "";
  if (sn.length && (qRaw.includes("harorat") || qRaw.includes("issiq") || qRaw.includes("sovuq") || qRaw.includes("fasl") || qRaw.includes("qish") || qRaw.includes("yoz") || qRaw.includes("temp"))) {
    focusSection = `<div style="background:#fff7ed; border-left:4px solid #ea580c; padding:10px 12px; border-radius:8px; margin-bottom:10px;">
      <b>Fasllik harorat bo‘yicha maxsus tahlil:</b> Eng sovuq qish <b>${minWinter.year_CE} CE</b> (<b>${minWinter.Qish_min}°C</b>), eng issiq yoz <b>${maxSummer.year_CE} CE</b> (<b>${maxSummer.Yoz_max}°C</b>). Yillik bitta o‘rtacha o‘rniga fasllar kesimida baholash yozgi issiq va qishki sovuq ekstremumlarini aniq ajratadi.
    </div>`;
  } else if (qRaw.includes("yog") || qRaw.includes("daryo") || qRaw.includes("suv") || qRaw.includes("qurg")) {
    focusSection = `<div style="background:#eff6ff; border-left:4px solid #2563eb; padding:10px 12px; border-radius:8px; margin-bottom:10px;">
      <b>Namlik va gidrologiya tahlili:</b> Yog‘ingarchilik davr davomida <b>${Number(deltaP) >= 0 ? "+" : ""}${deltaP} mm</b> ga o‘zgardi (eng nam yil: <b>${wetRow.year_CE} CE</b> — <b>${wetRow.Ensemble_P_mm.toFixed(1)} mm</b>; eng qurg‘oqchil yil: <b>${dryRow.year_CE} CE</b> — <b>${dryRow.Ensemble_P_mm.toFixed(1)} mm</b>). Daryo oqimi o‘rtacha <b>${avgQ} m³/s</b> (o‘zgarish: <b>${Number(deltaQ) >= 0 ? "+" : ""}${deltaQ} m³/s</b>).
    </div>`;
  } else if (qRaw.includes("ekin") || qRaw.includes("tuproq") || qRaw.includes("agro")) {
    focusSection = `<div style="background:#f0fdf4; border-left:4px solid #16a34a; padding:10px 12px; border-radius:8px; margin-bottom:10px;">
      <b>Agroekologik natija tahlili:</b> Tuproq boniteti <b>${uzpFmtScore(lastAnalysisData.soil_score)}/100</b>. ${n} ta davr nuqtasining <b>${topCrop[1]}</b> tasida eng mos ekin <b>${topCrop[0]}</b> bo‘lib chiqdi.
    </div>`;
  }

  const mainAnalysisHtml = `
    <div style="background:#fff; border:1px solid #e2e8f0; border-left:4px solid #0f766e; padding:12px 14px; border-radius:8px; margin-bottom:12px;">
      <div style="font-size:14px; font-weight:700; color:#0f172a; margin-bottom:6px;">
        ${cleanPlace} (${lastAnalysisData.start}–${lastAnalysisData.end} CE) — ${isEn ? "Seasonal Results Analysis" : "Fasllik Natijalar Tahlili"}
      </div>
      ${seasonalTempHtml}
      <div style="margin-top:6px;">
        <b>2. Yog‘in va daryo oqimi:</b> Yillik o‘rtacha yog‘ingarchilik <b>${avgP} mm</b> (o‘zgarish: <b>${Number(deltaP) >= 0 ? "+" : ""}${deltaP} mm</b>; eng nam: <b>${wetRow.year_CE} CE, ${wetRow.Ensemble_P_mm.toFixed(1)} mm</b>; eng qurg‘oqchil: <b>${dryRow.year_CE} CE, ${dryRow.Ensemble_P_mm.toFixed(1)} mm</b>). Daryo oqimi o‘rtacha <b>${avgQ} m³/s</b> (<b>${Number(deltaQ) >= 0 ? "+" : ""}${deltaQ} m³/s</b>).
      </div>
      <div style="margin-top:6px;">
        <b>3. Tuproq, ekin va ML aniqligi:</b> Tuproq boniteti <b>${uzpFmtScore(lastAnalysisData.soil_score)}/100</b>, dominant tavsiya etilgan ekin — <b>${topCrop[0]}</b> (${topCrop[1]}/${n} davrda). Top-3 ML ansambl o‘rtacha noaniqligi <b>±${avgUnc}°C</b>.
      </div>
    </div>
    ${focusSection}
  `;

  btn.disabled = false;
  btn.innerText = "Natijani Tahlil Qilish";
  const qStr = `${cleanPlace} ${topic} ${qRaw}`.trim();
  const gsUrl = `https://scholar.google.com/scholar?q=${encodeURIComponent(qStr)}`;
  const oaUrl = `https://openalex.org/works?search=${encodeURIComponent(qStr)}`;

  out.innerHTML = mainAnalysisHtml + `
    <div style="display:flex; flex-wrap:wrap; gap:10px; align-items:center;">
      <span style="font-size:12px; color:#64748b; font-weight:600;">Mavzuga oid manba qidiruvi:</span>
      <a href="${gsUrl}" target="_blank" rel="noopener noreferrer" style="background:#0f766e; color:#fff; text-decoration:none; padding:6px 12px; border-radius:7px; font-size:12px; font-weight:600;">Google Scholar ↗</a>
      <a href="${oaUrl}" target="_blank" rel="noopener noreferrer" style="background:#1e3a8a; color:#fff; text-decoration:none; padding:6px 12px; border-radius:7px; font-size:12px; font-weight:600;">OpenAlex ↗</a>
    </div>
  `;
}

window.addEventListener("DOMContentLoaded", () => {
  setLang(currentLang);
  loadFeedback();
});


// === MULTI_SITE_ANOMALY_START ===
function translateBotOrAnomEn(text) {
  if (!text) return "";
  return String(text)
    .replace("Fasllik Natijalar Tahlili", "Seasonal Results Analysis")
    // fixed syntax error line
    .replace("Qish:", "Winter:")
    .replace("Bahor:", "Spring:")
    .replace("Yoz:", "Summer:")
    .replace("Kuz:", "Autumn:")
    .replace("o[‘’']rtacha", "mean")
    .replace("diapazon:", "range:")
    .replace("eng sovuq qish:", "coldest winter:")
    .replace("eng issiq yoz:", "hottest summer:")
    .replace("Yog[‘’']in va daryo oqimi:", "Precipitation & river discharge:")
    .replace("Tuproq, ekin va ML aniqligi:", "Soil, crop & ML accuracy:")
    .replace("Mavzuga oid manba qidiruvi:", "Topic literature search:");
}

function renderThreeStageAnomalies() {
  const box = document.getElementById("anomalyListBox");
  if (!box) return;
  const isEn = (typeof currentLang !== "undefined" && currentLang === "en");
  const items = (typeof lastCompareData !== "undefined" && lastCompareData && Array.isArray(lastCompareData.items))
    ? lastCompareData.items : [];
  const summary = (typeof lastCompareData !== "undefined" && lastCompareData && Array.isArray(lastCompareData.summary))
    ? lastCompareData.summary : [];

  if (items.length < 2) {
    if (typeof detectAndRenderAnomalies === "function") detectAndRenderAnomalies();
    return;
  }

  const s1 = items[0], s2 = items[1];
  const m1 = summary[0] || {}, m2 = summary[1] || {};
  const n1 = (typeof translateSiteName === "function") ? translateSiteName(s1.label || s1.name || m1.name || "Site 1") : (s1.label || s1.name || "Site 1");
  const n2 = (typeof translateSiteName === "function") ? translateSiteName(s2.label || s2.name || m2.name || "Site 2") : (s2.label || s2.name || "Site 2");

  const peakLine = (obj, sum) => {
    const recs = obj.ml_records || obj.records || [];
    if (!recs.length) return `T=${sum.avg_T_C ?? "-"}°C, P=${sum.avg_P_mm ?? "-"} mm, Q=${sum.avg_River_Q ?? "-"} m³/s`;
    let maxT = -Infinity, minT = Infinity, minP = Infinity, maxP = -Infinity;
    let yMaxT = "", yMinT = "", yMinP = "", yMaxP = "";
    for (let i = 0; i < recs.length; i++) {
      const r = recs[i];
      const t = Number(r.Ensemble_T_C ?? r.avg_T_C ?? 0);
      const p = Number(r.Ensemble_P_mm ?? r.avg_P_mm ?? 0);
      const y = r.year_CE ?? "";
      if (t > maxT) { maxT = t; yMaxT = y; }
      if (t < minT) { minT = t; yMinT = y; }
      if (p < minP) { minP = p; yMinP = y; }
      if (p > maxP) { maxP = p; yMaxP = y; }
    }
    return isEn
      ? `Warmest: ${yMaxT} (${maxT.toFixed(2)}°C) | Coldest: ${yMinT} (${minT.toFixed(2)}°C) | Dry: ${yMinP} (${minP.toFixed(1)} mm) | Wet: ${yMaxP} (${maxP.toFixed(1)} mm)`
      : `Eng issiq: ${yMaxT} (${maxT.toFixed(2)}°C) | Eng sovuq: ${yMinT} (${minT.toFixed(2)}°C) | Qurg‘oq: ${yMinP} (${minP.toFixed(1)} mm) | Nam: ${yMaxP} (${maxP.toFixed(1)} mm)`;
  };

  const t1 = Number(m1.avg_T_C ?? 0), t2 = Number(m2.avg_T_C ?? 0);
  const p1 = Number(m1.avg_P_mm ?? 0), p2 = Number(m2.avg_P_mm ?? 0);
  const q1 = Number(m1.avg_River_Q ?? 0), q2 = Number(m2.avg_River_Q ?? 0);

  box.innerHTML = `
    <div style="display:flex;flex-direction:column;gap:8px;">
      <div><b>${isEn ? "1. First Site:" : "1-bosqich:"} ${n1}</b><br>${peakLine(s1, m1)}</div>
      <div><b>${isEn ? "2. Second Site:" : "2-bosqich:"} ${n2}</b><br>${peakLine(s2, m2)}</div>
      <div><b>${isEn ? "3. Comparison:" : "3-bosqich (Solishtirish):"} ${n1} vs ${n2}</b><br>
        T: ${t1.toFixed(2)}°C vs ${t2.toFixed(2)}°C (Δ${Math.abs(t1 - t2).toFixed(2)}°C) |
        P: ${p1.toFixed(1)} vs ${p2.toFixed(1)} mm (Δ${Math.abs(p1 - p2).toFixed(1)} mm) |
        Q: ${q1.toFixed(1)} vs ${q2.toFixed(1)} m³/s (Δ${Math.abs(q1 - q2).toFixed(1)} m³/s)
      </div>
    </div>
  `;
}

document.addEventListener("click", (ev) => {
  const btn = ev.target && ev.target.closest ? ev.target.closest("button") : null;
  if (!btn) return;
  const txt = (btn.textContent || "").toLowerCase();
  if (txt.includes("compare") || txt.includes("solishtir")) {
    setTimeout(renderThreeStageAnomalies, 250);
  }
});
// === MULTI_SITE_ANOMALY_END ===

// === NATIVE_ANOMALY_HOOK_START ===
(function() {
  function tryApplyThreeStage() {
    if (typeof fillThreeStageAnomaliesFromDom === "function") {
      fillThreeStageAnomaliesFromDom();
    }
  }

  if (typeof window.detectAndRenderAnomalies === "function" && !window.detectAndRenderAnomalies._hooked3Stage) {
    const prevDetect = window.detectAndRenderAnomalies;
    const nextDetect = function() {
      const out = prevDetect.apply(this, arguments);
      setTimeout(tryApplyThreeStage, 80);
      return out;
    };
    nextDetect._hooked3Stage = true;
    window.detectAndRenderAnomalies = nextDetect;
  }

  setTimeout(tryApplyThreeStage, 300);
})();
// === NATIVE_ANOMALY_HOOK_END ===

</script>


<style>
.uzp-ch{cursor:pointer;user-select:none}
.uzp-ch::after{content:" \25be";font-size:.8em;opacity:.6}
.uzp-closed .uzp-ch::after{content:" \25b8"}
.uzp-hide{display:none !important}
</style>
<script>
(function(){
var SEL = ".card";
function mark(){
  document.querySelectorAll(SEL).forEach(function(c){
    var h = c.querySelector("h2, h3");
    if (h) h.classList.add("uzp-ch");
  });
}
document.addEventListener("click", function(e){
  var h = e.target.closest(".uzp-ch");
  if (!h) return;
  var c = h.closest(SEL);
  if (!c) return;
  var r = h;
  while (r.parentElement && r.parentElement !== c) r = r.parentElement;
  var closed = c.classList.toggle("uzp-closed");
  Array.prototype.forEach.call(c.children, function(k){
    if (k !== r) k.classList.toggle("uzp-hide", closed);
  });
});
mark();
new MutationObserver(mark).observe(document.body, {childList:true, subtree:true});
})();
</script>
<script src="/uzp_sidebar.js?v=1797020347" defer></script>
</body>
</html>
"""


class UnifiedPaleoHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        # UZP_SIDEBAR_ROUTE_START
        _uzp_path = self.path.split("?", 1)[0]
        if _uzp_path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if _uzp_path == "/uzp_sidebar.js?v=1797020347":
            from pathlib import Path as _UzpPath
            _uzp_js = _UzpPath(__file__).resolve().parent / "frontend" / "uzp_sidebar.js"
            if _uzp_js.exists():
                _uzp_bytes = _uzp_js.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(_uzp_bytes)))
                self.end_headers()
                self.wfile.write(_uzp_bytes)
                return
        # UZP_SIDEBAR_ROUTE_END
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            presets, options_html = load_presets_and_options()
            page = HTML_PAGE.replace("__PRESETS_JSON__", json.dumps(presets, ensure_ascii=False))
            page = page.replace("__OPTIONS_HTML__", options_html)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page.encode("utf-8"))


        elif parsed.path == "/api/sites_map":


            sites_out, anom_map = [], {}

            anom_csv = "results/all_sites_3stage_anomalies.csv"

            if os.path.exists(anom_csv):

                with open(anom_csv, "r", encoding="utf-8-sig") as af:

                    for r in csv.DictReader(af):

                        anom_map[r.get("Site_Name", "")] = r

            coord_csv = "results/sites_coordinates_only.csv"

            if os.path.exists(coord_csv):

                with open(coord_csv, "r", encoding="utf-8-sig") as cf:

                    for r in csv.DictReader(cf):

                        nm = r.get("Site_Name", "")

                        am = anom_map.get(nm, {})

                        try:

                            lat_v, lon_v = float(r["Lat"]), float(r["Lon"])

                            if lat_v > 50.0 and lon_v < 50.0:

                                lat_v, lon_v = lon_v, lat_v

                            sites_out.append({"name": nm, "lat": lat_v, "lon": lon_v, "s1": am.get("Stage1", ""), "s2": am.get("Stage2", ""), "s3": am.get("Stage3", "")})

                        except Exception:

                            pass

            self.send_response(200)

            self.send_header("Content-Type", "application/json; charset=utf-8")

            self.end_headers()

            self.wfile.write(json.dumps({"sites": sites_out}, ensure_ascii=False).encode("utf-8"))

            return

        elif parsed.path == "/api/run_all":
            qs = urllib.parse.parse_qs(parsed.query)
            name = qs.get("name", ["Axsikent"])[0]
            lat = float(qs.get("lat", [40.88])[0])
            lon = float(qs.get("lon", [71.45])[0])
            s_ce = int(qs.get("start", [300])[0])
            e_ce = int(qs.get("end", [400])[0])
            step = max(1, int(qs.get("step", [10])[0]))

            ml_html = run_ml_reconstruction(lat, lon, s_ce, e_ce, step, name)
            ml_csv = ml_html.replace(".html", ".csv")
            season_html = run_seasonal_paleo(lat, lon, s_ce, e_ce, step, name)
            season_csv = season_html.replace(".html", ".csv")
            soil_score = get_soilgrids_profile(lat, lon)

            with open(ml_csv, "r", encoding="utf-8") as f:
                ml_records = [{
                    "year_CE": int(r["year_CE"]),
                    "RF_T_C": float(r["RF_T_C"]),
                    "GBR_T_C": float(r["GBR_T_C"]),
                    "GPR_T_C": float(r["GPR_T_C"]),
                    "Ensemble_T_C": float(r["Ensemble_T_C"]),
                    "Uncertainty_C": float(r["Uncertainty_C"]),
                    "Ensemble_Feels_C": float(r["Ensemble_Feels_C"]),
                    "Ensemble_P_mm": float(r["Ensemble_P_mm"]),
                    "River_Q_m3s": float(r["River_Q_m3s"]),
                    "Best_Crop": r["Best_Crop"],
                } for r in csv.DictReader(f)]

            with open(season_csv, "r", encoding="utf-8") as f:
                season_records = [{
                    "year_CE": int(r["year_CE"]),
                    "Qish_min": float(r["Qish_min"]), "Qish_mean": float(r["Qish_mean"]), "Qish_max": float(r["Qish_max"]), "Qish_ext_min": float(r["Qish_ext_min"]),
                    "Bahor_min": float(r["Bahor_min"]), "Bahor_mean": float(r["Bahor_mean"]), "Bahor_max": float(r["Bahor_max"]),
                    "Yoz_min": float(r["Yoz_min"]), "Yoz_mean": float(r["Yoz_mean"]), "Yoz_max": float(r["Yoz_max"]), "Yoz_ext_max": float(r["Yoz_ext_max"]),
                    "Kuz_min": float(r["Kuz_min"]), "Kuz_mean": float(r["Kuz_mean"]), "Kuz_max": float(r["Kuz_max"]),
                } for r in csv.DictReader(f)]

            payload = json.dumps({
                "label": name, "lat": lat, "lon": lon, "start": s_ce, "end": e_ce,
                "soil_score": soil_score,
                "ml_csv": ml_csv, "ml_html": ml_html, "season_csv": season_csv,
                "ml_records": ml_records, "season_records": season_records
            }, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(payload)
        elif parsed.path == "/api/compare":
            qs = urllib.parse.parse_qs(parsed.query)
            keys = qs.get("sites", ["axsikent,qanqa,chilhujra,afrosiyob,poykent"])[0].split(",")
            s_ce = int(qs.get("start", [300])[0])
            e_ce = int(qs.get("end", [400])[0])
            step = max(1, int(qs.get("step", [10])[0]))
            out_html, out_csv, summary, series = run_multi_site_comparison(keys, s_ce, e_ce, step)
            payload = json.dumps({
                "start": s_ce, "end": e_ce,
                "html": out_html, "csv": out_csv,
                "summary": summary, "series": series
            }, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(payload)
        elif parsed.path == "/api/feedback":
            os.makedirs("data", exist_ok=True)
            fb_path = "data/suggestions.json"
            items = []
            if os.path.exists(fb_path):
                with open(fb_path, "r", encoding="utf-8") as f:
                    items = json.load(f)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(items, ensure_ascii=False).encode("utf-8"))
        elif parsed.path == "/download":
            qs = urllib.parse.parse_qs(parsed.query)
            fpath = qs.get("file", [""])[0]
            if fpath.startswith("results/") and os.path.exists(fpath):
                self.send_response(200)
                ctype = "text/csv; charset=utf-8" if fpath.endswith(".csv") else "text/html; charset=utf-8"
                self.send_header("Content-Type", ctype)
                self.end_headers()
                with open(fpath, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self.send_response(404)
                self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/feedback":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            os.makedirs("data", exist_ok=True)
            fb_path = "data/suggestions.json"
            items = []
            if os.path.exists(fb_path):
                with open(fb_path, "r", encoding="utf-8") as f:
                    items = json.load(f)
            entry = {
                "author": str(body.get("author", "Anonim"))[:80],
                "category": str(body.get("category", "Umumiy"))[:80],
                "text": str(body.get("text", ""))[:1500],
                "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            }
            items.insert(0, entry)
            with open(fb_path, "w", encoding="utf-8") as f:
                json.dump(items, f, ensure_ascii=False, indent=2)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    port = int(os.environ.get('PORT', '8080'))
    server = HTTPServer(("0.0.0.0", port), UnifiedPaleoHandler)
    url = f"http://127.0.0.1:{port}"
    print(f"UzPaC Yagona Web-Platforma ishga tushdi: {url}")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    server.serve_forever()
