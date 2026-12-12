# UzPaC — 3-bosqich instrumental kalibrlashga tayyorgarlik auditi

**Audit sanasi:** 2026-12-12  
**Repository:** `assafnurbek-sketch/uzpaleoclim`  
**Audit bazasi:** `main` @ `d1e9bb1762bb7eddaf894c20acfffb10b969f49f`  
**Audit turi:** instrumental/proksi ustma-ust davri, provenance, kalibrlashga yaroqlilik va mavjud kalibrlash kodining metodologik auditi  
**Ilmiy maqom:** kalibrlashga tayyorgarlik auditi; transfer funksiyasi fit qilinmagan va mustaqil validatsiya bajarilmagan.

## 1. Qisqa xulosa

3-bosqichning maqsadi — har bir proksini zamonaviy instrumental iqlim bilan arxiv, hudud va mavsumga xos tarzda kalibrlash hamda alohida davrda tekshirish. Ushbu auditda repository ichidagi nomzod ma’lumotlar, registry va kalibrlash skriptlari tekshirildi.

**Natija: hozircha hech bir proksi–instrumental juftlik ilmiy kalibrlashga tayyor deb tasdiqlanmadi.** Bu kalibrlashning muvaffaqiyatsizligi emas; zarur manba va moslik dalillari yetarli emasligini bildiradi. Machine-readable tafsilotlar `data/calibration_registry.json` da berilgan.

- ERA5 nomli legacy daily/local fayllar amalda oylik sanalardan iborat va/yoki past qiymat xilma-xilligiga ega.
- 1950–2025 Axsikent va Qanqa yillik CSV fayllari 76 yillik qator ko‘rinishida, lekin audit qilingan snapshotda ularga mos provenance sidecar yoki qayta tiklanadigan so‘rov metama’lumoti yo‘q.
- Stansiya identifikatori va QC metama’lumotlari bilan tasdiqlangan instrumental kuzatuv qatori registryda aniqlanmadi.
- Speleotema δ18O/δ13C source-value match natijalari mavjud, ammo bu iqlim kalibrlash emas; xronologik noaniqlikning faqat 85/6,443 (δ18O) va 84/6,443 (δ13C) kuzatuvga noyob bog‘lanishi qayd etilgan.
- Daraxt halqalari uchun 1950–2006 nominal overlap (57 yil) bor, ammo sayt koordinatalari/elevation va mustaqil instrumental moslik tekshirilmagani sababli bu faqat nomzod davr.
- Mavjud kalibrlash skriptlarida synthetic fallback, kelajak oynasi, butun qator bilan fit qilib keyin test qilish va sintez qilingan 1900–2025 qatorlarni reference sifatida ishlatish kabi muammolar aniqlandi.

## 2. Instrumental ma’lumotlar auditi

### 2.1 ERA5 legacy keshlar

Phase 1 inventarizatsiyasi quyidagilarni aniqlagan:

| Guruh | Inventar | Kalibrlash holati |
|---|---|---|
| `era5_safe_daily_*.json` | 215 fayl; 912 ta oylik 15-sana; har bir o‘zgaruvchida 4 noyob son | BLOCKED |
| `era5_local_master_*.json` | 3 fayl; 912 ta oylik sana; 4 noyob son | BLOCKED |
| `era5_local_seasonal_*.json` | 12 fayl; 360 ta oylik sana (1951–1980); 4 noyob son | BLOCKED |
| `era5_master_*.csv` | 225 fayl; 219 tasi header-only; qolgan 6 tasida provenance sidecar yo‘q | BLOCKED |

Bu fayllar o‘chirilmaydi va asl holida saqlanadi. Ularni daily yoki ishonchli yillik instrumental qator sifatida kalibrlashga qo‘shish mumkin emas.

### 2.2 Axsikent va Qanqa yillik qatorlari

`data/axsikent_era5_1950_2025.csv` va `data/qanqa_era5_1950_2025.csv` fayllari har biri 1950–2025 oralig‘idagi 76 yillik qatorni, `temp_mean_C` va `precip_mm` ustunlarini saqlaydi.

