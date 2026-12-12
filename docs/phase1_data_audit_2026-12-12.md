# UzPaC — 1-bosqich ma’lumotlar va xronologiya auditi

**Audit bazasi:** main, commit 076d1b4ce398b8aefc53a860326dda278a9e21e8  
**Audit turi:** manba inventarizatsiyasi, metama’lumot, vaqt qamrovi va strukturaviy sifat auditi  
**Ilmiy maqom:** 1-bosqichning dastlabki xulosalari; mustaqil paleoiqlim rekonstruksiyasi validatsiyasi emas.

## 1. Maqsad va qoidalar

Ushbu bosqich UzPaC ishlatishi mumkin bo‘lgan ma’lumotlarning kelib chiqishi, birliklari, xronologiyasi, vaqt aniqligi va strukturaviy holatini tekshiradi.

- Asl ma’lumotlar o‘zgartirilmaydi va o‘chirilmaydi.
- SHA-256 faqat fayl yaxlitligini tekshirishga xizmat qiladi; manbaning ilmiy sifatini tasdiqlamaydi.
- Strukturaviy avtomatlashtirilgan tekshiruv hech bir datasetga VERIFIED maqomini bermaydi.
- NOT_VERIFIED ma’lumotlar o‘chirilmaydi; ularning ilmiy hisoblashga kirishi to‘xtatilishi yoki cheklanishi kerak.
- Sintetik, interpolatsiya qilingan yoki modeldan olingan qiymatlar o‘lchangan kuzatuv sifatida ko‘rsatilmaydi.
- Proksining iqlimiy talqini faqat manba auditi bilan tasdiqlanmaydi; buning uchun alohida kalibrlash va mustaqil back-test zarur.

## 2. Repository inventarizatsiyasi

Git tree bo‘yicha data/ ichida 750 ta fayl mavjud:

| Format | Fayllar |
|---|---:|
| JSON | 483 |
| CSV | 238 |
| TXT | 27 |
| XLSX | 1 |
| Boshqa (.DS_Store) | 1 |
| **Jami** | **750** |

Muhim guruhlar:

| Guruh | Fayl soni | Dastlabki holat |
|---|---:|---|
| era5_master_*.csv | 225 | 219 ta fayl faqat sarlavhadan iborat; 6 tasida qo‘shimcha mazmun bor |
| era5_safe_daily_*.json | 215 | Namuna tekshiruvida daily nomi vaqt aniqligini isbotlamaydi |
| era5_local_master_*.json | 3 | Tekshirilgan namunada uzoq qator va atigi 4 noyob sonli qiymat |
| era5_local_seasonal_*.json | 12 | Mavsumiy qatorlar; manba va vaqt qadami alohida tekshirilishi kerak |
| era5_seasonal_*.json | 17 | Mavsumiy qatorlar; manba/provenance tekshiruvi zarur |
| data/treerings/*.txt | 14 | NOAA daraxt halqasi xom manbalari |

era5_master_*.csv fayllarining 219 tasi ma’lumot qatoriga ega emas. Ular kalibrlash, trening yoki validatsiyaga kiritilmasligi kerak. Fayllar saqlanadi.

era5_safe_daily nomli to‘rtta turli koordinata faylida 912 ta sana 1950-01-15 dan 2025-12-15 gacha, ya’ni oyning 15-kuni bo‘yicha joylashgan; tekshirilgan sonli iqlim massivlarida atigi to‘rtta noyob qiymat bo‘lgan. Bu namunalarning vaqt qadami kunlik emasligini ko‘rsatadi. Bu topilma barcha 215 faylga avtomatik tatbiq qilinmaydi: PR CI ishida yangi audit skripti har bir JSON faylining vaqt o‘qini va qiymatlar xilma-xilligini alohida skanerlaydi.

era5_local_master_40.75_72.72.json namunasida 912 ta vaqt nuqtasi va tekshirilgan sonli o‘zgaruvchilarda to‘rtta noyob qiymat kuzatilgan. Bunday qator yillararo iqlim o‘zgarishini kalibrlash uchun yaroqli deb qabul qilinmaydi.

## 3. Speleotema izotoplari

NOAA DOI: [10.25921/73x9-kn53](https://doi.org/10.25921/73x9-kn53)

Oldingi manba-moslik auditi to‘rtta δ18O tozalangan CSV qatoridagi 6 443 qiymatning barchasini tegishli NOAA manba qiymatlari bilan moslashtirgan:

| Dataset | Qatorlar | NOAA mosligi | Yosh birligi | Noyob bog‘langan 2σ noaniqlik |
|---|---:|---:|---|---:|
| Kesang KS06A | 134 | 134/134 | ka BP | 7 |
| Kesang KS08 | 51 | 51/51 | ka BP | 5 |
| Tonnel’naya TON1 | 3 791 | 3 791/3 791 | yr BP | 27 |
| Tonnel’naya TON2 | 2 467 | 2 467/2 467 | yr BP | 46 |
| **Jami** | **6 443** | **6 443/6 443** | | **85** |

Natija: qiymatlarning NOAA manbasi bilan mosligi 100%, ammo xronologik noaniqlik faqat 85/6 443 kuzatuvga noyob tarzda bog‘langan. Qolgan noaniqliklar NOT_VERIFIED; ularni taxminiy qiymatlar bilan to‘ldirish mumkin emas.

Qo‘shimcha holatlar:

- TON1 da 2 ta takrorlangan NOAA yosh/izotop mosligi sababli yagona manba qatori/chuqurlikni aniqlash mumkin emas.
- TON1 da 29, TON2 da 22 ta NOAA qatori yosh yoki izotop qiymati bo‘yicha yaroqsiz.
- TON1 da 22, TON2 da 9 ta tozalangan yosh takrorlangan.
- Kesang yosh birligi ka BP bo‘lib, yillarga aylantirish koeffitsienti 1 000; Tonnel’naya yr BP bo‘lib, koeffitsient 1.
- BP referens nuqtasi 1950-yil.

Bu audit manba mosligini tekshiradi, δ18O ning bevosita harorat yoki yog‘ingarchilikka aylantirilishini tasdiqlamaydi. δ13C uchun NOAA va tozalangan fayllar mavjud, ammo amaldagi avtomatlashtirilgan ingestion auditi δ18O ga qaratilgan; δ13C uchun mustaqil parser va xronologik bog‘lash auditi talab qilinadi.

## 4. Daraxt halqalari

data/treerings/ ichida 14 ta NOAA xom manba fayli mavjud. Metama’lumotlarda quyidagi nashr DOI’lari qayd etilgan:

- Esper va boshq. (2007): [10.1007/s00468-006-0104-0](https://doi.org/10.1007/s00468-006-0104-0)
- Shiyatov va boshq. (2013): [10.1038/ngeo1797](https://doi.org/10.1038/ngeo1797)

Fayllarda Juniperus va Picea schrenkiana kabi turlar ko‘rsatilgan. 4 ta sayt yozuvida balandlik (Elevation_m) ko‘rsatilmagan. Kyrg001–Kyrg007 nomli yetti manbada koordinatalar bir xil — 40.1667° N, 72.5833° E — ko‘rsatilgan; bu koordinatalarning saytlar kesimida to‘g‘riligi birlamchi nashr/xom metama’lumotlar bilan qayta tekshirilishi kerak.

data/kyrg_treering_master.csv:
- 1 313 yillik qator;
- 694–2006 CE;
- bir yilda 1–14 sayt qamrovi;
- 326 yilda faqat bitta sayt qatori.

integrate_treerings.py dagi mavjud integratsiya sayt qatorlarini Z-score bo‘yicha standartlashtirib, so‘ng oddiy o‘rtacha oladi. Bu operatsiya standart dendroxronologik detrending, RCS/standart xronologiya tanlovi, EPS/Rbar sifati yoki mavsumiy kalibrlash o‘rnini bosa olmaydi. Shu sababli kompozitni hozircha Farg‘ona vodiysining bevosita yillik temperaturasi deb talqin qilish mumkin emas. Har bir saytning geografik va balandlik reprezentativligi ham alohida baholanishi lozim.

## 5. GloFAS gidrologik ma’lumotlari

Axsikent–Sirdaryo va Qanqa–Ohangaron nomli ikki JSON qatorida:
- vaqt qamrovi: 1984-01-01 — 2024-12-31;
- 14 976 kunlik vaqt nuqtasi;
- 10 227 ta river_discharge qiymati mavjud;
- birinchi mavjud qiymat 1997-01-01 dan boshlanadi.

Bu ma’lumotlar model mahsuloti sifatida qaralishi kerak; ularni mahalliy gidropostning bevosita o‘lchovi deb ko‘rsatish mumkin emas. Mahsulot versiyasi, upstream URL, koordinata/oqim tarmog‘i mosligi, birliklar va noaniqlik metama’lumotlari to‘liq provenance bilan qayd etilishi zarur.

## 6. Boshqa proksilar va forcing

- Guliya muz yadrosi δ18O qatori dekadal o‘rtacha sifatida qayd etilgan; u yillik temperatura qatori emas.
- Solar TSI ma’lumoti 22 yillik o‘rtachalar va PMOD 1986 minimumiga nisbatan anomaliyani ifodalaydi; uni mutlaq irradiatsiya yoki yillik mahalliy iqlim kuzatuvi sifatida ishlatib bo‘lmaydi.
- Eski volcanic forcing jadvalining birlamchi manbasi, birliklari va kalibrlashi tasdiqlanmagan. Oldingi xavfsizlik qoidalariga muvofiq, u tasdiqlanmaguncha production hisoblarida bloklangan holatda qolishi kerak.
- SoilGrids/modeldan olingan zamonaviy tuproq qiymatlari qadimgi tuproq kuzatuvi bilan tenglashtirilmasligi kerak.

## 7. Arxeologik saytlar reyestri

data/master_220_sites.json da 220 sayt bor. Auditda barcha 220 yozuv uchun region, period_start_ce, period_end_ce va geo_unit maydonlari bo‘sh ekanligi aniqlangan. Quyidagi besh nom ikki martadan uchraydi:

- Devatepa
- Jiydamozortepa
- Mozortepa
- Nomsiztepa
- Zargʻaldaqtepa

Bir xil nom saytlarning bir xil obyekt ekanini isbotlamaydi. Ularni avtomatik birlashtirish mumkin emas; barqaror site_id, koordinata, qazishma konteksti va nashr manbasi bo‘yicha tekshirish talab qilinadi.

Axsikent va Qanqa arxeobotanik qoldiqlari inson tanlovi, xo‘jalik faoliyati, saqlanish va arxeologik kontekst omillaridan ajratilmaguncha to‘g‘ridan-to‘g‘ri temperatura/yog‘in proksisi sifatida ishlatilmaydi.

## 8. Ushbu bosqichda kiritilgan texnik himoyalar

- scripts/audit_phase1_data.py: data/ ichidagi har bir faylni o‘qib, hajm, SHA-256, format, parse holati, qatorlar, takrorlar, JSON massivlarining xilma-xilligi, vaqt qadami va provenance sidecar mavjudligini inventarizatsiya qiladi.
- tests/test_phase1_data_audit.py: bo‘sh CSV, buzilgan JSON, past xilma-xillikli qator, oylik vaqt o‘qi, metadata ajratish, SHA-256 va read-only xatti-harakat uchun testlar.
- CI: to‘liq inventarizatsiya JSON/Markdown hisobotini yaratadi va phase1-data-audit artifact sifatida saqlaydi.
- Hech bir manba fayli, natija fayli yoki kesh o‘zgartirilmaydi/o‘chirilmaydi.
- Avtomatik skript hech qachon ilmiy VERIFIED maqomini bermaydi.

## 9. Qolgan ilmiy cheklovlar

1. δ18O va δ13C xronologik noaniqliklarini to‘liq va noyob bog‘lash.
2. Daraxt halqalari xom ma’lumotlarini saytga xos standart dendroxronologik usul bilan qayta ko‘rib chiqish.
3. ERA5 keshlarining manbasi, haqiqiy vaqt aniqligi, birliklari va provenance sidecar’larini tiklash.
4. GloFAS upstream mahsulot versiyasi va gidrologik mosligini tasdiqlash.
5. Arxeologik saytlar identifikatori, xronologiyasi va koordinatalarini to‘ldirish.
6. Har bir proksi uchun zamonaviy instrumental kalibrlash va mustaqil back-test.

**Yakuniy xulosa:** 1-bosqichning inventarizatsiya va avtomatlashtirilgan tekshiruv mexanizmi joriy qilinadi. Bu ma’lumotlar bazasidagi xavflarni aniqlaydi va ularni takroran audit qilish imkonini beradi, ammo UzPaC paleoiqlim rekonstruksiyasining mustaqil ilmiy validatsiyasi o‘rnini bosmaydi.
