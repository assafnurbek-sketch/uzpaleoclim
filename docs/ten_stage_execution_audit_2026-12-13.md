# UzPaC — 10 bosqich bo‘yicha amaliy ijro auditi

**Sana:** 2026-12-13  
**Audit qilingan branch:** `main`  
**Audit qilingan commit:** `9d7e197fc36f56b286ea3012c7ad6b893ec67c82`  
**Ishchi branch:** `review/ten-stage-execution-audit-2026-12-13`  
**Ish turi:** mavjud kod, reyestr, hujjat va CI holatini o‘qish asosida integratsiyalangan audit.  
**Merge holati:** ushbu branch `main`ga birlashtirilmagan.

## Muhim xulosa

Oldingi suhbatda belgilangan 10 ta yirik yo‘nalishning ko‘p qismi repository’da avvalgi Case 1–19 va Phase 1–8 ishlari orqali qisman yoki texnik jihatdan bajarilgan. Shu sababli bu audit mavjud funksiyalarni takroran yozmaydi va eskirgan branchlarni ko‘r-ko‘rona birlashtirmaydi. Quyidagi holat «funksiya mavjud» va «ilmiy jihatdan tasdiqlangan» tushunchalarini qat’iy ajratadi.

**Joriy ilmiy maqom:** ilmiy tasdiqlangan paleoiqlim modeli — **0**.  
**Joriy release qarori:** **BLOCKED**.  
**Asos:** proksiga xos transfer funksiyalari, mustaqil validatsiya, xronologik covariance, ayrim ma’lumotlar provenance’i va arxeologik namuna darajasidagi dalillar hali yetarli emas.

## 10 bosqichning amaldagi holati

### 1. Zamonaviy meteorologik kuzatuvlar

**Holat: QISMAN BAJARILGAN**

Repository dalillari:
- `scripts/fetch_ghcnd_near_archaeological_sites.py` — NOAA GHCN-Daily stansiyalarini arxeologik joylar yaqinida qidirish va xom DLY ma’lumotlarini olish uchun pipeline.
- `scripts/fetch_era5_daily_sites.py` — ERA5 daily site acquisition.
- `data/dataset_registry.json` — `UZPAC-ERA5-DAILY-SITES-1950-2025` yozuvi mavjud; acquisition pipeline amalga oshirilgan, CI artefakti hali kutilayotgan deb belgilangan.
- `data/calibration_registry.json` — legacy ERA5 daily/master/seasonal fayllarining bir qismi `NOT_ELIGIBLE`.

Cheklovlar:
- Bu hali O‘zbekiston bo‘yicha 1900-yildan hozirgacha to‘liq, sifat nazoratidan o‘tgan stansiya qatori emas.
- Stansiya inventarizatsiyasi mavjudligi uzluksiz kuzatuv mavjudligini anglatmaydi.
- ERA5/ERA5-Land — reanalysis; ularni bevosita stansiya kuzatuvi yoki qadimgi iqlim dalili deb bo‘lmaydi.
- Axsikent/Qanqa eski annual CSV provenance’i mustaqil tasdiqlanmagan.

Keyingi ish: stansiya bo‘yicha qamrov, uzilishlar, stansiya tarixi, balandlik va sifat flaglarini to‘liq baholash; ERA5 bilan stansiya taqqoslashini alohida hisobot qilish.

### 2. Issiqxona gazlari va tabiiy forcing

**Holat: QISMAN BAJARILGAN**

Repository dalillari:
- PRIMAP-hist ma’lumoti `data/Guetschow_et_al_2026-PRIMAP-hist_v2.8_final_22-Sep-2026.csv`.
- EDGAR 2025 GHG workbook `data/EDGAR_2025_GHG_booklet_2025.xlsx`.
- GHG modullari va formula reyestridagi GHG oilalari mavjud.
- Solar TSI uchun NOAA named-column parser va forcing registry yozuvi mavjud.

Cheklovlar:
- Emissiya, atmosfera konsentratsiyasi, radiative forcing va harorat javobi alohida miqdorlar bo‘lib qolishi shart.
- `EVOLV2K`, `NASA GISS/Sato-Lacis` va `GloSSAC` registry’da nomzod manbalar; to‘liq harmonizatsiya qilingan forcing ma’lumotlari sifatida qabul qilinmagan.
- GHG, vulkanik, quyosh va ichki tebranishlarning Markaziy Osiyo haroratiga sababiy hissasi hali validatsiyalangan tahlil emas.

