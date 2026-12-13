# UzPaC Case 14–16 — birlashtirilgan ilmiy validatsiya

**Maqsad:** Phase 3 instrumental kalibrlash, Phase 4 mustaqil back-test, Phase 6 xronologik noaniqlik va Phase 7 pseudoproxy tajribalarining CI artefaktlaridagi natijalarini yagona, takrorlanuvchi release-gate hisobotiga birlashtirish.

**Audit turi:** read-only CI artifact integration. Bu bosqich yangi kalibrlash modeli fit qilmaydi, manba qatorlarini o‘zgartirmaydi va ilmiy maqomni avtomatik oshirmaydi.

## Case 14 — instrumental kalibrlash
- Raw-RWL va PAGES2k v2.0.0 trsgi natijalari alohida hisoblanadi; ular bitta proksi oilasiga qo‘shilmaydi.
- Kalibrlash va xronologik holdout davrlari CI natijalaridan olinadi.
- NO_HOLDOUT_SKILL, INSUFFICIENT_OVERLAP, PROVISIONAL_HOLDOUT_SKILL va WEAK_HOLDOUT_SIGNAL_NOT_ROBUST holatlari o‘z holicha saqlanadi.
- Holdout skill faqat mavjud overlap davri uchun eksperimental dalil; ming yillik transfer funksiyasini tasdiqlamaydi.
- ERA5/ERA5-Land gridded reanalysis bo‘lib, stansiya kuzatuvi emas.

## Case 15 — mustaqil validatsiya va baseline
- Phase 4 model hisobotlari, chronological folds, LOSO va LOPO natijalari sanaladi.
- Climatology baseline bilan musbat/manfiy fold skill alohida ko‘rsatiladi; ularni bitta “model muvaffaqiyati” balliga aylantirmaymiz.
- LOPO faqat aynan bir xil ERA5 grid nuqtasidagi mustaqil proksi guruhlari doirasida talqin qilinadi.
- Speleotema izotoplari, Axsikent/Qanqa arxeobotanik dalillari va provenance’i yetarli bo‘lmagan legacy ERA5 CSV’lari NOT_ESTIMABLE bo‘lib qoladi.

## Case 16 — xronologik noaniqlik, PPE va tashqi taqqoslash
- Phase 6 hisobotidagi mavjud marginal 2σ interval qamrovi aynan ko‘rsatiladi; bu coherent age-depth posterior emas.
- Bayesian hierarchical model readiness statusi va bloklovchi sabablar ko‘rsatiladi.
- Phase 7 PPE faqat SYNTHETIC/MODELLED sinovdir. 90% interval empirical coverage’i nominal 90% ga yetmasa, interval total uncertainty sifatida qabul qilinmaydi.
- Mustaqil rekonstruksiyalar bilan sonli taqqoslash target o‘zgaruvchisi, birlik, mavsum, davr va geografiya bir xil bo‘lganda mumkin. Joriy artefaktlarda bunday real UzPaC rekonstruksiyasi yo‘q; natija NOT_NUMERICALLY_ASSESSED.

## Release qarori
Hisobot ilmiy tasdiqlangan model soni, Bayesian readiness, PPE interval coverage va baholashdan chiqarilgan proksi oilalarini yagona gate’ga yig‘adi. Bloklovchi dalil mavjud bo‘lsa scientific_release_status = BLOCKED.

## Takrorlanuvchanlik
CI integratorga quyidagi artefaktlarni beradi:
- Phase 3: calibration_results.json, pages2k_calibration_results.json
- Phase 4: phase4_independent_backtest.json
- Phase 6: phase6-chronology-uncertainty.json
- Phase 7: phase7_ppe_suite.json

Natija JSON, Markdown va SHA-256 manifest ko‘rinishida saqlanadi. Kirish artefaktlari yetishmasa, skript xato bilan to‘xtaydi; ma’lumot uydirmaydi.

**Muhim:** CI va dasturiy testlarning muvaffaqiyati paleoiqlim rekonstruksiyasining ilmiy tasdiqlanishi emas. Manba ma’lumotlari, mavjud natijalar va legacy koeffitsiyentlar o‘zgartirilmaydi.
