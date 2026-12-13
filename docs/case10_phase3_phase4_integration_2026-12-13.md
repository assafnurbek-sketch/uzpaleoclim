# UzPaC — 3–4-bosqichlar: vohalararo dalil qiyosi, kalibrlash va noaniqlik

**Sana:** 2026-12-13  
**Branch:** `case9/analysis-exploratory-integration-2026-12-13`  
**Scope:** Case 9 bilan integratsiyalangan 3–4-bosqichlar  
**Ilmiy maqom:** evidence inventory va takrorlanadigan eksperimental metodlar; hech bir proxy oilasi ilmiy tasdiqlangan deb e’lon qilinmaydi.

## 1. Vohalararo qiyosiy tahlil

### 1.1 Farg‘ona va Choch–Iloq birliklari
- Taqqoslash birliklari `fergana_valley` va `tashkent_oasis` sifatida saqlanadi.
- `data/oasis_comparison_registry.json` va `data/oasis_geography_registry.json` manbalar, gidrologik tizimlar, geografik parametrlar va dalil guruhlarini beradi.
- Tarixiy davrga xos tasdiqlangan poligon hozircha mavjud emas; ikkala birlikning geometriyasi `coarse_candidate_screening_only`.
- Zamonaviy ma’muriy chegara, DEM havzasi yoki koordinata bounding-box’i tarixiy voha chegarasi sifatida qabul qilinmaydi.

### 1.2 Yodgorliklar va koordinatalar
- `data/uzb_archaeological_sites.json` dan koordinata va yodgorlik identifikatorlari olinadi.
- Farg‘ona va Toshkent vohasi uchun `candidate_region_ids` orqali nomzod yodgorliklar ko‘rsatiladi.
- Har bir yozuv `UNRESOLVED_CANDIDATE_ONLY` deb qaytariladi; `region_id` avtomatik to‘ldirilmaydi.
- Legacy yozuvdagi hudud nomi verifikatsiya qilinadigan bibliografik dalil o‘rnini bosa olmaydi.

### 1.3 Manba va geoma’lumotlar
- API endi oasis source catalog, regional evidence register va historical map catalog yozuvlarini review statusi bilan qaytaradi.
- Bibliografik metadata yoki abstract ko‘rilgani to‘liq matn, xarita yoki geometriya tekshirildi degani emas.
- Map catalog yozuvlari xarita/atlasni topish uchun lead; scan, masshtab, CRS, georeferencing residual va litsenziya mustaqil tekshirilmaguncha chegarani tasdiqlamaydi.

### 1.4 Proksi, instrumental qamrov va davriy moslik
- Datasetlar so‘ralgan CE oralig‘i, nominal qamrov, provenance va known issues bilan qaytariladi.
- Datasetning vohaga mansubligi faqat registryda aniq `region_id` bo‘lsa ko‘rsatiladi; koordinata yaqinligi bilan tayinlanmaydi.
- Umumiy vaqt oynasi arxeologik faza, instrumental qamrov va proksi xronologiyasining tekshirilgan kesishmasi bo‘lishi kerak.
- Hozirgi reyestr umumiy davr, regionally assigned proxy series va authoritative polygons’ni tasdiqlamaydi. Shu sababli raqamli iqlim reytingi bloklangan.

## 2. Kalibrlash va instrumental provenance

### 2.1 ERA5 / NOAA
- ERA5 — gridded reanalysis, stansiya kuzatuvi emas.
- Legacy ERA5 daily/annual/seasonal fayllarining ayrimlari noto‘g‘ri cadence, juda kam qiymat xilma-xilligi, bo‘sh qatorlar yoki provenance sidecar yo‘qligi sababli `NOT_ELIGIBLE`.
- Axsikent/Qanqa eski annual CSV’lari koordinata, CDS request, grid-cell, version, aggregation va retrieval provenance bilan bog‘lanmagan; ular tasdiqlangan sayt instrumental qatori sifatida ishlatilmaydi.
- Yangi 1950–2025 ERA5 daily site acquisition va FAO-56 ET0 pipeline CI artifact sifatida ishlaydi; bu station-calibrated yoki paleoclimate proxy calibration natijasi emas.
- NOAA raw-RWL va PAGES2k v2.0.0 Kyrgyz `trsgi` qatorlari alohida saqlanadi, birlashtirilmaydi.