Keyingi ish: gazlar va forcing komponentlari uchun versiyalangan manba, birlik, qamrov va noaniqlikni yakunlash; ularni bir xil o‘lchov sifatida aralashtirmaslik.

### 3. Paleoiqlim proksi ma’lumotlar bazasi

**Holat: QISMAN BAJARILGAN**

Repository dalillari:
- `data/dataset_registry.json` 25 ta dataset yozuvini o‘z ichiga oladi.
- NOAA speleotema δ18O/δ13C, Guliya ice, tree-ring, solar forcing va boshqa dataset yozuvlari mavjud.
- ITRDB raw ring-width fayllari va Kyrgyz tree-ring master qatori saqlangan.
- PAGES2k v2.0.0 Kyrgyz reference-series acquisition pipeline mavjud.
- Neotoma Central Asia site inventory fayli mavjud.

Cheklovlar:
- Dataset reyestriga kiritilganlik uning barcha qatorlari ilmiy foydalanishga tayyorligini bildirmaydi.
- Ayrim manbalarda chronology, units, source version yoki calibration yetishmaydi.
- Speleotema va daraxt halqalari bitta umumiy transfer funksiyasiga birlashtirilmaydi.

Keyingi ish: har bir proksi uchun manba pasporti, o‘lchov birligi, xronologiya, temporal resolution, archive process va foydalanish cheklovlarini tekshirish.

### 4. Xronologiya va yosh noaniqligi

**Holat: QISMAN BAJARILGAN; muhim texnik qism bajarilgan**

Repository dalillari:
- `scripts/audit_phase1_data.py` va `scripts/audit_phase6_chronology_uncertainty.py` mavjud.
- `scripts/audit_chronology_evidence_resolution.py` sample depth’larni U-Th dated horizons bilan tasniflaydi.
- PR #49 `main`ga merge qilingan; merge commit `9d7e197fc36f56b286ea3012c7ad6b893ec67c82`.
- NOAA isotope observations uchun source matching va chronology matching alohida hisoblanadi.

Cheklovlar:
- Oldingi auditda 6,443 δ18O qiymatdan 85 tasi, 6,443 δ13C qiymatdan 84 tasi noyob exact-depth 2σ horizon linkiga ega bo‘lgan.
- Marginal reported 2σ interval coherent age-depth posterior yoki cross-depth covariance emas.
- `Age_Model_Method` maydoni tekshirilgan eksportlarda bo‘sh bo‘lgan.
- PR #49 dagi depth/horizon tasnifi yoshni interpolatsiya qilmaydi va kovariatsiyani taxmin qilmaydi.

Keyingi ish: original age-model fayllari, posterior age-depth draws/covariance, corrected-age semantics va depth coordinate convention’ni birlamchi manbadan olish.

### 5. Formulalar va rekonstruksiya algoritmlari

**Holat: AUDIT VA TEXNIK GATE BAJARILGAN; ILMIY KALIBRLASH YETARLI EMAS**

Repository dalillari:
- `data/formula_registry.json` 48 formula/metod oilasini ro‘yxatlaydi.
- `scripts/validate_formula_registry.py` registry tekshiruvini bajaradi.
- Hisoblash rejimlari va readiness gate’lari mavjud.
- ML benchmark va leakage nazorati uchun alohida modullar/testlar mavjud.

Cheklovlar:
- Reyestrdagi ayrim formulalar `UNVERIFIED`, `INVALID_*`, `HEURISTIC` yoki `EXPLORATORY` maqomida.
- δ18O/δ13C uchun universal, kalibrlanmagan koeffitsientlar ilmiy rekonstruksiya sifatida ishlatilmasligi kerak.
- Birlik jihatdan noto‘g‘ri gidrologik formulalar va tasdiqlanmagan agro-indekslar alohida bloklanishi kerak.
- Software test formula fizik jihatdan to‘g‘ri ekanini o‘zi isbotlamaydi.

Keyingi ish: har bir formula bo‘yicha birlik, fizik taxmin, manba, domain, kalibrlash va failure mode’ni tekshirish; noto‘g‘ri formulani yangi koeffitsient bilan dalilsiz almashtirmaslik.

