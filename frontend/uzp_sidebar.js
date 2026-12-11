(function () {
  if (window.__uzpWinInterceptorLoaded) return;
  window.__uzpWinInterceptorLoaded = true;

  var LABELS = {
    uz: {
      close: "Oynani yopish",
      expandAll: "Barchasini ochish",
      collapseAll: "Barchasini yopish",
      provider: "Manba / Tashkilot",
      coverage: "Qamrov va rezolyutsiya",
      variables: "Asosiy ko'rsatkichlar",
      role: "UzPaleoClim'dagi roli",
      note: "Ilmiy eslatma / cheklov",
      portal: "Rasmiy portalga o'tish",
      active: "Faol",
      roadmap: "Reja (Deep Research)"
    },
    en: {
      close: "Close Window",
      expandAll: "Expand All",
      collapseAll: "Collapse All",
      provider: "Source / Provider",
      coverage: "Coverage & Resolution",
      variables: "Key Variables",
      role: "Role in UzPaleoClim",
      note: "Scientific Note / Limitation",
      portal: "Open Official Portal",
      active: "Active",
      roadmap: "Roadmap (Deep Research)"
    }
  };

  var INFO_DATA = {
    uz: {
      sources: {
        title: "Ochiq Ilmiy Manbalar (Kelib Chiqishi, Parametrlari va Maqsadi)",
        subtitle: "Har bir manba ustiga bosing — kelib chiqishi, asosiy o'zgaruvchilari, modeldagi o'rni va ilmiy eslatmalari ochiladi.",
        items: [
          {
            name: "G'or speleotemlari va Paleoiqlim arxivlari",
            status: "active",
            provider: "NOAA NCEI Paleoclimatology / SISAL va Markaziy Osiyo paleoiqlim arxivlari",
            coverage: "-300 - 2026 CE (10 yillik qadamga moslashtirilgan mintaqaviy proksi seriyalar)",
            variables: "Kislorod va uglerod izotoplari (d18O, d13C), namlik va qurg'oqchilik indekslari",
            role: "Qadimgi yog'ingarchilik, namlik tebranishlari va ko'p asrlik qurg'oqchilik fazalarini tiklashda Top-3 ML ansambliga (RF, GBR, GPR) asosiy proksi signal beradi.",
            note: "Mintaqaviy g'or proksilarini alohida voha mikroiqlimiga tatbiq etishda mahalliy relyef bo'yicha fazoviy interpolyatsiya (downscaling) noaniqligi hisobga olinadi.",
            url: "https://www.ncei.noaa.gov/products/paleoclimatology"
          },
          {
            name: "Tyan-Shan daraxt halqalari (Dendroiqlim)",
            status: "active",
            provider: "NOAA Paleoclimate / ITRDB (International Tree-Ring Data Bank)",
            coverage: "Markaziy Osiyo tog' va tog'oldi seriyalari (yillik va 10 yillik agregatsiya)",
            variables: "Yillik o'sish halqasi kengligi, fasliy harorat va gidroiqlim (namlik) signallari",
            role: "Yuqori vaqt aniqligidagi harorat va namlik tebranishlarini ML ansambliga uzatadi hamda keskin sovish/qurg'oqchilik anomaliyalarini aniqlashga yordam beradi.",
            note: "Tog'li Tyan-Shan signallari vodiy va tekislik vohalariga o'tkazilganda balandlik hamda voha iqlim zonalari bo'yicha kalibrlash talab etiladi.",
            url: "https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring"
          },
          {
            name: "Guliya muz o'zagi, Quyosh va Vulqon faolligi",
            status: "active",
            provider: "NOAA Paleoclimate (Guliya Ice Core) hamda quyosh radiatsiyasi va vulqon majburlash arxivlari",
            coverage: "-300 - 2026 CE (global va Osiyo baland tog' tabiiy majburlash qatorlari)",
            variables: "Muz o'zagi izotop harorati, quyosh faolligi minimum/maksimumlari, vulqon aerozol signallari",
            role: "Tabiiy iqlim majburlashini (sovish/isish fazalari, sovuq qishlar) baholaydi va zamonaviy davrda tabiiy hamda antropogen (GHG) omillarni farqlashga asos yaratadi.",
            note: "Quyosh anomaliyalari qatlamini alohida tahliliy indikator sifatida chuqurlashtirish 3-bosqich rejasiga kiritilgan.",
            url: "https://www.ncei.noaa.gov/products/paleoclimatology"
          },
          {
            name: "Copernicus ERA5-Land (4 Fasl Qayta Tahlili)",
            status: "active",
            provider: "ECMWF / Copernicus Climate Data Store (CDS)",
            coverage: "Zamonaviy tayanch iqlim davri (yuqori fazoviy aniqlikdagi quruqlik qayta tahlili)",
            variables: "Qish, Bahor, Yoz va Kuz uchun T_min, T_o'rt, T_max, his qilinadigan harorat (Feels-Like) va yog'ingarchilik (mm)",
            role: "4 fasl ekstremumlari, voha tayanch iqlim profili hamda 1880-2020 yillar oralig'idagi hindcasting validatsiyasi uchun tayanch ma'lumot beradi.",
            note: "Zamonaviy kuzatuv bazasini tarixiy proksi og'ishlari bilan bog'lab, 4 fasllik harorat diapazonlarini shakllantiradi.",
            url: "https://cds.climate.copernicus.eu"
          },
          {
            name: "Copernicus GloFAS va ISRIC SoilGrids 2.0",
            status: "active",
            provider: "Copernicus Global Flood Awareness System (GloFAS) va ISRIC World Soil Information",
            coverage: "Global gidrologiya va 250 m aniqlikdagi tuproq xaritasi (Self-Healing bog'lanish bilan)",
            variables: "Daryo oqimi (River Q, m3/s), tuproq tarkibi, organik uglerod va tuproq boniteti balli (0-100)",
            role: "Har bir yodgorlik koordinatasi (lat, lon) uchun suv ta'minoti va tuproq unumdorligini hisoblab, vohalararo qiyosiy tahlil va ekin mosligini ta'minlaydi.",
            note: "Zamonaviy daryo o'zanlari va tuproq qatlamiga tayangan; qadimgi daryo tarmoqlari (paleo-o'zanlar) va irrigatsiya kanallari bilan boyitish rejalashtirilgan.",
            url: "https://soilgrids.org"
          },
          {
            name: "FAO EcoCrop (Agroekologik Ekin Mosligi)",
            status: "active",
            provider: "BMT Oziq-ovqat va qishloq xo'jaligi tashkiloti (UN FAO)",
            coverage: "O'simliklarning harorat, yog'in va vegetatsiya davri ekologik chegaralari bazasi",
            variables: "Bug'doy, Arpa, Tariq, Sholi va Paxta uchun optimal/chegaraviy harorat va namlik moslik ballari (0-100)",
            role: "Reconstruksiya qilingan iqlim va tuproq boniteti asosida har bir 10 yillik qadamda dominant ekinni aniqlaydi va arxeobotanik qazishma faktlari (Trio validatsiya) bilan solishtirishga xizmat qiladi.",
            note: "Nazariy iqlimiy moslikni ko'rsatadi; sun'iy sug'orish (irrigatsiya) va mahalliy agrotexnika omillari arxeologik faktlar bilan birga talqin qilinadi.",
            url: "https://www.fao.org"
          },
          {
            name: "PRIMAP-hist v2.8 (Issiqxona Gazlari — GHG)",
            status: "active",
            provider: "Guetschow et al. (2026) — PRIMAP-hist v2.8 final dataseti (73.61 MB lokal CSV baza)",
            coverage: "Tarixiy va zamonaviy antropogen emissiya qatorlari (sanoatgacha bo'lgan davrdan 2026-yilgacha)",
            variables: "CO2, CH4, N2O hamda umumiy Kyoto / AR5 / AR6 issiqxona gazlari emissiyasi",
            role: "Radiatsion majburlash (Delta F) orqali antropogen isish ta'sirini baholash hamda 2026-2100 CE kelajak ssenariylarini (past / o'rta / yuqori emissiya) modellashtirish uchun asos bo'ladi.",
            note: "Tarixiy proksi rekonstruksiyasi bilan kelajak emissiya ssenariylari o'rtasidagi metodologik va noaniqlik (+-sigma) farqi alohida ko'rsatiladi.",
            url: "https://zenodo.org"
          },
          {
            name: "OpenStreetMap va Wikidata (220 Arxeologik Obyekt)",
            status: "active",
            provider: "OpenStreetMap hamjamiyati va Wikimedia Wikidata ochiq bilimlar bazasi",
            coverage: "O'zbekiston va Markaziy Osiyo vohalari bo'ylab 220 ta arxeologik yodgorlik",
            variables: "Aniq geografik koordinatalar (lat, lon), voha/hudud mansubligi, obyekt nomlari va interaktiv xarita markerlari",
            role: "Leaflet xaritasini, tezkor Preset ro'yxatini (Axsikent, Qanqa, Devatepa, Afrosiyob, Poykent, Odamxo'rtepa va b.) hamda 220 ta nuqta uchun ommaviy eksport bazasini shakllantiradi.",
            note: "Keyingi bosqichda har bir obyektga aniq arxeologik davr teglari (Bronza, Antik, Ilk o'rta asrlar) va xalqaro adabiyotlardagi muqobil nomlar (aliases) biriktiriladi.",
            url: "https://www.openstreetmap.org"
          },
          {
            name: "OpenAlex va Google Scholar (Ilmiy Adabiyotlar Boti)",
            status: "active",
            provider: "OpenAlex ochiq bibliografik API va Google Scholar qidiruv tizimi",
            coverage: "Xalqaro ilmiy maqolalar, DOI havolalar, iqtiboslar va arxeologiya/paleoiqlim nashrlari",
            role: "AI Tahlil va Ilmiy Maqolalar Boti orqali tanlangan yodgorlik, tarixiy davr va aniqlangan anomaliyaga mos ilmiy manbalarni topishga yordam beradi.",
            note: "3-bosqichda 220 ta yodgorlik uchun muqobil nomlar (alias registry), 0-100 ballik avtomatik saralash (relevance scoring) va keshlash algoritmi qo'shiladi.",
            url: "https://openalex.org"
          },
          {
            name: "Geoarxeologiya va Bioarxeologiya (4-Ustun Kengaytma)",
            status: "roadmap",
            provider: "Copernicus DEM 30m / SRTM / HydroSHEDS, Macrostrat API / OneGeology, GEM Active Faults, USGS MRDS / Mindat",
            coverage: "30 m relyef, litologiya/lyoss qatlamlari, tektonik yoriqlar, 20-50 km radiusdagi qadimgi konlar hamda tayanch yodgorliklar (Poykent, Tugunbuloq, Axsikent, Afrosiyob, Sopollitepa)",
            variables: "Paleo-o'zanlar, balandlik/nishablik, faol seysmik yoriqlar, mineral resurslar, arxeobotanika (makroqoldiq, palinologiya, fitolit) va arxeozoologiya (suyak nisbati, d13C/d15N)",
            role: "Platformani paleoiqlim kalkulyatoridan 4 ustunli Geo-Bio-Arxeologik 'Deep Research' ekotizimiga olib chiqish va real qazishma faktlari bilan tasdiqlash.",
            note: "1-2 oylik qisqa muddatli reja doirasida 5-10 ta tayanch yodgorlik uchun JSON sxema va xaritaga GeoJSON qatlamlari sifatida bosqichma-bosqich ulanadi.",
            url: "https://macrostrat.org"
          }
        ]
      },
      methodology: {
        title: "Ilmiy Metodologiya",
        subtitle: "Har bir bosqichni bosib batafsil tushuntirishni ko'ring.",
        items: [
          ["Top-3 ML Ansambli (RF, GBR, GPR)", "Random Forest, Gradient Boosting va Gaussian Process modellari ko'p manbali proksilar asosida o'rtacha harorat hamda +-sigma noaniqlik diapazonini hisoblaydi."],
          ["4 Fasl va Agroekologiya Sintezi", "Qish, Bahor, Yoz va Kuz ekstremumlari, yog'ingarchilik, daryo oqimi (GloFAS), tuproq boniteti (SoilGrids 2.0) va FAO EcoCrop ekin mosligi birgalikda baholanadi."],
          ["Anomaliya Aniqlash va Ilmiy Maqolalar Boti", "Ko'p omilli iqlim va gidrologiya og'ishlari avtomatik aniqlanib, OpenAlex va Google Scholar adabiyotlari bilan bog'lanadi."],
          ["Validatsiya Yo'l Xaritasi (Hindcasting & Trio)", "1880-2020 instrumental kuzatuvlar bilan hindcasting (RMSE, MAE, R2) va arxeologik qazishma faktlari (Ground Truth) bilan 3 tomonlama tekshiruv."]
        ]
      },
      siteinfo: {
        title: "Sayt Haqida (Site Info)",
        subtitle: "Platforma pasporti va maqsadi.",
        items: [
          ["Platforma", "UzPaleoClim - O'zbekistonning 220 ta arxeologik yodgorligi uchun yagona paleoiqlim, 4 fasl va agroekologiya platformasi."],
          ["Muallif", "Jamshidjon Kholdorov - Arxeometriya, Paleoiqlim, Agroekologiya, Bioarxeologiya va Geoarxeologiya."],
          ["Maqsad", "Ochiq ilmiy manbalar va AI/ML yordamida qadimgi iqlimni yodgorliklarga moslab ilmiy rekonstruksiya va bashorat qilish."]
        ]
      }
    },
    en: {
      sources: {
        title: "Open Scientific Data Sources (Provenance, Variables & Purpose)",
        subtitle: "Click any source below to expand its provider, coverage, key parameters, model role, and scientific notes.",
        items: [
          {
            name: "Cave Speleothems & Paleoclimate Archives",
            status: "active",
            provider: "NOAA NCEI Paleoclimatology / SISAL & Central Asian Paleoclimate Archives",
            coverage: "-300 to 2026 CE (regional proxy records harmonized to 10-year steps)",
            variables: "Oxygen and carbon isotopes (d18O, d13C), moisture balance, and drought indices",
            role: "Supplies primary hydroclimatic and moisture proxy signals to the Top-3 ML Ensemble (RF, GBR, GPR) for reconstructing multi-century wet and dry phases.",
            note: "Applying regional cave proxies to local oasis microclimates requires accounting for spatial downscaling and local relief uncertainty.",
            url: "https://www.ncei.noaa.gov/products/paleoclimatology"
          },
          {
            name: "Tien Shan Tree Rings (Dendroclimatology)",
            status: "active",
            provider: "NOAA Paleoclimate / ITRDB (International Tree-Ring Data Bank)",
            coverage: "Central Asian mountain and foothill chronologies (annual to decadal aggregation)",
            variables: "Annual ring-width chronologies, seasonal temperature, and hydroclimate signals",
            role: "Feeds high-resolution annual/seasonal temperature and moisture variability into the ML ensemble and supports extreme cooling/drought anomaly detection.",
            note: "Transferring high-elevation Tien Shan records to lowland oases benefits from regional oasis-specific calibration.",
            url: "https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring"
          },
          {
            name: "Guliya Ice Core, Solar & Volcanic Forcing",
            status: "active",
            provider: "NOAA Paleoclimate (Guliya Ice Core) & Solar/Volcanic Forcing Compilations",
            coverage: "-300 to 2026 CE (natural climate forcing time series)",
            variables: "Ice-core isotope temperature, solar minima/maxima anomalies, volcanic aerosol forcing",
            role: "Evaluates natural forcing phases (cooling/warming episodes, harsh winters) and helps separate natural drivers from anthropogenic GHG forcing in recent centuries.",
            note: "A dedicated solar-anomaly diagnostic layer is planned under Stage 3 to deepen multi-factor attribution.",
            url: "https://www.ncei.noaa.gov/products/paleoclimatology"
          },
          {
            name: "Copernicus ERA5-Land (4-Season Reanalysis)",
            status: "active",
            provider: "ECMWF / Copernicus Climate Data Store (CDS)",
            coverage: "Modern instrumental baseline (high-resolution land surface reanalysis)",
            variables: "Winter, Spring, Summer, and Autumn T_min, T_mean, T_max, Feels-Like temperature, and precipitation (mm)",
            role: "Anchors 4-season climate extremes, oasis baseline profiles, and instrumental hindcasting validation (1880-2020 target window).",
            note: "Combines modern reanalysis baselines with historical proxy anomalies to project full seasonal temperature ranges.",
            url: "https://cds.climate.copernicus.eu"
          },
          {
            name: "Copernicus GloFAS & ISRIC SoilGrids 2.0",
            status: "active",
            provider: "Copernicus Global Flood Awareness System (GloFAS) & ISRIC World Soil Information",
            coverage: "Global hydrology and 250 m soil grid (with Self-Healing coordinate matching)",
            variables: "River discharge (River Q, m3/s), soil texture/organic carbon, and soil fertility score (0-100)",
            role: "Computes site-specific water availability and soil quality for cross-oasis comparisons and agroecological suitability modeling.",
            note: "Based on modern hydrography and soil maps; enrichment with ancient paleochannels and historical irrigation networks is part of the roadmap.",
            url: "https://soilgrids.org"
          },
          {
            name: "FAO EcoCrop (Agroecological Crop Suitability)",
            status: "active",
            provider: "Food and Agriculture Organization of the United Nations (UN FAO)",
            coverage: "Crop ecological thresholds across temperature, precipitation, and growing season",
            variables: "Suitability scores (0-100) for Wheat, Barley, Millet, Rice, and Cotton",
            role: "Identifies the dominant recommended crop per decade from reconstructed climate and soil scores, forming the theoretical leg of 3-way Trio validation.",
            note: "Represents climatic/edaphic suitability; artificial irrigation and historical farming practices are interpreted alongside excavated archaeobotanical Ground Truth.",
            url: "https://www.fao.org"
          },
          {
            name: "PRIMAP-hist v2.8 (Greenhouse Gases — GHG)",
            status: "active",
            provider: "Guetschow et al. (2026) — PRIMAP-hist v2.8 final dataset (73.61 MB local CSV)",
            coverage: "Historical and modern anthropogenic emission trajectories through 2026",
            variables: "CO2, CH4, N2O, and aggregated Kyoto / AR5 / AR6 greenhouse gas emissions",
            role: "Drives radiative forcing (Delta F) modeling for anthropogenic warming attribution and future scenario projections (2026-2100 CE: low, medium, high emissions).",
            note: "Methodological differences and expanding +-sigma uncertainty between proxy reconstructions and future scenarios are transparently separated.",
            url: "https://zenodo.org"
          },
          {
            name: "OpenStreetMap & Wikidata (220 Archaeological Sites)",
            status: "active",
            provider: "OpenStreetMap Contributors & Wikimedia Wikidata Open Knowledge Graph",
            coverage: "220 georeferenced archaeological sites across Uzbekistan and Central Asian oases",
            variables: "Site coordinates (lat, lon), oasis/region tags, canonical names, and interactive map markers",
            role: "Powers the interactive Leaflet map, quick site presets (Axsikent, Qanqa, Devatepa, Afrosiyob, Poykent, Odamxo'rtepa, etc.), and batch export workflows.",
            note: "Upcoming enhancements add archaeological period tags (Bronze, Antique, Early Medieval) and multilingual scholarly name aliases.",
            url: "https://www.openstreetmap.org"
          },
          {
            name: "OpenAlex & Google Scholar (Scientific Literature Bot)",
            status: "active",
            provider: "OpenAlex Open Scholarly Graph API & Google Scholar Search",
            coverage: "Global peer-reviewed papers, DOIs, citation metadata, and Central Asian archaeology/paleoclimate studies",
            role: "Connects site reconstructions and detected climate anomalies to relevant scientific publications via the AI Analysis & Literature Bot.",
            note: "Stage 3 upgrades include a 220-site alias registry, automated 0-100 relevance scoring, and query caching.",
            url: "https://openalex.org"
          },
          {
            name: "Geoarchaeology & Bioarchaeology (4-Pillar Expansion)",
            status: "roadmap",
            provider: "Copernicus DEM 30m / SRTM / HydroSHEDS, Macrostrat API / OneGeology, GEM Active Faults, USGS MRDS / Mindat",
            coverage: "30 m terrain, lithology/loess layers, active faults, 20-50 km ancient mines, plus pilot bioarchaeology sites (Poykent, Tugunbuloq, Axsikent, Afrosiyob, Sopollitepa)",
            variables: "Paleochannels, slope/aspect, seismic fault proximity, mineral deposits, archaeobotany (macroremains, pollen, phytoliths), and archaeozoology (fauna ratios, d13C/d15N)",
            role: "Evolves UzPaleoClim into a 4-pillar Geo-Bio-Archaeological 'Deep Research' platform validated against excavated Ground Truth.",
            note: "Rolling out over the 1-2 month roadmap via structured JSON schemas for 5-10 anchor sites and interactive GeoJSON map layers.",
            url: "https://macrostrat.org"
          }
        ]
      },
      methodology: {
        title: "Scientific Methodology",
        subtitle: "Click any stage below to view detailed methodology notes.",
        items: [
          ["Top-3 ML Ensemble (RF, GBR, GPR)", "Random Forest, Gradient Boosting, and Gaussian Process models compute multi-proxy mean temperature and +-sigma ensemble spread."],
          ["4-Season & Agroecological Synthesis", "Winter, Spring, Summer, and Autumn extremes, precipitation, river discharge (GloFAS), soil score (SoilGrids 2.0), and FAO EcoCrop suitability are evaluated jointly."],
          ["Anomaly Detection & AI Literature Bot", "Multi-factor climate and hydrological outliers are automatically detected and linked with OpenAlex and Google Scholar literature."],
          ["Validation Roadmap (Hindcasting & Trio)", "1880-2020 instrumental hindcasting (RMSE, MAE, R2) and 3-way Trio validation against excavated archaeological Ground Truth."]
        ]
      },
      siteinfo: {
        title: "About UzPaleoClim (Site Info)",
        subtitle: "Platform passport and scientific mission.",
        items: [
          ["Platform", "UzPaleoClim - Unified paleoclimate, 4-season, and agroecology platform covering 220 archaeological sites in Uzbekistan."],
          ["Author", "Jamshidjon Kholdorov - Archaeometry, Paleoclimate, Agroecology, Bioarchaeology & Geoarchaeology."],
          ["Mission", "Reconstruct and forecast climate tailored to archaeological sites using open scientific data and AI/ML."]
        ]
      }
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
    var lbl = LABELS[lang] || LABELS.uz;
    var pack = (INFO_DATA[lang] && INFO_DATA[lang][key]) ? INFO_DATA[lang][key] : INFO_DATA.uz[key];
    if (!pack) return;

    var title = pack.title;
    var subtitle = pack.subtitle || "";
    var rows = pack.items || [];

    var winW = Math.min(960, Math.max(660, window.screen.availWidth - 140));
    var winH = Math.min(800, Math.max(560, window.screen.availHeight - 120));
    var left = Math.max(40, Math.round((window.screen.availWidth - winW) / 2));
    var top = Math.max(30, Math.round((window.screen.availHeight - winH) / 2));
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
          ? "Please allow pop-up windows for uzpaleoclim.onrender.com in your browser settings."
          : "Alohida oyna ochilishi uchun brauzer sozlamalarida uzpaleoclim.onrender.com uchun pop-up oynalarga ruxsat bering."
      );
      return;
    }

    var doc = w.document;
    doc.open();
    doc.write("<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>" + escapeHtml(title) + "</title></head><body></body></html>");
    doc.close();

    var style = doc.createElement("style");
    style.textContent =
      "body{margin:0;padding:24px 18px;background:#f8fafc;color:#0f172a;font-family:system-ui,-apple-system,sans-serif}" +
      ".box{max-width:860px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:24px;box-shadow:0 4px 18px rgba(15,23,42,.06)}" +
      ".top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;margin-bottom:6px}" +
      "h1{margin:0;font-size:21px;line-height:1.3}" +
      ".sub{margin:0 0 16px;font-size:13.5px;color:#64748b}" +
      ".actions{display:flex;gap:8px;flex-shrink:0}" +
      ".btn{border:1px solid #cbd5e1;background:#f8fafc;color:#0f172a;border-radius:8px;padding:6px 12px;font-size:13px;font-weight:600;cursor:pointer}" +
      ".btn:hover{background:#e2e8f0}" +
      ".item{border:1px solid #e2e8f0;border-radius:10px;background:#f8fafc;margin-top:9px;overflow:hidden;transition:border-color .15s}" +
      ".item.open{border-color:#94a3b8;background:#ffffff}" +
      ".head{width:100%;border:0;background:transparent;padding:12px 14px;font-size:15px;font-weight:600;color:#0f172a;display:flex;justify-content:space-between;align-items:center;gap:10px;cursor:pointer;text-align:left}" +
      ".head:hover{background:#eef2f6}" +
      ".head-left{display:flex;align-items:center;gap:8px;flex-wrap:wrap}" +
      ".badge{font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;letter-spacing:.02em}" +
      ".badge-active{background:#dcfce7;color:#166534}" +
      ".badge-roadmap{background:#fef3c7;color:#92400e}" +
      ".chev{font-size:13px;color:#475569;transition:transform .18s ease}" +
      ".item.open .chev{transform:rotate(180deg)}" +
      ".body{display:none;padding:12px 16px 16px;border-top:1px dashed #cbd5e1;color:#334155;line-height:1.55;font-size:14px}" +
      ".item.open .body{display:block}" +
      ".grid{display:grid;grid-template-columns:1fr;gap:8px}" +
      ".row{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:8px 11px}" +
      ".row-k{font-size:11.5px;font-weight:700;text-transform:uppercase;letter-spacing:.03em;color:#475569;margin-bottom:2px}" +
      ".row-v{font-size:13.8px;color:#1e293b}" +
      ".note{background:#fffbeb;border-color:#fde68a}" +
      ".link-row{margin-top:10px;display:flex;flex-wrap:wrap;gap:8px}" +
      ".ext-link{display:inline-flex;align-items:center;gap:6px;padding:6px 11px;border-radius:8px;border:1px solid #cbd5e1;background:#f8fafc;color:#0f172a;font-size:13px;font-weight:600;text-decoration:none}" +
      ".ext-link:hover{background:#e2e8f0}";
    doc.head.appendChild(style);

    var box = doc.createElement("div");
    box.className = "box";

    var topBar = doc.createElement("div");
    topBar.className = "top";
    var h1 = doc.createElement("h1");
    h1.textContent = title;

    var actions = doc.createElement("div");
    actions.className = "actions";

    var allOpen = false;
    var toggleAllBtn = doc.createElement("button");
    toggleAllBtn.type = "button";
    toggleAllBtn.className = "btn";
    toggleAllBtn.textContent = lbl.expandAll;

    var closeBtn = doc.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "btn";
    closeBtn.textContent = lbl.close;
    closeBtn.addEventListener("click", function () { w.close(); });

    actions.appendChild(toggleAllBtn);
    actions.appendChild(closeBtn);
    topBar.appendChild(h1);
    topBar.appendChild(actions);
    box.appendChild(topBar);

    if (subtitle) {
      var subP = doc.createElement("p");
      subP.className = "sub";
      subP.textContent = subtitle;
      box.appendChild(subP);
    }

    var itemEls = [];

    function addMetaRow(parent, keyLabel, valText, extraClass) {
      if (!valText) return;
      var row = doc.createElement("div");
      row.className = "row" + (extraClass ? " " + extraClass : "");
      var k = doc.createElement("div");
      k.className = "row-k";
      k.textContent = keyLabel;
      var v = doc.createElement("div");
      v.className = "row-v";
      v.textContent = valText;
      row.appendChild(k);
      row.appendChild(v);
      parent.appendChild(row);
    }

    var DIRECT_LINKS = {"uz": [[["NOAA Tadqiqot #13163", "https://www.ncei.noaa.gov/access/paleo-search/study/13163"], ["NOAA Tadqiqot #14116", "https://www.ncei.noaa.gov/access/paleo-search/study/14116"], ["PANGAEA Dataset (DOI 871249)", "https://doi.pangaea.de/10.1594/PANGAEA.871249"], ["NOAA Paleolimnologiya (Osiyo)", "https://www.ncei.noaa.gov/pub/data/paleo/paleolimnology/asia/"], ["Neotoma DB (Markaziy Osiyo API)", "https://api.neotomadb.org/v2.0/data/sites?loc=POLYGON((64%2036,78%2036,78%2045,64%2045,64%2036))"], ["NOAA Speleotem Sahifasi", "https://www.ncei.noaa.gov/products/paleoclimatology/speleothem"]], [["NOAA Tree-Ring Xronologiyalari (Osiyo)", "https://www.ncei.noaa.gov/pub/data/paleo/treering/chronologies/asia/"], ["NOAA Tree-Ring O'lchovlari (Osiyo)", "https://www.ncei.noaa.gov/pub/data/paleo/treering/measurements/asia/"], ["NOAA Dendroiqlim Portali", "https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring"]], [["NOAA Guliya Muz O'zagi Katalogi", "https://www.ncei.noaa.gov/pub/data/paleo/icecore/trop/guliya/"], ["NOAA Quyosh Faolligi Katalogi", "https://www.ncei.noaa.gov/pub/data/paleo/climate_forcing/solar_variability/"], ["NOAA Vulqon Majburlash Katalogi", "https://www.ncei.noaa.gov/pub/data/paleo/climate_forcing/volcanic/"], ["NOAA Ice-Core Sahifasi", "https://www.ncei.noaa.gov/products/paleoclimatology/ice-core"]], [["Copernicus ERA5-Land Dataset (CDS)", "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land"], ["Open-Meteo Historical Weather API (ERA5)", "https://open-meteo.com/en/docs/historical-weather-api"]], [["Open-Meteo GloFAS Flood API", "https://open-meteo.com/en/docs/flood-api"], ["Copernicus GloFAS Portali", "https://www.globalfloods.eu/"], ["ISRIC SoilGrids v2.0 REST API (Axsikent misoli)", "https://rest.isric.org/soilgrids/v2.0/properties/query?lon=71.45&lat=40.88&property=clay&property=soc&property=phh2o&depth=0-30cm&value=mean"], ["ISRIC SoilGrids Xaritasi", "https://soilgrids.org/"]], [["FAO GAEZ Portali", "https://gaez.fao.org/"], ["FAO GAEZ EcoCrop Bo'limi", "https://gaez.fao.org/pages/ecocrop"]], [["PRIMAP-hist Rasmiy Sahifasi", "https://primap.org/primap-hist/"], ["Zenodo: PRIMAP-hist v2.8 Qidiruvi", "https://zenodo.org/search?q=PRIMAP-hist+v2.8"]], [["OSM Overpass Turbo", "https://overpass-turbo.eu/"], ["Overpass API Endpoint", "https://overpass-api.de/api/interpreter"], ["Wikidata SPARQL Xizmati", "https://query.wikidata.org/"]], [["OpenAlex Works API (Uzbekistan Paleoclimate)", "https://api.openalex.org/works?search=Uzbekistan+paleoclimate+archaeology"], ["OpenAlex Qidiruv", "https://openalex.org/works?search=Uzbekistan+paleoclimate+archaeology"], ["Google Scholar Qidiruv", "https://scholar.google.com/scholar?q=Uzbekistan+paleoclimate+archaeology"]], [["Open-Meteo Elevation API (Axsikent misoli)", "https://api.open-meteo.com/v1/elevation?latitude=40.88&longitude=71.45"], ["Macrostrat API va Geologiya", "https://macrostrat.org/docs/data-services"], ["GEM Global Active Faults (GeoJSON)", "https://github.com/GEMScienceTools/gem-global-active-faults"], ["HydroSHEDS Ma'lumotlari", "https://www.hydrosheds.org/products"], ["USGS MRDS Konlar Bazasi", "https://mrdata.usgs.gov/mrds/"]]], "en": [[["NOAA Study #13163", "https://www.ncei.noaa.gov/access/paleo-search/study/13163"], ["NOAA Study #14116", "https://www.ncei.noaa.gov/access/paleo-search/study/14116"], ["PANGAEA Dataset (DOI 871249)", "https://doi.pangaea.de/10.1594/PANGAEA.871249"], ["NOAA Paleolimnology (Asia)", "https://www.ncei.noaa.gov/pub/data/paleo/paleolimnology/asia/"], ["Neotoma DB (Central Asia API)", "https://api.neotomadb.org/v2.0/data/sites?loc=POLYGON((64%2036,78%2036,78%2045,64%2045,64%2036))"], ["NOAA Speleothem Portal", "https://www.ncei.noaa.gov/products/paleoclimatology/speleothem"]], [["NOAA Tree-Ring Chronologies (Asia)", "https://www.ncei.noaa.gov/pub/data/paleo/treering/chronologies/asia/"], ["NOAA Tree-Ring Measurements (Asia)", "https://www.ncei.noaa.gov/pub/data/paleo/treering/measurements/asia/"], ["NOAA Tree-Ring Portal", "https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring"]], [["NOAA Guliya Ice Core Directory", "https://www.ncei.noaa.gov/pub/data/paleo/icecore/trop/guliya/"], ["NOAA Solar Variability Directory", "https://www.ncei.noaa.gov/pub/data/paleo/climate_forcing/solar_variability/"], ["NOAA Volcanic Forcing Directory", "https://www.ncei.noaa.gov/pub/data/paleo/climate_forcing/volcanic/"], ["NOAA Ice-Core Portal", "https://www.ncei.noaa.gov/products/paleoclimatology/ice-core"]], [["Copernicus ERA5-Land Dataset (CDS)", "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land"], ["Open-Meteo Historical Weather API (ERA5)", "https://open-meteo.com/en/docs/historical-weather-api"]], [["Open-Meteo GloFAS Flood API", "https://open-meteo.com/en/docs/flood-api"], ["Copernicus GloFAS Portal", "https://www.globalfloods.eu/"], ["ISRIC SoilGrids v2.0 REST API (Axsikent sample)", "https://rest.isric.org/soilgrids/v2.0/properties/query?lon=71.45&lat=40.88&property=clay&property=soc&property=phh2o&depth=0-30cm&value=mean"], ["ISRIC SoilGrids Viewer", "https://soilgrids.org/"]], [["FAO GAEZ Portal", "https://gaez.fao.org/"], ["FAO GAEZ EcoCrop Page", "https://gaez.fao.org/pages/ecocrop"]], [["PRIMAP-hist Official Page", "https://primap.org/primap-hist/"], ["Zenodo: PRIMAP-hist v2.8 Search", "https://zenodo.org/search?q=PRIMAP-hist+v2.8"]], [["OSM Overpass Turbo", "https://overpass-turbo.eu/"], ["Overpass API Endpoint", "https://overpass-api.de/api/interpreter"], ["Wikidata SPARQL Service", "https://query.wikidata.org/"]], [["OpenAlex Works API (Uzbekistan Paleoclimate)", "https://api.openalex.org/works?search=Uzbekistan+paleoclimate+archaeology"], ["OpenAlex Web Search", "https://openalex.org/works?search=Uzbekistan+paleoclimate+archaeology"], ["Google Scholar Search", "https://scholar.google.com/scholar?q=Uzbekistan+paleoclimate+archaeology"]], [["Open-Meteo Elevation API (Axsikent sample)", "https://api.open-meteo.com/v1/elevation?latitude=40.88&longitude=71.45"], ["Macrostrat API & Data Services", "https://macrostrat.org/docs/data-services"], ["GEM Global Active Faults (GeoJSON)", "https://github.com/GEMScienceTools/gem-global-active-faults"], ["HydroSHEDS Data Products", "https://www.hydrosheds.org/products"], ["USGS MRDS Mineral Resources", "https://mrdata.usgs.gov/mrds/"]]]};
    rows.forEach(function (r, idx) {
      var isRich = !Array.isArray(r);
      var itemTitle = isRich ? r.name : r[0];

      var wrap = doc.createElement("div");
      wrap.className = "item";
      itemEls.push(wrap);

      var btn = doc.createElement("button");
      btn.type = "button";
      btn.className = "head";

      var leftPart = doc.createElement("span");
      leftPart.className = "head-left";
      var labelSpan = doc.createElement("span");
      labelSpan.textContent = itemTitle;
      leftPart.appendChild(labelSpan);

      if (isRich && r.status) {
        var badge = doc.createElement("span");
        badge.className = "badge " + (r.status === "roadmap" ? "badge-roadmap" : "badge-active");
        badge.textContent = r.status === "roadmap" ? lbl.roadmap : lbl.active;
        leftPart.appendChild(badge);
      }

      var chev = doc.createElement("span");
      chev.className = "chev";
      chev.textContent = "\u25be";

      btn.appendChild(leftPart);
      btn.appendChild(chev);
      btn.addEventListener("click", function () {
        wrap.classList.toggle("open");
      });

      var body = doc.createElement("div");
      body.className = "body";

      if (isRich) {
        var grid = doc.createElement("div");
        grid.className = "grid";
        addMetaRow(grid, lbl.provider, r.provider);
        addMetaRow(grid, lbl.coverage, r.coverage);
        addMetaRow(grid, lbl.variables, r.variables);
        addMetaRow(grid, lbl.role, r.role);
        addMetaRow(grid, lbl.note, r.note, "note");
        body.appendChild(grid);

        var directList = (key === "sources" && DIRECT_LINKS[lang] && DIRECT_LINKS[lang][idx])
          ? DIRECT_LINKS[lang][idx]
          : (r.url ? [[lbl.portal, r.url]] : []);
        if (directList.length) {
          var linkWrap = doc.createElement("div");
          linkWrap.className = "link-row";
          directList.forEach(function (pair) {
            var a = doc.createElement("a");
            a.className = "ext-link";
            a.href = pair[1];
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            a.textContent = pair[0] + " \u2197";
            linkWrap.appendChild(a);
          });
          body.appendChild(linkWrap);
        }
      } else {
        body.textContent = r[1];
      }

      wrap.appendChild(btn);
      wrap.appendChild(body);
      box.appendChild(wrap);
    });

    toggleAllBtn.addEventListener("click", function () {
      allOpen = !allOpen;
      itemEls.forEach(function (el) {
        el.classList.toggle("open", allOpen);
      });
      toggleAllBtn.textContent = allOpen ? lbl.collapseAll : lbl.expandAll;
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