### 2.2 Arxivga xos kalibrlash
- Daraxt halqalari: 1959–1980 kalibrlash va 1981–2005 xronologik holdout bilan eksperimental fit. Raw RWL va PAGES2k qatorlari alohida pipeline.
- Speleotem δ¹⁸O: 6,443 kuzatuvdan 85 tasigina noyob exact-depth chronology uncertainty linkiga ega; zamonaviy g‘or suvi/karbonat/precipitation isotope monitoring mosligi tasdiqlanmagan.
- Speleotem δ¹³C: 6,443 kuzatuvdan 84 tasigina noyob exact-depth linkiga ega; archive-specific modern monitoring va response function yo‘q.
- Axsikent/Qanqa arxeobotanik qoldiqlari kontekstual ekologik dalildir; ular yillik instrumental iqlim targeti emas.
- Ilmiy kalibrlangan modellar soni `0` bo‘lib qoladi.

## 3. Mustaqil validatsiya

Phase-4 pipeline quyidagilarni o‘z ichiga oladi:
- raw-RWL uchun leave-one-site-out;
- PAGES2k uchun leave-one-proxy-out;
- expanding-window rolling-origin / chronological blocked backtest;
- 5 va 10 yillik contiguous test blocks;
- Ebisuzaki phase-randomized surrogate significance;
- Benjamini–Hochberg FDR;
- RE, CE, RMSE, MAE, bias va skill diagnostics.

Calibration/feature/season selection faqat 1959–1980 davrida bajariladi; 1981–2005 holdout fit va tanlovga qo‘shilmaydi. Holdout natijasi yoki ijobiy metrika ilmiy tasdiq hisoblanmaydi.

## 4. Bayesian va Monte Carlo noaniqlik

- `chronology_uncertainty.py` manbada aniq ko‘rsatilgan marginal 2σ intervalni hisoblaydi; bu avtomatik ravishda 95% ehtimollik yoki coherent age-depth ensemble degani emas.
- Bayesian hierarchical readiness gate response function, instrumental overlap, independent validation, age-depth covariance, measurement error, verified site metadata va kamida ikki mustaqil site talab qiladi. Hozirgi dalillar bilan natija `BLOCKED`.
- Yangi `moving_block_residual_ensemble` kalibrlash/training residuallaridan seeded moving-block Monte Carlo ensemble yaratadi. Faqat training residuallaridan foydalanish shart; holdout residuallari taqiqlanadi.
- Ushbu Monte Carlo residual intervali xronologiya covariance, proxy formation, spatial representativeness yoki model structure uncertainty’ni qamramaydi. U mustaqil holdout coverage bilan tekshirilmaguncha exploratory hisoblanadi.
- Phase-7 pseudoproxy suite 54 ta synthetic/modelled scenario’dan iborat. U real Central Asian reconstruction emas; site-bootstrap 90% interval coverage 5.8–57.2% bo‘lgan va nominal coverage’ni bajarmagan.

## 5. API va UI

- `GET /api/oasis_comparison?start=<CE>&end=<CE>`: comparison units, candidate site coordinates, source catalog, regional evidence, map leads, proxy/instrumental inventory.
- `GET /api/calibration_validation`: Phase 3/4 calibration, provenance, independent validation, Bayesian readiness va uncertainty gate.
- `GET /api/data_analysis?start=<CE>&end=<CE>`: descriptive inventory bilan birga Phase 3/4 readiness snapshot.
- UI oasis comparison natijasida manbalar va nomzod yodgorlik koordinatalarini ko‘rsatadi; mansublikni tasdiqlamaydi.

## 6. Preservation and acceptance
- Source files, old results and legacy coefficients are not overwritten.
- No missing values, regional memberships, historical borders, or common periods are invented.
- Synthetic pseudoproxy output is labelled synthetic and is never substituted for real observations.
- Production/scientific reconstruction remains blocked until source provenance, archive-specific calibration, chronology uncertainty, independent validation and scientific review are complete.
- CI tests verify software contracts; they do not constitute scientific approval.