### 6. Paleoekologik manbalar

**Holat: INVENTARIZATSIYA QISMAN BAJARILGAN; MA’LUMOT INTEGRATSIYASI OCHIQ**

Repository dalillari:
- `data/external_sources/neotoma_central_asia_sites.json`.
- SoilGrids va soil registry yozuvlari.
- GloFAS/hydrology va catchment water-balance kodlari.
- Oasis geography va environmental evidence registries.

Cheklovlar:
- Neotoma saytlari ro‘yxati pollen/macroremain kuzatuvlari to‘liq import qilinganini anglatmaydi.
- SoilGrids modelled product; mahalliy o‘lchov emas.
- Gidrologik grid qiymati daryo oqimi yoki yodgorlik suv ta’minotiga avtomatik tenglashtirilmaydi.
- Qadimgi tuproqni zamonaviy SoilGrids bilan bevosita tenglashtirish mumkin emas.

Keyingi ish: pollen, plant macrofossil, charcoal, soil profile va hydrology qatorlarini manba darajasida tekshirib, sayt/vaqt mosligini tasdiqlash.

### 7. Axsikent va Qanqa arxeologik-arxeobotanik dalillari

**Holat: ADABIYOT REYESTRI BOR; NAMUNA DARAJASIDAGI MA’LUMOT BLOKLANGAN**

Repository dalillari:
- `data/archaeobotanical_literature_registry.json` mavjud.
- Axsikent va Qanqa canonical yodgorlik reyestrida alohida site ID bilan saqlanadi.
- Axsikent va Qanqa uchun katalogda kontekst, stratigrafiya, namuna xronologiyasi va archaeobotanical sample-level yozuvlari repository inventarida mavjud emas deb qayd etilgan.

Cheklovlar:
- Global/regional comparator yodgorliklarining topilmalari Axsikent yoki Qanqa nomiga ko‘chirilmaydi.
- O‘simlik qoldiqlari bevosita harorat yoki yog‘in o‘lchovi emas.
- Namuna, qatlam, hajm, flotation usuli, takson, saqlanish va bevosita sana bo‘lmasa, miqdoriy ekologik model qurilmaydi.

Keyingi ish: qazishma kundaliklari, laboratoriya jadvallari, flotatsiya protokollari va namuna pasportlarini birlamchi hujjatlardan olish; bo‘lmagan qiymatlarni null/UNAVAILABLE saqlash.

### 8. Qadimgi ekologik muhit rekonstruksiyasi

**Holat: METODIK ASOS VA TAJRIBA BOR; REAL REGIONAL REKONSTRUKSIYA TASDIQLANMAGAN**

Repository dalillari:
- Case 14–16 integratsiyalangan validation gate mavjud.
- Phase 7 pseudoproxy tajribasi 54 ta synthetic/modelled scenario’ni sinaydi.
- Case 17–19 regional comparator va archaeobotanical source auditini jamlaydi.

Cheklovlar:
- Pseudoproxy tajribasi haqiqiy Markaziy Osiyo paleoiqlim rekonstruksiyasi emas.
- 90% bootstrap intervalining empirical truth coverage’i oldingi 54-scenario tajribasida 5.8–57.2% oralig‘ida bo‘lgan; nominal 90% qamrovga yetmagan.
- Bayesian hierarchical reconstruction age-depth covariance, proxy-specific response function va mustaqil calibration bo‘lmagani uchun BLOCKED.
- Ilmiy tasdiqlangan model soni 0.

Keyingi ish: archive-specific proxy-system models, yetarli zamonaviy monitoring, chronology ensemble va mustaqil regional validation dalillarini yig‘ish.

### 9. Kelajak iqlimi va ekologik ssenariylar

**Holat: PROTOTIP/SCENARIO QISMI BOR; CMIP6 ASOSIDAGI KELAJAK EKOLOGIYASI TASDIQLANMAGAN**

Repository dalillari:
- GHG/SSP modullari va dual SSP dashboard fayllari mavjud.
- Formula registry `SCEN-001` ni synthetic scenario, climate forecast emas deb belgilaydi.
- FAO-56 ET0 va crop-water-balance kodlari mavjud, ammo site validation talab etiladi.

