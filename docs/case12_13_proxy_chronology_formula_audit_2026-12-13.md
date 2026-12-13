# Case 12–13 — Proksi, xronologiya va formulalar auditi

**Asosiy branch:** `main`  
**Audit turi:** read-only, registry-driven  
**Maqom:** dasturiy inventarizatsiya va ilmiy xavf auditi; mustaqil ilmiy validatsiya emas.

## 1. Case 12 — proksi va xronologiya

### Speleotema δ¹⁸O

Phase 1 auditida to‘rtta tozalangan qator bo‘yicha jami 6 443/6 443 qiymat NOAA manba qiymatlariga mos kelgani qayd etilgan. Biroq 2σ yosh noaniqligi faqat 85 ta kuzatuvga noyob tarzda bog‘langan. KS06A va KS08 yoshi cal ka BP, TON1 va TON2 yoshi cal yr BP; BP referens yili 1950. Ka → yil konversiyasi faqat tegishli birlik bilan qo‘llanishi kerak.

**Maqom: PARTIALLY_VERIFIED.** Manba qiymatlari mosligi qayd etilgan, ammo to‘liq age-depth posterior yoki barcha qatorlarga noyob bog‘langan noaniqlik yo‘q. NOAA qiymatlari bilan moslik kalibrlash yoki iqlimiy talqinni tasdiqlamaydi.

### Speleotema δ¹³C

Phase 1 auditida 6 443/6 443 qiymat NOAA bilan mos kelgani, 84 ta noaniqlik yozuvi noyob bog‘langani qayd etilgan. δ¹³C o‘simlik qoplami, tuproq uglerodi, gidrologiya, suv stressi, g‘or jarayonlari va diagenetik ta’sirlarni aks ettirishi mumkin.

**Maqom: PARTIALLY_VERIFIED.** Bu bevosita temperatura yoki yog‘ingarchilik o‘lchovi emas; alohida proxy-system modeli va kalibrlash talab qilinadi.

### Daraxt halqalari

`data/kyrg_treering_master.csv` uchun Phase 1 inventarida 1 313 yillik qator (694–2006 CE), 326 yilda bitta sayt qatori, olti manbada bir xil koordinata va to‘rtta sayt yozuvida balandlik yo‘qligi qayd etilgan. Mavjud Z-score/oddiy o‘rtacha kompozit standart dendroxronologik detrending, crossdating, EPS/Rbar yoki mavsumiy kalibrlashning o‘rnini bosmaydi.

**Maqom: NOT_VERIFIED.** Raw RWL va PAGES2k trsgi tajribalari alohida manba oilalari; ularni birlashtirmaslik kerak. CI’dagi oldingi kalibrlash/back-test tajribalari exploratory maqomida qoladi.

### Muz yadrosi va solar forcing

- Guliya δ¹⁸O: NOAA parseri bor, ammo qator dekadal o‘rtacha; yosh oralig‘i konvensiyasi va proxy talqini alohida tekshirilishi kerak. **PARTIALLY_VERIFIED**.
- Solar TSI: nomlangan TSI ustuni va cal yr BP parseri qayd etilgan; qiymat PMOD 1986 minimumiga nisbatan anomaliya va 22 yillik o‘rtacha. Uni mutlaq irradiatsiya yoki yillik mahalliy iqlim deb talqin qilib bo‘lmaydi. **PARTIALLY_VERIFIED**.

### ERA5 va instrumental qatorlar

Legacy ERA5 fayllari kuzatuv stansiyasi ma’lumoti emas. Phase 1 auditida ayrim `daily` deb nomlangan fayllar oylik sanalardan iborat, ko‘p yillik CSV fayllar esa bo‘sh yoki provenance sidecar’siz ekani qayd etilgan. Axsikent/Qanqa 1950–2025 yillik CSV’larida koordinata, mahsulot versiyasi va extraction parametrlari yo‘q.

**Maqom: NOT_VERIFIED; kalibrlashga yaroqsiz.** Asl fayllar o‘zgartirilmaydi. Yangi, tekshiriladigan reanalysis seriyasi zarur bo‘lsa, alohida nom va manifest bilan yaratilishi kerak.

## 2. Case 13 — formula va fizik asos

Mavjud `data/formula_registry.json` 48 formula/metod oilasini inventarizatsiya qiladi. Ushbu Case 12–13 audit ularning statusini o‘zgartirmaydi va koeffitsientlarni almashtirmaydi. Muhim xavflar:

| Formula/metod | Audit xulosasi |
|---|---|
| δ¹⁸O → temperatura | 0.75–0.80, 0.78 yoki 1.45 °C/‰ koeffitsientlari uchun archive- va season-specific kalibrlash yo‘q; ilmiy rekonstruksiya bloklangan. |
| δ¹⁸O → yog‘in | −32 × (P_baseline/594.1), −24/−34 kabi mm yr⁻¹ ‰⁻¹ koeffitsientlar uchun mos miqdor/season kalibrlashi yo‘q. |
| `lake_p` | Kesang δ¹⁸O, Ton δ¹⁸O va Kesang δ¹³C aralashmasi haqiqiy ko‘l arxivi emas; `INVALID_PROXY_CONSTRUCTION`. |
| Masofa asosidagi proxy vazni | (d^{-1.5}) va 0.65 ko‘paytuvchi proxy skill, mavsumiylik yoki arxiv fizikasi bilan asoslanmagan. |
| Markazlash/binning | BP konvensiyasi va ka/yr birliklari qat’iy saqlanishi kerak; fayl bo‘yicha markazlash mutlaq darajani yo‘qotadi, yosh noaniqligini oddiy bin o‘rtachasi saqlamaydi. |
| Interpolatsiya | Algebra faqat tartiblangan, diapazon ichidagi tayanchlar uchun to‘g‘ri; maksimal gap va noaniqlik modeli yo‘q bo‘lsa, ilmiy rekonstruksiya emas. |
| Daraxt halqasi Z-score | Butun qator bo‘yicha standartlash kelajak ma’lumotini ishlatishi va past chastotali signalni yo‘qotishi mumkin; EPS/replication/detrending talab qilinadi. |
| Daraxt halqasi T/P koeffitsientlari | Sayt/tur/mavsumga xos kalibrlash yo‘q; markaziy oyna kelajak halqalarini qo‘shishi mumkin. |
| Mavsumiy koeffitsientlar | Aralash birlikli predictor’lar va kalibrlanmagan fixed koeffitsientlar bilan mavsumiy temperatura chiqarish bloklangan. |
| Volcanic/solar forcing | Forcing o‘zi mahalliy temperatura emas; birlik, provenance va forcing-response modeli zarur. |
| Gidrologik discharge | Q = Q_baseline × (P/P_baseline) × (1+0.03×Guliya anomaly) catchment water-balance/routing modeli emas; musbat floor oqimni sun’iy yaratishi mumkin. |
| Yog‘in + discharge | mm va m³/s ni catchment maydoni va vaqt integratsiyasisiz qo‘shish o‘lcham jihatdan noto‘g‘ri. |
| ET0 / aridity | (P/ET0) bir xil davr va chuqurlik birliklarida o‘lchamsiz; temperatura-multiplier FAO-56 Penman–Monteith o‘rnini bosmaydi. |
| Agro suitability | Arbitrary indeks hosildorlik (massa/maydon) yoki tasdiqlangan crop model emas. |

To‘liq formula ro‘yxati va manba statuslari `data/formula_registry.json` da saqlanadi. Audit generator ularni o‘qiydi va hisobotga aynan kiritadi.

## 3. Xronologiya va birliklar bo‘yicha qat’iy qoidalar

1. `cal ka BP` → yil BP konversiyasi 1 000; `cal yr BP` → 1. BP referensi 1950 bo‘lishi kerak.
2. Yosh noaniqligi mavjud bo‘lmasa, u null/unknown bo‘lib qoladi; o‘rtacha yoki interpolatsiya bilan to‘ldirilmaydi.
3. Dublikat yosh/izotop mosliklari avtomatik ravishda bitta source depth deb olinmaydi.
4. Dekadal/22-yillik qator yillik qatorga aylantirilmaydi, agar alohida agregatsiya modeli va noaniqlik bo‘lmasa.
5. Reanalysis/modelled ma’lumotlar stansiya kuzatuvi deb ko‘rsatilmaydi.
6. Source match, parser muvaffaqiyati va SHA-256 ilmiy kalibrlash yoki validatsiya sertifikati emas.

## 4. Natija va chegaralar

- Case 12 statuslari: `VERIFIED`, `PARTIALLY_VERIFIED`, `NOT_VERIFIED`, `REJECTED`. Avtomatik skript hech qachon `VERIFIED` bermaydi.
- Case 13 formula statuslari mavjud formula registry’dan o‘qiladi; ularni ilmiy tasdiq sifatida o‘zgartirmaydi.
- Kalibrlash registry’sida ilmiy tasdiqlangan model soni 0 deb qayd etilgan.
- CI testlari audit mexanizmini tekshiradi, paleoiqlim rekonstruksiyasining to‘g‘riligini emas.
- Bu ish ma’lumotlarni o‘chirmaydi, qayta yozmaydi yoki yangi proxy qiymatlari yaratmaydi.

## 5. Takrorlanuvchanlik

`scripts/audit_case12_13_proxy_chronology_formulas.py` registry’larni read-only o‘qib JSON/Markdown audit va SHA-256 manifest yaratadi. CI artefakti har bir run uchun saqlanadi. Kirish fayllarining hash’i audit hisobotida qayd etiladi.
