(function () {
  if (window.__uzpSidebarLoaded) return;
  window.__uzpSidebarLoaded = true;

  var UI_TEXT = {
    uz: {
      sub: "Ochiq Manbalar \u2022 Metodologiya \u2022 Ma'lumot",
      sources: "Ochiq Manbalar",
      methodology: "Metodologiya",
      siteinfo: "Sayt Haqida"
    },
    en: {
      sub: "Open Sources \u2022 Methodology \u2022 Site Info",
      sources: "Open Sources",
      methodology: "Methodology",
      siteinfo: "Site Info"
    }
  };

  var INFO_DATA = {
    uz: {
      sources: [
        "Ochiq Manbalar (Qayerdan olingan va Maqsadi)",
        [
          ["G'or speleotemlari va Paleoiqlim arxivlari", "Manba: NOAA NCEI / SISAL va Markaziy Osiyo paleoiqlim arxivlari. Maqsad: Qadimgi namlik, yog'ingarchilik va izotop tebranishlarini tiklash."],
          ["Tyan-Shan daraxt halqalari", "Manba: ITRDB / NOAA Paleoclimate seriyalari. Maqsad: Yillik va fasliy harorat/namlik proksi signallarini ML ansamblga berish."],
          ["Guliya muz o'zagi, Quyosh va Vulqon", "Manba: NOAA Paleoclimate muz o'zagi hamda quyosh/vulqon ma'lumotlari. Maqsad: -300-2026 CE davridagi tabiiy majburlash va sovish/isish fazalarini baholash."],
          ["Copernicus ERA5-Land", "Manba: ECMWF / Copernicus CDS qayta tahlil bazasi. Maqsad: Qish, Bahor, Yoz va Kuz fasllari bo'yicha T_min, T_o'rt va T_max ekstremumlarini hisoblash."],
          ["GloFAS va ISRIC SoilGrids 2.0", "Manba: Copernicus GloFAS va ISRIC SoilGrids 2.0. Maqsad: Daryo oqimi (m3/s) va tuproq bonitetini (0-100) baholash."],
          ["FAO EcoCrop", "Manba: BMT FAO EcoCrop bazasi. Maqsad: Bug'doy, Arpa, Tariq, Sholi va Paxta ekinlari mosligini aniqlash."],
          ["PRIMAP-hist v2.8 (GHG)", "Manba: Guetschow et al. (2026) PRIMAP-hist v2.8 dataseti. Maqsad: Antropogen issiqxona gazlari (CO2, CH4, N2O) ta'sirini modellashtirish."],
          ["OpenStreetMap va Wikidata (220 Obyekt)", "Manba: OpenStreetMap va Wikidata ochiq bazalari. Maqsad: 220 ta arxeologik obyekt koordinatalari va xarita markerlari."]
        ]
      ],
      methodology: [
        "Ilmiy Metodologiya",
        [
          ["Top-3 ML Ansambli (RF, GBR, GPR)", "Random Forest, Gradient Boosting va Gaussian Process modellari o'rtacha harorat va +-sigma noaniqlikni hisoblaydi."],
          ["4 Fasl va Agroekologiya", "Qish, Bahor, Yoz va Kuz ekstremumlari, yog'ingarchilik, daryo oqimi va FAO EcoCrop ekin mosligi birgalikda baholanadi."],
          ["Anomaliya va Ilmiy Maqolalar Boti", "Iqlim va gidrologiya og'ishlari aniqlanib, OpenAlex / Google Scholar manbalari hamda tahliliy xulosalar bilan bog'lanadi."]
        ]
      ],
      siteinfo: [
        "Sayt Haqida (Site Info)",
        [
          ["Platforma", "UzPaleoClim - O'zbekiston arxeologik yodgorliklari uchun paleoiqlim, 4 fasl va agroekologiya platformasi."],
          ["Muallif", "Jamshidjon Kholdorov - Arxeometriya, Paleoiqlim, Agroekologiya, Bioarxeologiya va Geoarxeologiya."],
          ["Maqsad", "Ochiq manbalar va AI/ML asosida qadimgi iqlimni yodgorliklarga moslab ilmiy rekonstruksiya va bashorat qilish."]
        ]
      ]
    },
    en: {
      sources: [
        "Open Scientific Data Sources (Provenance & Purpose)",
        [
          ["Cave Speleothems & Paleoclimate Archives", "Source: NOAA NCEI / SISAL and Central Asian repositories. Purpose: Reconstruct past moisture, precipitation, and isotope variability."],
          ["Tien Shan Tree Rings", "Source: ITRDB / NOAA Paleoclimate archives. Purpose: Supply annual and seasonal temperature/hydroclimate proxy signals to the ML ensemble."],
          ["Guliya Ice Core, Solar & Volcanic Forcing", "Source: NOAA Paleoclimate ice cores and solar/volcanic records. Purpose: Evaluate natural forcing and cooling/warming phases across -300-2026 CE."],
          ["Copernicus ERA5-Land", "Source: ECMWF / Copernicus CDS reanalysis. Purpose: Model 4-season T_min, T_mean, T_max, and climate extremes."],
          ["GloFAS & ISRIC SoilGrids 2.0", "Source: Copernicus GloFAS and ISRIC SoilGrids 2.0. Purpose: Assess river discharge (m3/s) and soil fertility score (0-100)."],
          ["FAO EcoCrop", "Source: UN FAO EcoCrop database. Purpose: Evaluate suitability for Wheat, Barley, Millet, Rice, and Cotton."],
          ["PRIMAP-hist v2.8 (GHG)", "Source: Guetschow et al. (2026) PRIMAP-hist v2.8 dataset. Purpose: Model anthropogenic greenhouse gas emissions (CO2, CH4, N2O)."],
          ["OpenStreetMap & Wikidata (220 Sites)", "Source: OpenStreetMap and Wikidata open repositories. Purpose: Georeferenced coordinates and map markers for 220 archaeological sites."]
        ]
      ],
      methodology: [
        "Scientific Methodology",
        [
          ["Top-3 ML Ensemble (RF, GBR, GPR)", "Random Forest, Gradient Boosting, and Gaussian Process compute mean temperature and +-sigma uncertainty spread."],
          ["4-Season & Agroecology", "Winter, Spring, Summer, and Autumn extremes, precipitation, river discharge, and FAO EcoCrop suitability are evaluated together."],
          ["Anomalies & Literature Bot", "Climate and hydrological anomalies are detected and linked with OpenAlex / Google Scholar literature and analytical summaries."]
        ]
      ],
      siteinfo: [
        "About UzPaleoClim (Site Info)",
        [
          ["Platform", "UzPaleoClim - Paleoclimate, 4-season, and agroecology platform for Uzbekistan archaeological sites."],
          ["Author", "Jamshidjon Kholdorov - Archaeometry, Paleoclimate, Agroecology, Bioarchaeology & Geoarchaeology."],
          ["Goal", "Reconstruct and forecast climate tailored to archaeological sites using open scientific data and AI/ML."]
        ]
      ]
    }
  };

  function getLang() {
    try {
      if (typeof window.currentLang === "string" && window.currentLang === "en") return "en";
    } catch (e) {}
    return "uz";
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function openDetailWindow(key) {
    var lang = getLang();
    var pack = (INFO_DATA[lang] && INFO_DATA[lang][key]) ? INFO_DATA[lang][key] : INFO_DATA.uz[key];
    if (!pack) return;
    setOpen(false);

    var title = pack[0];
    var rows = pack[1];
    var w = window.open("", "_blank");
    if (!w) {
      var itemsHtml = rows.map(function (r) {
        return "<details class='item'><summary class='head'>" + escapeHtml(r[0]) + "</summary><div class='body'>" + escapeHtml(r[1]) + "</div></details>";
      }).join("");
      var fallbackHtml = "<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>" +
        escapeHtml(title) + "</title><style>body{margin:0;padding:28px 16px;background:#f8fafc;color:#0f172a;font-family:system-ui,-apple-system,sans-serif}.box{max-width:820px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:24px}.item{border:1px solid #e2e8f0;border-radius:10px;background:#f8fafc;margin-top:8px;padding:10px 14px}.head{font-weight:600;cursor:pointer}.body{margin-top:8px;color:#334155;line-height:1.55}</style></head><body><div class='box'><h1>" +
        escapeHtml(title) + "</h1>" + itemsHtml + "</div></body></html>";
      var blob = new Blob([fallbackHtml], { type: "text/html;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener";
      a.click();
      return;
    }

    var doc = w.document;
    doc.open();
    doc.write("<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>" + escapeHtml(title) + "</title></head><body></body></html>");
    doc.close();

    var style = doc.createElement("style");
    style.textContent =
      "body{margin:0;padding:30px 18px;background:#f8fafc;color:#0f172a;font-family:system-ui,-apple-system,sans-serif}" +
      ".box{max-width:820px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:26px;box-shadow:0 4px 16px rgba(15,23,42,.05)}" +
      "h1{margin:0 0 14px;font-size:22px}" +
      ".item{border:1px solid #e2e8f0;border-radius:10px;background:#f8fafc;margin-top:8px;overflow:hidden}" +
      ".head{width:100%;border:0;background:transparent;padding:12px 14px;font-size:15px;font-weight:600;color:#0f172a;display:flex;justify-content:space-between;align-items:center;cursor:pointer;text-align:left}" +
      ".head:hover{background:#eef2f6}" +
      ".body{display:none;padding:10px 14px 14px;border-top:1px dashed #cbd5e1;color:#334155;line-height:1.55;font-size:14px}" +
      ".item:hover .body,.item.open .body{display:block}";
    doc.head.appendChild(style);

    var box = doc.createElement("div");
    box.className = "box";
    var h1 = doc.createElement("h1");
    h1.textContent = title;
    box.appendChild(h1);

    rows.forEach(function (r) {
      var wrap = doc.createElement("div");
      wrap.className = "item";

      var btn = doc.createElement("button");
      btn.type = "button";
      btn.className = "head";
      var labelSpan = doc.createElement("span");
      labelSpan.textContent = r[0];
      var arrowSpan = doc.createElement("span");
      arrowSpan.textContent = "\u25be";
      btn.appendChild(labelSpan);
      btn.appendChild(arrowSpan);
      btn.addEventListener("click", function () {
        wrap.classList.toggle("open");
      });

      var body = doc.createElement("div");
      body.className = "body";
      body.textContent = r[1];

      wrap.appendChild(btn);
      wrap.appendChild(body);
      box.appendChild(wrap);
    });

    doc.body.appendChild(box);
  }

  var drawerEl = null;
  var backdropEl = null;
  var subEl = null;
  var btnUzEl = null;
  var btnEnEl = null;
  var navButtons = {};

  function syncLangUi() {
    var l = getLang();
    var t = UI_TEXT[l] || UI_TEXT.uz;
    if (subEl) subEl.textContent = t.sub;
    if (btnUzEl) btnUzEl.classList.toggle("active", l === "uz");
    if (btnEnEl) btnEnEl.classList.toggle("active", l === "en");
    Object.keys(navButtons).forEach(function (k) {
      navButtons[k].textContent = t[k];
    });
  }

  function setOpen(isOpen) {
    if (drawerEl) drawerEl.classList.toggle("open", !!isOpen);
    if (backdropEl) backdropEl.classList.toggle("open", !!isOpen);
    syncLangUi();
  }

  function mount() {
    if (document.getElementById("uzpSidebarToggle")) return;

    var css = document.createElement("style");
    css.id = "uzpSidebarStyle";
    css.textContent =
      "#uzpSidebarToggle{position:fixed!important;top:14px!important;left:14px!important;z-index:999999!important;width:44px;height:44px;border-radius:10px;background:#eceff3;border:1px solid #d5dbe3;display:inline-flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;cursor:pointer;padding:0;box-shadow:0 2px 6px rgba(15,23,42,.12)}" +
      "#uzpSidebarToggle span{display:block;width:20px;height:2.5px;background:#33373d;border-radius:2px;pointer-events:none}" +
      "#uzpBackdrop{display:none;position:fixed;inset:0;background:rgba(15,23,42,.35);z-index:999990}" +
      "#uzpBackdrop.open{display:block}" +
      "#uzpDrawer{position:fixed;top:0;left:0;bottom:0;width:275px;background:#ffffff;color:#0f172a;border-right:1px solid #e2e8f0;padding:72px 16px 18px;box-sizing:border-box;z-index:999995;transform:translateX(-110%);transition:transform .2s ease;overflow-y:auto;font-family:system-ui,-apple-system,sans-serif}" +
      "#uzpDrawer.open{transform:translateX(0)}" +
      ".uzp-sb-title{font-size:18px;font-weight:700}" +
      ".uzp-sb-sub{font-size:12px;color:#64748b;margin-top:2px}" +
      ".uzp-lang-row{display:flex;gap:6px;margin:14px 0}" +
      ".uzp-lang-row button{flex:1;padding:6px;border-radius:7px;border:1px solid #cbd5e1;background:#ffffff;color:#0f172a;font-weight:700;cursor:pointer}" +
      ".uzp-lang-row button.active{background:#0f172a;color:#ffffff;border-color:#0f172a}" +
      ".uzp-sb-btn{display:flex;align-items:center;width:100%;padding:10px 12px;margin-top:8px;border:1px solid #e2e8f0;border-radius:9px;background:#f8fafc;color:#0f172a;font-size:14px;font-weight:600;cursor:pointer;text-align:left}" +
      ".uzp-sb-btn:hover{background:#eef2f6}";
    document.head.appendChild(css);

    var toggle = document.createElement("button");
    toggle.type = "button";
    toggle.id = "uzpSidebarToggle";
    toggle.setAttribute("aria-label", "Menu");
    for (var i = 0; i < 3; i++) {
      toggle.appendChild(document.createElement("span"));
    }

    backdropEl = document.createElement("div");
    backdropEl.id = "uzpBackdrop";

    drawerEl = document.createElement("aside");
    drawerEl.id = "uzpDrawer";

    var title = document.createElement("div");
    title.className = "uzp-sb-title";
    title.textContent = "UzPaleoClim";

    subEl = document.createElement("div");
    subEl.className = "uzp-sb-sub";

    var langRow = document.createElement("div");
    langRow.className = "uzp-lang-row";
    btnUzEl = document.createElement("button");
    btnUzEl.type = "button";
    btnUzEl.id = "uzpBtnUz";
    btnUzEl.textContent = "UZ";
    btnEnEl = document.createElement("button");
    btnEnEl.type = "button";
    btnEnEl.id = "uzpBtnEn";
    btnEnEl.textContent = "EN";
    langRow.appendChild(btnUzEl);
    langRow.appendChild(btnEnEl);

    drawerEl.appendChild(title);
    drawerEl.appendChild(subEl);
    drawerEl.appendChild(langRow);

    ["sources", "methodology", "siteinfo"].forEach(function (key) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "uzp-sb-btn";
      btn.setAttribute("data-key", key);
      btn.addEventListener("click", function () {
        openDetailWindow(key);
      });
      navButtons[key] = btn;
      drawerEl.appendChild(btn);
    });

    document.body.appendChild(toggle);
    document.body.appendChild(backdropEl);
    document.body.appendChild(drawerEl);

    toggle.addEventListener("click", function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      setOpen(!drawerEl.classList.contains("open"));
    });
    backdropEl.addEventListener("click", function () {
      setOpen(false);
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") setOpen(false);
    });

    btnUzEl.addEventListener("click", function () {
      if (typeof window.setLang === "function") window.setLang("uz");
      setTimeout(syncLangUi, 40);
    });
    btnEnEl.addEventListener("click", function () {
      if (typeof window.setLang === "function") window.setLang("en");
      setTimeout(syncLangUi, 40);
    });

    syncLangUi();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