Cheklovlar:
- CMIP6/ESGF yoki NASA NEX-GDDP-CMIP6 ma’lumotlari joriy dataset registry’da tasdiqlangan integratsiya sifatida qayd etilmagan.
- SSP ssenariysi prognoz emas; shartli kelajak yo‘li.
- Crop suitability va potential yield bir-biridan ajratilishi kerak.
- Qadimgi ekologik model kelajakni avtomatik bashorat qilmaydi.

Keyingi ish: CMIP6/SSP ma’lumotlarini versiya, model, ssenariy, bias-correction/downscaling va noaniqlik bilan integratsiya qilish; agroekologik modelni mustaqil agronomik kuzatuv bilan tekshirish.

### 10. Integratsiya, UI, provenance va yakuniy validatsiya

**Holat: MUHIM TEXNIK QISMI BAJARILGAN; RELEASE BLOKLANGAN**

Repository dalillari:
- Calculation mode/readiness API va UI.
- Case 8 integration manifest.
- Case 17–19 literature and independent proxy evidence closure.
- Case 14–16 integrated scientific validation.
- Case 17–19 evidence closure.
- Scientific validation GitHub Actions workflow.

Cheklovlar:
- CI natijasi hali to‘liq yakunlanmagan bo‘lsa, yakuniy muvaffaqiyat deb bo‘lmaydi.
- API/security, full end-to-end va production smoke testlar ilmiy release’dan alohida baholanadi.
- Run manifest barcha runtime source/cache/fallback hodisalarini to‘liq qamrab olishi kerak.
- Ilmiy maqom BLOCKED bo‘lib qoladi.

Keyingi ish: joriy main CI yakunini kutish; failed job bo‘lsa sababini ajratish; run manifest va API/security qamrovini yakunlash; foydalanuvchi amaliy tekshiruvidan so‘nggina merge qarorini qabul qilish.

## CI holati — audit paytidagi snapshot

- Main commit: `9d7e197fc36f56b286ea3012c7ad6b893ec67c82`.
- Run: `49160497486` (`scientific-validation`).
- Audit paytida holat: `in_progress`.
- Quyidagi bosqichlar muvaffaqiyatli tugagan: compile supported runtime, unit/regression tests, δ18O audit, δ13C audit, chronology evidence resolution, Phase-6 chronology uncertainty, Phase-1 data audit, JavaScript syntax, scientific JSON contracts, formula registry validation, calibration audit, PAGES2k reference fetch.
- Tree-ring sensitivity, PAGES2k calibration, independent back-test, pseudoproxy suite, integrated report, lint va final report qadamlari audit paytida hali bajarilayotgan edi.
- Shuning uchun ushbu hujjat CI yakuniy green deb da’vo qilmaydi.

## Merge oldidan foydalanuvchi amaliy tekshiruvi uchun mezonlar

1. Ilova ochilishi va asosiy sahifalar ishlashi.
2. «Ma’lumotlar tahlili» va hisoblash rejimlari readiness holatini to‘g‘ri ko‘rsatishi.
3. Ma’lumot yetishmaganda hisoblash bloklanishi yoki aniq cheklov bilan qaytishi.
4. VERIFIED, PARTIALLY_VERIFIED, NOT_VERIFIED, REJECTED holatlari aralashmasligi.
5. Exploratory/synthetic natijalar qadimgi iqlimning real rekonstruksiyasi sifatida ko‘rsatilmasligi.
6. Axsikent/Qanqa arxeobotanik sample-level ma’lumotlari yo‘q bo‘lsa, UI ularni uydirmasligi.
7. Pastdagi CI va scientific gate natijalari UI’dagi status bilan mos bo‘lishi.
8. Mavjud ma’lumotlar, legacy fayllar va natijalar o‘chirilmagan bo‘lishi.

## Yakuniy qaror

Bu 10 bosqich bo‘yicha repository’dagi mavjud ishlar bitta auditga jamlandi. Ko‘plab texnik qismlar allaqachon `main`da mavjud; ammo ilmiy rekonstruksiya uchun asosiy dalil va kalibrlash cheklovlari qolmoqda. Shu sababli bu PR — audit va foydalanuvchi tekshiruvi uchun tayyorlangan hujjatlashtirish o‘zgarishi; u ilmiy release yoki avtomatik merge uchun ruxsat emas.

**Foydalanuvchi tekshiruvidan o‘tmaguncha merge qilinmasin.**