Lekin fayl ichida mahsulot versiyasi, aniq grid cell, so‘rov URL/parametrlari, retrieval sanasi, agregatsiya usuli yoki checksum sidecar mavjud emas. Shu sababli:
- ularni hozircha provenance-verified ERA5 target deb bo‘lmaydi;
- ERA5 reanalysis qiymatlarini mahalliy meteorologik stansiya kuzatuvi deb atash mumkin emas;
- harorat va yog‘ingarchilik birliklari hamda yillik yig‘ish/o‘rtachalash usuli qayta ishlab chiqariladigan bo‘lishi kerak.

### 2.3 Stansiya kuzatuvlari

Audit qilingan dataset registry va repository tree ichida stansiya ID, koordinata/balandlik, o‘lchov birligi, QC flag, homogenizatsiya tarixi va provenance bilan hujjatlashtirilgan instrumental stansiya qatori aniqlanmadi. Bu boshqa joyda mavjud emas degani emas; faqat ushbu repository snapshotida dalil topilmagan.

## 3. Proksi–instrumental overlap

### δ18O speleotemalari

NOAA bilan tozalangan qiymatlar mosligi 6,443/6,443. Biroq 85/6,443 kuzatuvga xronologik 2σ noaniqlik noyob bog‘langan. Source match iqlimiy sezgirlikni ko‘rsatmaydi. Zamonaviy g‘or monitoringi (tomchi suv, g‘or suvi, kaltsit, yog‘in izotopi) va mavsumiy instrumental targetlar repository registryda ko‘rsatilmagan. Shu bois zamonaviy overlap tasdiqlanmagan.

### δ13C speleotemalari

NOAA bilan qiymatlar mosligi 6,443/6,443, noyob chronology-uncertainty bog‘lanishi 84/6,443. δ13C o‘simlik qoplami, tuproq CO₂, gidrologiya, suv stressi va g‘or jarayonlariga javob berishi mumkin. Zamonaviy monitoring va archive-specific model bo‘lmasdan uni bevosita harorat yoki yog‘ingarchilikka aylantirish mumkin emas.

### Daraxt halqalari

Master qator 1,313 yillik yozuvni 694–2006 CE oralig‘ida qamrab oladi. 1950–2006 nominal kesishma 57 yil. Biroq:
- 326 yilda faqat bitta sayt qatori mavjud;
- Kyrg001–Kyrg005 va Kyrg007 nomli olti manbada bir xil koordinata qayd etilgan;
- to‘rtta sayt metama’lumotida elevation yo‘q;
- raw chronology QC, crossdating, detrending va saytga mos mavsumiy target bilan kalibrlash dalili yetarli emas.

Shu sababli bu overlap faqat `POTENTIAL_OVERLAP_UNVERIFIED`.

## 4. Mavjud kalibrlash kodidagi muhim kamchiliklar

### `calibrate_uzb_meteo.py`

Fallback helper synthetic oylik 1950–2025 iqlim payloadini mavsumiy takroriy konstantalar bilan yaratadi. Skript instrumental/CO₂e va paleoproksi qiyaliklarini alohida xronologik mustaqil holdout’siz hisoblaydi. Bunday natijani instrumental kalibrlash deb bo‘lmaydi.

### `core_calibration_220.py`

- ERA5 CSV fayllarini o‘qishdan oldin provenance gate chaqirilmaydi.
- Har bir target yil `y` uchun reference `y..y+9` yillarining o‘rtachasidan tuziladi; bu target yilga kelajak ma’lumotini kiritadi.
- Bias `y <= 1990` davrida o‘rganilgan bo‘lsa-da, ko‘rsatilgan asosiy corrected metrikalar barcha qator bo‘yicha hisoblanadi.
- Natijadagi `calibrated` status mustaqil validatsiya dalili emas.

### `build_and_calibrate_220.py`

