# UzPaC — 3-bosqich: instrumental kalibrlash tajribalari va ilmiy chegaralar

**Audit sanasi:** 2026-12-12  
**Repository:** `assafnurbek-sketch/uzpaleoclim`  
**Audit bazasi:** `main` @ `d1e9bb1762bb7eddaf894c20acfffb10b969f49f`  
**Bosqich:** reproducible exploratory calibration + evidence-gap closure  
**Ilmiy maqom:** daraxt halqalari uchun eksperimental fit va xronologik holdout baholash bajarilmoqda/bajarildi; bu hech bir proksi oilasini avtomatik ravishda ilmiy tasdiqlamaydi. Ishlab chiqarish rekonstruksiyasiga tasdiqlangan kalibrlangan model soni — **0**.

## 1. Qaror va asosiy natija

3-bosqichni ikki qatlamga ajratamiz:

1. **Eksperimental qatlam:** mavjud daraxt halqasi ma’lumotlari bilan takrorlanadigan, vaqt bo‘yicha ajratilgan kalibrlash tajribalari.
2. **Ilmiy tasdiqlash qatlami:** provenance, sayt mosligi, arxiv jarayoni, noaniqlik va mustaqil ilmiy ko‘rib chiqish to‘liq bo‘lmaguncha modelni production rekonstruksiyasiga kiritmaslik.

Bu PR birinchi qatlam uchun kod va CI artefaktlarini beradi; ikkinchi qatlam uchun ochiq talablar va bloklovchi holatlarni saqlaydi. Eksperiment koeffitsiyentlari faqat yangi CI artefaktida yoziladi. Eski manba qatorlari, mavjud natijalar va legacy koeffitsiyentlar almashtirilmaydi.

## 2. Daraxt halqalari: bajarilgan tajriba doirasi

### 2.1 Raw-RWL tajribasi

- NOAA ITRDB raw ring-width fayllaridan KYRG012–KYRG015 to‘rtta Picea saytining yillik xronologiyasi quriladi.
- Har bir raw core detrending modeli faqat 1959–1980 kalibrlash yillarida fit qilinadi; keyin shu fit validation yillariga qo‘llanadi.
- Xronologiya mediani va yakuniy scaling ham kalibrlash davridan olinadi. 1981–2005 proxy qiymatlari detrending/scaling parametrlariga ta’sir qilmaydi.
- ERA5 va ERA5-Land harorat, ERA5 yog‘ingarchilik mavsumiy targetlari alohida tekshiriladi.
- NOAA GHCN-Daily WMO 36982 mavjud bo‘lsa, u faqat regional Tien-Shan taqqoslash manbasi sifatida ishlatiladi; 1997-yildagi stansiya ko‘chishi sababli stansiya tekshiruvi 1996-yilda tugatiladi.
- Mavsum tanlash 1959–1980 ichidagi expanding-window blocked cross-validation bilan bajariladi. 1981–2005 holdout fit, feature/season selection va normalization uchun ishlatilmaydi.

### 2.2 PAGES2k v2.0.0 tajribasi

- NOAA/PAGES2k v2.0.0 dagi 13 ta Kyrgyz tree-ring `trsgi` seriyasi alohida yuklanadi va kalibrlashga alohida kiritiladi.
- `trsgi` — nashr qilingan standartlashtirilgan o‘sish indeksi; u raw RWL yoki raw RWI bilan bir xil ma’lumot emas.
- PAGES2k qatorlari bir xil KYRG kodli raw-RWL fayllariga qo‘shib yuborilmaydi.
- Har bir qator uchun harorat va yog‘ingarchilik target oilalari, PAGES2k seasonality metama’lumotiga muvofiq, alohida tekshiriladi.
- Kalibrlash davri 1959–1980, mustaqil reanalysis holdout 1981–2005.
- PAGES2k va raw-RWL metadata balandliklari ayrim saytlarda keskin farq qiladi. Manbalar mustaqil yarashtirilmaguncha balandlik bo‘yicha downscaling o‘chirib qo‘yilgan; nomuvofiq joylar uchun ERA5 native-grid query ishlatiladi.

### 2.3 Natijalarni talqin qilish

CI artefaktida raw climate inputs, source manifest/checksum, yillik proxy qatorlari, target qatorlari, fit koeffitsiyentlari va holdout metrikalari saqlanadi. Metrika yoki ijobiy holdout natijasi faqat tekshirilgan interval va target uchun eksperimental dalildir.

**Quyidagilar avtomatik ravishda ilmiy tasdiq hisoblanmaydi:**
- yuqori korrelyatsiya yoki past RMSE;
- blocked CV yoki holdout’da ijobiy skill;
- bir sayt uchun yaxshi natija;
- ERA5 bilan moslik;
- CI testlarining muvaffaqiyatli o‘tishi.

