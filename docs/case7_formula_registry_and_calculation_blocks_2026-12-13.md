# UzPaC Case 7 — formula registry va hisoblash bloklari yopilish auditi

**Sana:** 2026-12-13  
**Repository:** `assafnurbek-sketch/uzpaleoclim`  
**Branch:** `case7/formula-registry-audit-2026-12-13`  
**Base:** `main`  
**Maqom:** dasturiy inventar, registry yaxlitligi va legacy hisoblash kirish nuqtalarining fail-closed himoyasi bo‘yicha Case 7 yopildi; paleoiqlim formulalari ilmiy jihatdan tasdiqlanmadi.

## 1. Yakuniy hisob

- `data/formula_registry.json` ichida **48 ta** yozuv mavjud.
- Formula IDlarining barchasi noyob: **48/48**.
- Inventar 36 ta Phase-2 formula/metod oilasi, 8 ta Phase-3/Phase-4 metod kengaytmasi va 4 ta keyingi kengaytmadan iborat.
- Registryda formulalarga tegishli **39 ta noyob kod yo‘li** ko‘rsatilgan; auditda ularning repositoryda mavjudligi tekshirildi.
- **Ilmiy tasdiqlangan formula/model: 0.** Hech bir status yoki koeffitsient ushbu Case 7 doirasida ko‘tarilmadi yoki almashtirilmadi.
- Har bir formula uchun `case2_requirements` va mustaqil ko‘rib chiqish gate'i saqlanadi.

## 2. Tuzatilgan nomuvofiqlik

Registry `formula_count=48` va `formulas.length=48` bo‘lsa-da, `policy.formula_inventory_note` eski 36+8=44 hisobini ko‘rsatgan. Izoh va strukturaviy hisob 36+8+4=48 ko‘rinishiga tuzatildi; uchala son alohida maydonda saqlanadi.

Endi `scripts/validate_formula_registry.py`:
1. JSON va schema versiyasini;
2. `formula_count` va ro‘yxat uzunligini;
3. takroriy IDlarni;
4. hisoblash rejimlari va ruxsatlarni;
5. har bir formula uchun dalil talablari va gate holatini;
6. Phase-2, Phase-3/Phase-4 va keyingi kengaytmalar yig‘indisini;
7. tavsifiy inventar izohidagi jami sonni

tekshiradi. Tavsifiy izoh bilan haqiqiy ro‘yxat soni farq qilsa, validator xatolik qaytaradi.

## 3. Hisoblash bloklari va runtime gate

Registry `policy.guarded_entrypoints` ro‘yxatida 27 ta legacy hisoblash kirish nuqtasi qayd etilgan. Ular funksiya boshida yoki modul bajarilishida `require_scientific_formula_use` orqali tekshiriladi. Yangi AST regression testi ushbu ro‘yxatdagi har bir kirish nuqtasini tekshiradi; keyinchalik ro‘yxatga gate qo‘yilmagan yangi entrypoint kiritilsa, test yiqiladi.

Asosiy paleoiqlim oqimlari:
- `paleo_master_cli.run_master_analysis`
- `multi_proxy_paleo_engine.run_multiproxy`
- `seasonal_paleo.run_seasonal_paleo`
- `ml_paleo_ensemble.run_ml_reconstruction`
- `paleo_query.run_query`
- `paleo_agro_system.run_agro_paleo`
- `paleo_feels_like_system.run_feels_like_query`
- `site_paleo_analyzer` va `reconstruct_historical_era` modul bajarilishi

Shuningdek 220 sayt kalibrlash, GHG/SSP, agro-GHG, tree-ring integratsiyasi va tarixiy forecast/dashboard yo‘llari registryda qayd etilgan gate'lar bilan himoyalangan. `compare_sites.run_multi_site_comparison` alohida formula hisoblamaydi; u gate qo‘yilgan ML va seasonal entrypointlarni chaqiradi.

Bu himoya mavjud legacy hisoblarni avtomatik ravishda to‘g‘ri qilmaydi. U faqat ilmiy tasdiqlanmagan hisoblashlarni ilmiy rekonstruksiya sifatida chiqarishni to‘xtatadi.

## 4. Ilmiy va metodologik qarorlar