- ML qatori bo‘lmagan holatda `synthesized_1900_2025` rejimida reference ma’lumotdan sun’iy prognoz qatori tuziladi.
- Decadal reference yana `y..y+9` kelajak yillarini ishlatadi.
- Sintez qilingan qatorni instrumental kuzatuvga qarshi kalibrlash deb talqin qilib bo‘lmaydi.

### `calibrate_and_export.py`

- Koeffitsiyentlar barcha mavjud qatorlardan fit qilinadi, keyin qatorning oxirgi qismi test sifatida baholanadi. Demak, test qismi fit vaqtida allaqachon ishlatilgan.
- δ18O→temperatura/namlik va δ13C→vegetatsiya koeffitsiyentlari mustaqil arxiv/site/mavsum kalibrlash dalilisiz qo‘llanadi.
- Bu kod mustaqil holdout natijasi bermaydi.

Bu audit skriptlarni o‘zgartirmaydi yoki o‘chirib tashlamaydi; faqat ularning hozirgi natijalarini ilmiy kalibrlash sifatida ishlatmaslik kerakligini qayd etadi.

## 5. Kalibrlashga ruxsat berishdan oldingi talablar

Har bir proksi uchun quyidagi shartlarning barchasi bajarilishi kerak:

1. Instrumental manba va mahsulot versiyasi, retrieval so‘rovi, koordinata/grid, vaqt qamrovi, birliklar va SHA-256 provenance sidecar.
2. Stansiya ma’lumoti bo‘lsa: station ID, balandlik, asbob/QC, missingness va homogenizatsiya tarixi.
3. Proksi uchun archive/site ID, o‘lchangan parametr, birlik, chronology va uning noaniqligi, namuna vaqt aniqligi va arxiv jarayoni.
4. Bir xil vaqt va mavsumga moslangan overlap sanalari va sample count; yashirin interpolatsiya yoki ekstrapolatsiyasiz.
5. Oldindan belgilangan chronological train/validation split. Validation ma’lumoti fit, feature selection, normalization yoki model tanlashda ishlatilmasligi kerak.
6. Harorat, yog‘ingarchilik va mavsumiy targetlar alohida aniqlanishi; δ18O universal termometr deb olinmasligi.
7. Climatology/persistence baseline, residual diagnostikasi, noaniqlik propagatsiyasi va qayta ishlab chiqariladigan mustaqil test hisoboti.

## 6. O‘zgarishlar va xavfsizlik

Ushbu PR faqat quyidagilarni qo‘shadi:
- `data/calibration_registry.json` — mashina o‘qiydigan dataset/proksi overlap va kod muammolari inventari;
- `docs/phase3_instrumental_calibration_audit_2026-12-12.md` — batafsil audit hisoboti;
- `scripts/validate_calibration_audit.py` — registry integrity validator;
- `tests/test_calibration_audit.py` — audit qoidalari va noto‘g‘ri “calibrated” da’volariga qarshi testlar;
- CI’da Phase 3 registry validator bosqichi.

**Saqlash kafolati:** source CSV/JSON, proxy qiymatlari, ERA5 keshlar, natija fayllari va mavjud formulalar o‘zgartirilmaydi. Hech qanday yangi koeffitsiyent fit qilinmaydi. Render deploy bajarilmaydi.

## 7. Yakuniy hukm

3-bosqichning **audit va test artefaktlari** tayyorlanishi mumkin, ammo ilmiy kalibrlashning o‘zi hali boshlashga tayyor emas. Hozirgi repository holatida barcha nomzod datasetlar `BLOCKED`. Keyingi haqiqiy kalibrlash ishlari uchun avval provenance-verified instrumental ma’lumotlar, archive-specific modern monitoring/overlap va chronology metadata taqdim etilishi kerak.

Audit validatorining muvaffaqiyatli ishlashi faqat hujjat va registry yaxlitligini tasdiqlaydi; u iqlimiy koeffitsiyentlar yoki rekonstruksiya aniqligini tasdiqlamaydi.
