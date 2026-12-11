(function () {
  if (window.__uzpWinInterceptorLoaded) return;
  window.__uzpWinInterceptorLoaded = true;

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
          ["Top-3 ML Ansambli (RF, GBR, GPR)", "Random Forest, Gradient Boosting va Gaussian Process modellari o'rtacha harorat va +-sigma noaniqlik diapazonini hisoblaydi."],
          ["4 Fasl va Agroekologiya Sintezi", "Qish, Bahor, Yoz va Kuz ekstremumlari, yog'ingarchilik, daryo oqimi va FAO EcoCrop ekin mosligi ballari birgalikda baholanadi."],
          ["Anomaliya Aniqlash va Ilmiy Maqolalar Boti", "Ko'p omilli iqlim/gidrologiya og'ishlari aniqlanib, OpenAlex va Google Scholar adabiyotlari bilan bog'lanadi."],
          ["Validatsiya Yo'l Xaritasi", "1880-2020 instrumental hindcasting (RMSE, MAE, R2) va arxeologik qazishma faktlari (Ground Truth) bilan 3 tomonlama tekshiruv."]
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
          ["Top-3 ML Ensemble (RF, GBR, GPR)", "Random Forest, Gradient Boosting, and Gaussian Process compute mean temperature and +-sigma ensemble spread."],
          ["4-Season & Agroecological Synthesis", "Annual and seasonal extremes, precipitation, river discharge, and FAO EcoCrop suitability scores are evaluated jointly."],
          ["Anomaly Detection & AI Literature Bot", "Multi-factor climate and hydrological outliers are identified and linked with OpenAlex and Google Scholar literature."],
          ["Validation Roadmap", "1880-2020 instrumental hindcasting (RMSE, MAE, R2) and 3-way Trio validation against excavated archaeological Ground Truth."]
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

  function getLang(clickedText) {
    try {
      if (typeof currentLang !== "undefined" && currentLang === "en") return "en";
      if (typeof currentLang !== "undefined" && currentLang === "uz") return "uz";
    } catch (e) {}
    var t = (clickedText || "").toLowerCase();
    if (t.indexOf("open sources") !== -1 || t.indexOf("methodology") !== -1 || t.indexOf("site info") !== -1) {
      return "en";
    }
    return "uz";
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function openSeparateWindow(key, clickedText) {
    var lang = getLang(clickedText);
    var pack = (INFO_DATA[lang] && INFO_DATA[lang][key]) ? INFO_DATA[lang][key] : INFO_DATA.uz[key];
    if (!pack) return;

    var title = pack[0];
    var rows = pack[1];
    var winW = Math.min(920, Math.max(640, window.screen.availWidth - 160));
    var winH = Math.min(760, Math.max(520, window.screen.availHeight - 140));
    var left = Math.max(40, Math.round((window.screen.availWidth - winW) / 2));
    var top = Math.max(40, Math.round((window.screen.availHeight - winH) / 2));
    var features =
      "popup=yes,width=" + winW +
      ",height=" + winH +
      ",left=" + left +
      ",top=" + top +
      ",menubar=no,toolbar=no,location=no,status=no,resizable=yes,scrollbars=yes";

    var w = window.open("", "uzpWin_" + key, features);
    if (!w) {
      alert(
        lang === "en"
          ? "Please allow pop-up windows for uzpaleoclim.onrender.com in your browser settings (Safari: Settings -> Websites -> Pop-up Windows -> Allow)."
          : "Alohida oyna ochilishi uchun brauzer sozlamalarida uzpaleoclim.onrender.com uchun pop-up oynalarga ruxsat bering (Safari: Settings -> Websites -> Pop-up Windows -> Allow)."
      );
      return;
    }

    var doc = w.document;
    doc.open();
    doc.write("<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>" + escapeHtml(title) + "</title></head><body></body></html>");
    doc.close();

    var style = doc.createElement("style");
    style.textContent =
      "body{margin:0;padding:26px 18px;background:#f8fafc;color:#0f172a;font-family:system-ui,-apple-system,sans-serif}" +
      ".box{max-width:820px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:24px;box-shadow:0 4px 16px rgba(15,23,42,.06)}" +
      ".top{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:14px}" +
      "h1{margin:0;font-size:21px}" +
      ".close-btn{border:1px solid #cbd5e1;background:#f8fafc;color:#0f172a;border-radius:8px;padding:6px 12px;font-weight:600;cursor:pointer}" +
      ".close-btn:hover{background:#e2e8f0}" +
      ".item{border:1px solid #e2e8f0;border-radius:10px;background:#f8fafc;margin-top:8px;overflow:hidden}" +
      ".head{width:100%;border:0;background:transparent;padding:12px 14px;font-size:15px;font-weight:600;color:#0f172a;display:flex;justify-content:space-between;align-items:center;cursor:pointer;text-align:left}" +
      ".head:hover{background:#eef2f6}" +
      ".body{display:none;padding:10px 14px 14px;border-top:1px dashed #cbd5e1;color:#334155;line-height:1.55;font-size:14px}" +
      ".item:hover .body,.item.open .body{display:block}";
    doc.head.appendChild(style);

    var box = doc.createElement("div");
    box.className = "box";

    var topBar = doc.createElement("div");
    topBar.className = "top";
    var h1 = doc.createElement("h1");
    h1.textContent = title;
    var closeBtn = doc.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "close-btn";
    closeBtn.textContent = lang === "en" ? "Close Window" : "Oynani yopish";
    closeBtn.addEventListener("click", function () { w.close(); });
    topBar.appendChild(h1);
    topBar.appendChild(closeBtn);
    box.appendChild(topBar);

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
    try { w.focus(); } catch (e) {}
  }

  function matchSidebarKey(el) {
    if (!el || !el.getBoundingClientRect) return null;
    var txt = (el.textContent || "").replace(/\s+/g, " ").trim();
    if (!txt || txt.length > 48) return null;

    var rect = el.getBoundingClientRect();
    var inLeftPanel =
      !!el.closest("aside, nav, [id*='sidebar' i], [id*='drawer' i], [class*='sidebar' i], [class*='drawer' i], [id*='uzp' i]") ||
      (rect.left >= 0 && rect.left < 300 && rect.width > 40 && rect.width < 320);
    if (!inLeftPanel) return null;

    var low = txt.toLowerCase();
    var dk = (el.getAttribute("data-key") || "").toLowerCase();
    var oc = (el.getAttribute("onclick") || "").toLowerCase();

    if (dk === "sources" || low.indexOf("open sources") !== -1 || low.indexOf("ochiq manba") !== -1 || oc.indexOf("source") !== -1) {
      return "sources";
    }
    if (dk === "methodology" || low.indexOf("methodology") !== -1 || low.indexOf("metodologiya") !== -1 || oc.indexOf("method") !== -1) {
      return "methodology";
    }
    if (dk === "siteinfo" || low.indexOf("site info") !== -1 || low.indexOf("sayt haqida") !== -1 || oc.indexOf("siteinfo") !== -1) {
      return "siteinfo";
    }
    return null;
  }

  // Mavjud sidebar tugmalari bosilishini modal ochilishidan oldin ushlash (capture phase)
  document.addEventListener("click", function (ev) {
    var target = ev.target && ev.target.closest ? ev.target.closest("button, a, [role='button'], li, div") : null;
    if (!target) return;
    var key = matchSidebarKey(target);
    if (!key) return;

    ev.preventDefault();
    ev.stopPropagation();
    ev.stopImmediatePropagation();
    openSeparateWindow(key, target.textContent || "");
  }, true);
})();