| Formula/metod oilasi | Qaror |
|---|---|
| Speleotema δ¹⁸O → harorat/yog‘in | Archive- va season-specific kalibrlashsiz bloklangan |
| Sun’iy `lake_p` aralashmasi | Noto‘g‘ri proxy konstruktsiyasi; ilmiy foydalanish bloklangan |
| Masofaga asoslangan proxy vaznlari | Proxy skill yoki fizik transfer o‘rnini bosa olmaydi |
| Daraxt halqalari | Xronologiya, crossdating, detrending, replication va lokal kalibrlash talab qilinadi |
| Gidrologik discharge + yog‘in | O‘lchov birliklari moslashtirilmaguncha bloklangan |
| Tuproq boniteti | Mahalliy profil bilan validatsiyasiz evristik ko‘rsatkich |
| GHG/SSP | Emissiya → konsentratsiya → forcing → harorat zanjiri to‘liq fizik model bilan tasdiqlanmagan |
| Statistik metrikalar | Hisoblash arifmetikasi to‘g‘ri bo‘lishi mumkin, ammo holdout/proxy validity alohida isbotlanadi |
| Synthetic demo | Faqat test/namoyish; ilmiy ma’lumot emas |

Execution policy bo‘yicha 48 yozuv taqsimoti:
- 13 — `BLOCK_FROM_SCIENTIFIC_CLAIMS`
- 7 — `RESTRICTED`
- 7 — `EXPLORATORY_ONLY`
- 11 — `ALLOWED_FOR_VALIDATION_ONLY`
- 2 — `BLOCK_AS_VALIDATION_EVIDENCE`
- 2 — `BLOCK_AS_PHYSICAL_PROJECTION`
- 2 — `BLOCK_AS_SCIENTIFIC_FORECAST`
- 1 — `BLOCK_AS_SITE_CALIBRATION`
- 1 — `ALLOWED_FOR_BASELINE_ONLY`
- 1 — `RETROSPECTIVE_ONLY_IF_LABELLED`
- 1 — `NEVER_SCIENTIFIC_INPUT`

Bu ruxsatlar formula yoki modelning ilmiy tasdiqlanishini anglatmaydi. Hatto `ALLOWED_FOR_VALIDATION_ONLY` yozuvlari ham faqat validatsiya vazifalarida ishlatilishi mumkin.

## 5. Test va qabul mezonlari

Ushbu PR quyidagi dasturiy regressiyalarni qo‘shadi:
- inventar soni va formula ro‘yxati uzunligi mosligi;
- izohdagi jami son haqiqiy 48 yozuvga mosligi;
- 48 ta noyob formula ID;
- har bir formula uchun ochiq dalil talablari;
- ilmiy tasdiqlangan deb noto‘g‘ri belgilangan formula yo‘qligi;
- registryda ko‘rsatilgan 27 ta legacy calculation entrypoint uchun AST orqali fail-closed gate mavjudligi.

CI natijasi merge oldidan tekshiriladi. Testlarning muvaffaqiyati faqat dasturiy va registry yaxlitligini ko‘rsatadi; ilmiy validatsiya o‘rnini bosmaydi.

## 6. Case 7 chegarasi va keyingi ishlar

Case 7 formulalar reyestri, kod yo‘llari va hisoblash bloklarining boshqaruvini tartibga soladi. Quyidagilar alohida ilmiy/data-development ish paketlari bo‘lib qoladi:
- 220 yodgorlikning manbali xronologik va hududiy metadata to‘ldirilishi;
- vohalar reyestri va GIS chegaralarini dalillar bilan tasdiqlash;
- speleotema/tree-ring arxivlari uchun to‘liq chronology va monitoring ma’lumotlari;
- Guliya, solar va volcanic manbalarining parser/provenance auditi;
- ERA5-Landni qayta olish va grid-cell provenance;
- proxy-specific calibration, mustaqil holdout va ML;
- yodgorlik/voha taqqoslashlarini faqat ilmiy qabul mezonlaridan keyin qayta ishga tushirish.

**Yakuniy qaror:** Case 7 dasturiy registry va legacy calculation gate boshqaruvi bo‘yicha yopilishi mumkin. Ilmiy rekonstruksiya yoki harorat/yog‘in natijalari tasdiqlangan deb e’lon qilinmaydi.