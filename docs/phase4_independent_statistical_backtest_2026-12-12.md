# UzPaC — 4-bosqich: mustaqil statistik back-test

**Bosqich:** reproducible independent statistical back-test  
**Tajriba davrlari:** kalibrlash uchun 1959–1980; asosiy mustaqil holdout uchun 1981–2005  
**Ilmiy maqom:** statistik sinov protokoli va diagnostikasi; ilmiy tasdiqlangan model soni avtomatik ravishda oshirilmaydi.

## 1. Maqsad

4-bosqichda modelning o‘ziga tanish bo‘lmagan davr, sayt yoki proksi sharoitida ishlash qobiliyati alohida tekshiriladi. Tasodifiy train/test ajratish ishlatilmaydi. Sinovlar Phase-3 tajribasining yangi CI artefaktlaridan olinadi; manba proksi qatorlari va mavjud natijalar qayta yozilmaydi.

## 2. Sinov protokollari

### 2.1 Chronological blocked validation

- Yillar tartiblangan holda saqlanadi.
- Expanding-window kalibrlash: faqat test blokidan oldingi yillar.
- Test bloklari ketma-ket 5 yillik davrlar.
- Train va test orasida kamida bir yillik embargo.
- Har bir fold uchun RMSE, MAE, bias, correlation va CE qayd etiladi.
- Yetarli train/test juftligi bo‘lmasa, INSUFFICIENT_OVERLAP qaytariladi.

### 2.2 Multi-cross-validation

- 5 yillik va 10 yillik ketma-ket test bloklari bilan alohida expanding-window ssenariylari takrorlanadi.
- Har bir ssenariy fold natijalari va birlashtirilgan out-of-sample metrikalarini saqlaydi.
- Tasodifiy aralashtirish yoki kelajak ma’lumotini train ichiga kiritish yo‘q.

### 2.3 Leave-one-site-out (LOSO)

- Raw-RWL va PAGES2k tarmoqlarida bir saytning barcha proxy qiymatlari kalibrlash fitidan chiqariladi.
- Har bir proksi oilasi ichida model qolgan saytlarning 1959–1980 yillardagi proxy–target juftliklarida o‘qitiladi.
- Faqat chiqarib qoldirilgan saytning 1981–2005 yillardagi qiymatlari baholanadi.
- Bu test fazoviy transferni tekshiradi; regional ERA5 targetlari mahalliy stansiya kuzatuvi deb talqin qilinmaydi.

### 2.4 Leave-one-proxy-out (LOPO)

- PAGES2k proksi yozuvi faqat aynan bir xil ERA5 grid nuqtasida kamida bitta boshqa mustaqil proksi yozuvi bo‘lsa chiqarib qoldiriladi.
- Boshqa grid nuqtasidagi qatorlar soxta takroriy proksi sifatida birlashtirilmaydi.
- Bunday guruh topilmasa, NOT_ESTIMABLE qaytariladi va sabab hisobotga yoziladi.

### 2.5 Autocorrelation-aware significance

- Asosiy 1981–2005 holdout juftliklarida Ebisuzaki Fourier phase-randomized surrogate testi bajariladi.
- Surrogate qatorlar har bir seriyaning periodogram/spektral quvvatini saqlab, o‘zaro faza mosligini tasodifiylashtiradi.
- Har bir model uchun 999 takror, deterministik seed va ikki tomonlama empirik p-qiymat qayd etiladi.
- Bir nechta model sinovi uchun Benjamini–Hochberg FDR tuzatishi qo‘llanadi.
- AR(1) asosidagi effective sample size faqat diagnostik qo‘shimcha ko‘rsatkich; u surrogate test o‘rnini bosmaydi.

## 3. Back-testga kiritilmagan proksi oilalari

Quyidagi oilalar uchun statistik natija uydirilmaydi; hisobotda ular NOT_ESTIMABLE sifatida va sababi bilan qayd etiladi:

- Speleotema δ18O/δ13C: repository namunalariga aniq mos keladigan zamonaviy g‘or suvi, yog‘in izotopi va karbonat monitoring qatori tasdiqlanmagan.
- Axsikent/Qanqa arxeobotanik qoldiqlari: ular yillik instrumental iqlim qatori emas; kontekst, mutlaq sana va proksi hosil bo‘lish jarayoni bo‘yicha dalillar yetarli emas.
- Legacy Axsikent/Qanqa ERA5 CSV: koordinata, grid, aniq so‘rov va agregatsiya provenance’i to‘liq emas.

## 3. Natija fayllari

CI artefakti phase4-independent-backtest quyidagilarni o‘z ichiga oladi:

- phase4_independent_backtest.json — har bir proksi/model uchun to‘liq foldlar, metrikalar, surrogate p-qiymatlar, FDR, LOSO va LOPO natijalari, manba fayllar SHA-256 manifesti.
- phase4_backtest_summary.csv — model/proksi bo‘yicha qisqa natijalar.

## 4. Ilmiy talqin va chegaralar

- Back-test muvaffaqiyati faqat tekshirilgan instrumental/reanalysis overlap davriga tegishli.
- ERA5 va ERA5-Land grid reanalysis bo‘lib, stansiya kuzatuvining o‘rnini bosmaydi.
- PAGES2k trsgi standartlashtirish jarayoni nashr etilgan manbadan meros bo‘lib qoladi; bu raw proxy preprocessing uchun ko‘r-ko‘rona sinov emas.
- LOPO faqat aynan bir xil grid nuqtasida mustaqil takroriy proksilar bo‘lganda baholanadi.
- 1959–2005 kabi qisqa instrumental qamrov ming yillik transfer funksiyasini tasdiqlamaydi.
- P-qiymat, yuqori korrelyatsiya yoki CI muvaffaqiyati ilmiy tasdiq hisoblanmaydi.
- scientifically_validated_model_count = 0 saqlanadi; model production rekonstruksiyasiga avtomatik ko‘tarilmaydi.

## 5. Manbaviy metodologiya

- Paleoclimate reconstruction review: calibration/verification davrlarini ajratish, CVRE, RE va CE kabi tashqi tekshiruv metrikalarining farqi.
- Persistence matters (Dendrochronologia, 2012), DOI: https://doi.org/10.1016/j.dendro.2011.08.003 — avtokorrelyatsiyalangan proxy va iqlim qatorlari uchun Ebisuzaki/Burg surrogate yondashuvlari.
- Correlation-based interpretations of paleoclimate data (EPSL, 2017), DOI: https://doi.org/10.1016/j.epsl.2016.11.048 — serial correlation, age uncertainty va false discovery rate xavflari.
- Multiproxy paleoclimate reconstruction methodology: non-i.i.d. residuallar sababli contiguous temporal blocks ishlatish zarurati.

## 6. Preservation

- Source proxy values o‘zgartirilmaydi.
- Phase-3 mavjud natijalari ustidan yozilmaydi.
- Synthetic observations yaratilmaydi.
- Eksperimental back-test artefaktlari alohida saqlanadi.
- Render deployment ushbu bosqichga kirmaydi.