Hech bir model ming yillik transfer funksiyasi yoki barcha daraxt halqalari uchun umumiy kalibrlash deb e’lon qilinmaydi. Registryda `scientifically_calibrated_models = 0` saqlanadi.

## 3. Speleotema δ¹⁸O / δ¹³C: mavjud dalil va yechim yo‘li

Repositorydagi Kesang KS06A/KS08 va Ton TON1/TON2 qatorlari NOAA manba qiymatlari bilan solishtirilgan. Biroq δ¹⁸O uchun 6,443 kuzatuvdan faqat 85 tasiga, δ¹³C uchun 6,443 kuzatuvdan 84 tasiga noyob chronology-uncertainty bog‘lanishi qayd etilgan. Source-value match iqlimiy sezgirlik yoki zamonaviy kalibrlashni isbotlamaydi.

### 3.1 Topilgan tashqi ma’lumot manbalari

- **SISAL_monv1** (Treble et al., 2026; DOI: [10.5158/ARP/29W5J3](https://doi.org/10.5158/ARP/29W5J3), maqola DOI: [10.5194/essd-18-8667-2026](https://doi.org/10.5194/essd-18-8667-2026)) — 75 g‘or bo‘yicha monitoring ma’lumotlari va metama’lumotlarni jamlaydi. Ma’lumot turlari orasida yog‘in miqdori va izotoplari, tomchi suv δ¹⁸O/δ²H, drip rate hamda zamonaviy/farmed karbonat δ¹⁸O/δ¹³C bor.
- **GFZ Focus Site Central Asia — Speleothems and Monitoring**: [loyiha sahifasi](https://www.gfz.de/en/section/geomorphology/projects/focus-site-central-asia-palaeoclimate-environment-and-climate-change/speleothems-and-monitoring). GFZ Qirg‘izistonda yog‘in yig‘ish tarmog‘i va ayrim g‘orlarda harorat/namlik loggerlarini o‘rnatganini, loyiha 2011-yildan davom etayotganini bildiradi.

### 3.2 Nima hali hal bo‘lmadi

Ochiq manbalarda monitoring tarmog‘i mavjudligi tasdiqlanadi, lekin hozircha aynan KS06A/KS08 va TON1/TON2 namunalari olingan g‘orlar bilan site-ID/alias/koordinata bo‘yicha aniq moslik tasdiqlanmadi. SISAL_monv1 yoki GFZ sahifasidagi umumiy monitoring faktini shu namunalar uchun o‘lchovlar mavjud degan da’voga aylantirish mumkin emas.

### 3.3 Keyingi yechim bosqichlari

1. Original maqola va NOAA metadata’dan har bir namunaning aniq cave nomi, alias, koordinata, balandlik, namuna ID va stratigrafik kontekstini chiqarish.
2. SISAL_monv1 ma’lumotlar bazasida nom bilan emas, koordinata va alias bilan qidirish; mos kelgan har bir site/drip entity va original reference’ni qayd etish.
3. GFZ Focus Site Central Asia va original tadqiqotchilardan raw precipitation isotope, drip-water isotope, drip rate, modern carbonate va logger ma’lumotlarini so‘rash.
4. Agar faqat harorat/namlik loggerlari topilsa, ularni cave-process konteksti sifatida ishlatish; ular δ¹⁸O/δ¹³C kalibrlash o‘rnini bosmaydi.
5. δ¹³C uchun qo‘shimcha ravishda tuproq CO₂, o‘simlik qoplami, gidrologiya, prior calcite precipitation (PCP), cave pCO₂ va drip rate omillarini talab qilish.
6. Har bir monitoring qatorining vaqt oralig‘i, sampling cadence, analytical precision, standartlar va speleotema namunasiga bog‘lanishini hujjatlashtirish.

Shu dalillar kelmaguncha ikkala izotop proksi oilasi `BLOCKED` qoladi. Universal δ¹⁸O→temperature yoki δ¹³C→precipitation koeffitsiyenti kiritilmaydi.

## 4. Axsikent va Qanqa: provenance masalasi

Arxeologik sayt reyestrida quyidagi koordinatalar mavjud:

| Sayt | Reyestr koordinatasi |
|---|---:|
| Axsikent | 40.88° N, 71.45° E |
| Qanqa | 40.87° N, 69.00° E |

Lekin `data/axsikent_era5_1950_2025.csv` va `data/qanqa_era5_1950_2025.csv` fayllarida yil, `temp_mean_C`, `precip_mm` qiymatlaridan tashqari koordinata, ERA5 mahsulot versiyasi, CDS request parametrlari, grid cell, retrieval vaqti, agregatsiya kodi yoki checksum sidecar yo‘q. Shuning uchun ushbu fayllarni yuqoridagi sayt koordinatalariga bog‘lash hozircha isbotlanmagan.

### 4.1 Xavfsiz yechim

- Eski CSV fayllar o‘z holida saqlanadi va `NOT_ELIGIBLE` bo‘lib qoladi.
- Keyingi bosqichda arxeologik reyestrdagi koordinatalardan **yangi** ERA5 qatorlari olinadi.
- Har bir yangi qator uchun CDS so‘rovi, ERA5 versiyasi, koordinata va eng yaqin grid cell, o‘zgaruvchilar, birliklar, vaqt qamrovi, aggregation script, retrieval timestamp va SHA-256 sidecar birga saqlanadi.
- Yangi qatorlar eski CSV’larni tasdiqlovchi dalil deb olinmaydi; ular alohida qayta ishlab chiqarilgan instrumental reference bo‘ladi.

### 4.2 Arxeologik proksilarni kalibrlash chegarasi

Axsikent/Qanqa arxeobotanik topilmalari (urug‘, meva danagi, fitolit, kraxmal, ko‘mir va boshqalar) odatda stratigrafik/arkeologik kontekstga bog‘liq dalillardir; ular o‘z-o‘zidan yillik instrumental iqlim qatori emas. Kelajakda climate-proxy model qurishdan oldin har bir namuna uchun excavation project, trench/context/locus, stratigrafik birlik, sample ID, absolute dating va noaniqlik, taksonomik identifikatsiya, hisoblash birligi, namuna hajmi, recovery method va laboratoriya protokoli talab qilinadi. Turli proxy turlari bir qatorga qo‘shib yuborilmaydi.

## 5. Legacy kalibrlash kodidagi bloklovchi muammolar

Oldingi auditda quyidagi muammolar qayd etilgan va ular ushbu PR doirasida eski kodni avtomatik qayta yozish orqali “tuzatildi” deb hisoblanmaydi:

- `calibrate_uzb_meteo.py`: synthetic monthly fallback va mustaqil holdout yo‘qligi.
- `core_calibration_220.py`: yildan keyingi 10 yillik oynadan foydalanish, provenance gate yo‘qligi va fit qilingan qatorning o‘zida metrika chiqarish.
- `build_and_calibrate_220.py`: `synthesized_1900_2025` reference qatori va kelajak oynasi.
- `calibrate_and_export.py`: butun qator bilan fit qilib keyin tail’ni test deb baholash hamda mustaqil asoslanmagan isotope transfer koeffitsiyentlari.

Ushbu eski yo‘llarning natijalari ilmiy kalibrlash deb qabul qilinmaydi. Ularni keyinchalik alohida runtime gating va migratsiya bosqichida ko‘rib chiqish kerak.

## 6. Keyingi ma’lumotlarni qabul qilish uchun tayyor shartnoma

### G‘or monitoringi
- cave name/aliases, coordinates, elevation, cave depth, lithology;
- precipitation amount and δ¹⁸O/δ²H with sampling dates;
- drip-water δ¹⁸O/δ²H, drip rate;
- modern/farmed carbonate δ¹⁸O/δ¹³C;
- cave temperature, relative humidity, pCO₂;
- analytical precision, standards, instrument/lab methods, DOI and original reference;
- speleotema sample ID va monitoring entity orasidagi tasdiqlangan bog‘lanish.

### Axsikent/Qanqa instrumental qatori
- verified coordinates and coordinate source;
- ERA5 product/version, exact CDS request and retrieval timestamp;
- grid-cell coordinates, variables and native units;
- annual aggregation rule and code;
- missingness policy, source checksum and provenance sidecar.

### Axsikent/Qanqa archaeological proxy
- excavation/context/locus/sample identifiers;
- stratigraphic position, absolute dating and uncertainty;
- taxonomic determination, count/weight, sample volume and recovery protocol;
- separate records for macro-botanical remains, phytoliths, starch and charcoal;
- explicit proxy formation process and validation evidence before climate interpretation.

## 7. Saqlash va merge mezonlari

- Source proxy measurements, legacy ERA5 caches, existing result files and legacy coefficients are not overwritten.
- New experimental coefficients and scores exist only in the CI artifact until reviewed.
- No synthetic observations are created.
- No model is marked scientifically calibrated; registry count remains zero.
- All datasets lacking prerequisites remain blocked.
- CI tests validate code, data contracts and reproducibility—not the scientific truth of a proxy transfer function.
- Render deployment is outside this PR.

**Yakuniy hukm:** 3-bosqichni eksperimental daraxt-halqa ishlari va ilmiy chegaralari aniq qayd etilgan holda yopish mumkin. Speleotema monitoringi va Axsikent/Qanqa provenance bo‘shliqlari yashirilmaydi; ular aniq ma’lumot shartnomalari va keyingi import yo‘li bilan saqlanadi. Production ilmiy kalibrlangan modellar soni hozircha **0**.
