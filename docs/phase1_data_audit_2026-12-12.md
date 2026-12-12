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

Git tree bo‘yicha data/ ichida 750 ta fayl (jami 223 169 170 bayt) mavjud. CI auditida barcha 750 fayl parse qilindi; 0 ta parse xatosi va 449 ta NOT_VERIFIED fayl aniqlandi (219 ta header-only CSV + 230 ta oylik qatorni daily deb nomlagan legacy JSON). 721 ta CSV/JSON faylda mos provenance sidecar topilmadi:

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
| era5_safe_daily_*.json | 215 | Barcha 215 faylda 912 ta oylik sana va 4 noyob sonli qiymat; kunlik emas |
| era5_local_master_*.json | 3 | Barcha 3 faylda 912 oylik sana va 4 noyob sonli qiymat |
| era5_local_seasonal_*.json | 12 | Barcha 12 faylda daily.time ichida 360 oylik sana (1951–1980), 4 noyob qiymat |
| era5_seasonal_*.json | 17 | Mavsumiy qatorlar; manba/provenance tekshiruvi zarur |
| data/treerings/*.txt | 14 | NOAA daraxt halqasi xom manbalari |

era5_master_*.csv fayllarining 219 tasi ma’lumot qatoriga ega emas. Ular kalibrlash, trening yoki validatsiyaga kiritilmasligi kerak. Fayllar saqlanadi.

CI auditida era5_safe_daily nomli barcha 215 fayl tekshirildi: har birida 912 ta sana 1950-01-15 dan 2025-12-15 gacha, har oyning 15-kuni; median qadam 31 kun. Har birida temperature, apparent temperature, precipitation va ET0 massivlari 912 qiymatli, ammo atigi 4 noyob sonli qiymatga ega. Demak, ushbu 215 fayl kunlik emas va o‘zgaruvchan yillik/kunlik instrumental qator sifatida kalibrlash yoki treningga kiritilmasligi kerak.

era5_local_master guruhidagi barcha 3 faylda 912 ta oylik sana va har bir sonli iqlim massivida atigi 4 noyob qiymat mavjud. era5_local_seasonal guruhidagi barcha 12 faylda esa daily.time ichida 360 ta sana 1951–1980 oralig‘ida, median qadam 31 kun va sonli massivlarda 4 noyob qiymat mavjud. Ularning nomi yoki ichki daily kaliti haqiqiy kunlik kuzatuv ekanini anglatmaydi; bu 15-kundagi oylik qiymatlar bo‘lib, yillararo mustaqil kalibrlash uchun yetarli ma’lumot emas.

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

Bu audit manba mosligini tekshiradi, δ18O ning bevosita harorat yoki yog‘ingarchilikka aylantirilishini tasdiqlamaydi.

δ13C uchun ham alohida NOAA source-preserving audit qo‘shildi. To‘rtta datasetdagi 6 443/6 443 qiymat NOAA bilan aniq mos keldi. Xronologik noaniqlik faqat 84/6 443 kuzatuvga noyob bog‘landi. TON1 da 4 ta noaniq source match, 29 ta yaroqsiz NOAA qatori va 22 ta takrorlangan tozalangan yosh; TON2 da 22 ta yaroqsiz NOAA qatori va 9 ta takrorlangan yosh aniqlandi. δ13C ham o‘simlik qoplami, tuproq uglerodi, gidrologiya, suv stressi, g‘or jarayonlari va diagenetik ta’sirlarni aks ettirishi mumkin; uni mustaqil kalibrlashsiz to‘g‘ridan-to‘g‘ri temperatura yoki yog‘ingarchilikka aylantirmaymiz.

## 4. Daraxt halqalari

data/treerings/ ichida 14 ta NOAA xom manba fayli mavjud. Metama’lumotlarda quyidagi nashr DOI’lari qayd etilgan:

- Esper va boshq. (2007): [10.1007/s00468-006-0104-0](https://doi.org/10.1007/s00468-006-0104-0)
- Shiyatov va boshq. (2013): [10.1038/ngeo1797](https://doi.org/10.1038/ngeo1797)

Fayllarda Juniperus va Picea schrenkiana kabi turlar ko‘rsatilgan. 4 ta sayt yozuvida balandlik (Elevation_m) ko‘rsatilmagan. Kyrg001–Kyrg005 va Kyrg007 nomli olti manbada koordinatalar bir xil — 40.1667° N, 72.5833° E — ko‘rsatilgan; bu koordinatalarning saytlar kesimida to‘g‘riligi birlamchi nashr/xom metama’lumotlar bilan qayta tekshirilishi kerak.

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

data/master_220_sites.json da 220 sayt bor. Dataset registry 24 yozuvdan iborat; audit davomida uchta hali import qilinmagan nomzod forcing manbasi topilmadi (eVolv2k, NASA GISS SAOD, GloSSAC). ERA5 legacy keshlarining holati registryda NOT_VERIFIED deb belgilandi. Auditda barcha 220 yozuv uchun region, period_start_ce, period_end_ce va geo_unit maydonlari bo‘sh ekanligi aniqlangan. Quyidagi besh nom ikki martadan uchraydi:

- Devatepa
- Jiydamozortepa
- Mozortepa
- Nomsiztepa
- Zargʻaldaqtepa

Bir xil nom saytlarning bir xil obyekt ekanini isbotlamaydi. Ularni avtomatik birlashtirish mumkin emas; barqaror site_id, koordinata, qazishma konteksti va nashr manbasi bo‘yicha tekshirish talab qilinadi.

Axsikent va Qanqa arxeobotanik qoldiqlari inson tanlovi, xo‘jalik faoliyati, saqlanish va arxeologik kontekst omillaridan ajratilmaguncha to‘g‘ridan-to‘g‘ri temperatura/yog‘in proksisi sifatida ishlatilmaydi.

## 8. Ushbu bosqichda kiritilgan texnik himoyalar

- scripts/audit_phase1_data.py: data/ ichidagi har bir faylni o‘qib, hajm, SHA-256, format, parse holati, qatorlar, takrorlar, JSON massivlarining xilma-xilligi, vaqt qadami va provenance sidecar mavjudligini inventarizatsiya qiladi; δ18O va δ13C source audits natijasini birlashtiradi.
- scripts/audit_d13c_sources.py: to‘rtta speleotema δ13C qatorini NOAA birlamchi fayllari bilan mustaqil tekshiradi.
- tests/test_phase1_data_audit.py: bo‘sh CSV, buzilgan JSON, past xilma-xillikli qator, oylik vaqt o‘qi, metadata ajratish, SHA-256 va read-only xatti-harakat uchun testlar.
- CI: to‘liq inventarizatsiya JSON/Markdown hisobotini yaratadi va phase1-data-audit artifact sifatida saqlaydi.
- uzpac/science/temporal_validation.py: kunlik qator faqat ketma-ket bir kunlik sanalar bo‘lsa qabul qilinadi.
- paleo_master_cli.py va seasonal_paleo.py: mavjud daily nomli ERA5 keshlarining vaqt qadami tekshiriladi; oylik yoki uzilgan qator rad etilib, yangidan manbadan olinadi.
- ml_paleo_ensemble.py: yillik ERA5 CSV mavjud bo‘lsa ham, o‘qishdan oldin har safar provenance/SHA-256 tekshiruv darvozasi chaqiriladi.
- data/dataset_registry.json: eski safe_daily, local_seasonal va local_master keshlar NOT_VERIFIED deb belgilandi; asl fayllar saqlandi.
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
