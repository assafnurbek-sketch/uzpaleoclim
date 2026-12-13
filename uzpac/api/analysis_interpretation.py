"""Deterministic, bilingual interpretation of UzPaC evidence inventories.

This module explains what the registered data support. It does not infer
climate values, trends, causal relationships, or scientific validation.
"""
from __future__ import annotations

from typing import Any


def _text(uz: str, en: str) -> dict[str, str]:
    return {"uz": uz, "en": en}


def _count(items: list[dict[str, Any]], field: str, value: str) -> int:
    return sum(1 for item in items if item.get(field) == value)


def _number(value: Any) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value


def build_analysis_interpretation_report(
    analysis: dict[str, Any],
    regional: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a structured Uzbek/English report from API evidence payloads."""
    inventory = analysis.get("data_analysis", {})
    period = inventory.get("requested_period_ce") or {}
    start = period.get("start")
    end = period.get("end")
    if type(start) is not int or type(end) is not int or start > end:
        raise ValueError("A valid selected CE period is required for the report.")

    datasets = [
        item for item in inventory.get("datasets", [])
        if isinstance(item, dict)
    ]
    overlap = _count(datasets, "coverage_for_requested_period", "OVERLAP")
    outside = _count(datasets, "coverage_for_requested_period", "NO_OVERLAP")
    undocumented = _count(datasets, "coverage_for_requested_period", "NOT_DOCUMENTED")

    proxy = analysis.get("speleothem_proxy_evidence", {})
    proxy_rows = int(proxy.get("requested_period_observations") or 0)
    proxy_total = int(proxy.get("total_source_observations") or 0)
    proxy_series = int(proxy.get("total_core_isotope_series") or 0)
    series = []
    for item in proxy.get("series", []):
        if not isinstance(item, dict) or not item.get("selected_observations"):
            continue
        series.append({
            "site_id": item.get("site_id"),
            "core_id": item.get("core_id"),
            "proxy_id": item.get("proxy_id"),
            "measurement_unit": item.get("measurement_unit"),
            "n": int(item.get("selected_observations") or 0),
            "mean": _number(item.get("mean_value")),
            "sd": _number(item.get("population_sd")),
            "minimum": _number(item.get("minimum_value")),
            "maximum": _number(item.get("maximum_value")),
            "selected_period_ce": item.get("selected_period_ce"),
        })
    series.sort(key=lambda item: (
        str(item.get("site_id") or ""),
        str(item.get("core_id") or ""),
        str(item.get("proxy_id") or ""),
    ))

    formula_registry = inventory.get("formula_registry", {})
    calibration = inventory.get("calibration", {})
    ml = analysis.get("ml_readiness", {})
    validation = analysis.get("calibration_validation", {})
    calibrated_models = int(
        validation.get("scientifically_calibrated_models")
        or calibration.get("scientifically_calibrated_models")
        or 0
    )
    validation_label = str(validation.get("scientific_status") or "").upper()
    scientific_status = "VALIDATED" if calibrated_models > 0 and validation_label == "VALIDATED" else "BLOCKED"
    report_status = "EXPLORATORY"

    regional = regional or {}
    regional_counts = regional.get("regional_evidence_period_counts", {})
    regional_matched = int(regional_counts.get("matched") or 0)
    regional_outside = int(regional_counts.get("outside") or 0)
    regional_unresolved = int(regional_counts.get("period_unresolved") or 0)
    comparison_allowed = bool(regional.get("comparison_allowed", False))
    comparison_units = regional.get("comparison_units", [])
    candidate_sites = sum(
        len(unit.get("site_candidates", []))
        for unit in comparison_units if isinstance(unit, dict)
    )
    sources = regional.get("source_catalog", [])
    reviewed_sources = sum(
        1 for item in sources
        if isinstance(item, dict)
        and str(item.get("review_status", "")).upper() in {"VERIFIED", "REVIEWED", "ACCEPTED"}
    )

    metrics = [
        {
            "id": "datasets_total",
            "value": len(datasets),
            "label": _text("Reyestrdagi ma’lumot to‘plamlari", "Registered datasets"),
            "explanation": _text(
                "Bu reyestr yozuvlari soni; barchasi tanlangan davrda ishlatilganini anglatmaydi.",
                "Registry entries; this does not mean every dataset was used in the selected period.",
            ),
        },
        {
            "id": "datasets_overlap",
            "value": overlap,
            "label": _text("Davr bilan qamrovi kesishadiganlar", "Datasets overlapping the period"),
            "explanation": _text(
                "Reyestrda ko‘rsatilgan vaqt oralig‘i tanlangan davr bilan kesishadi; bu to‘liq kuzatuv mavjudligini kafolatlamaydi.",
                "The registered time range overlaps the selected period; this does not guarantee complete observations.",
            ),
        },
        {
            "id": "datasets_outside",
            "value": outside,
            "label": _text("Davrdan tashqaridagi to‘plamlar", "Datasets outside the period"),
            "explanation": _text(
                "Reyestrdagi vaqt oralig‘i tanlangan davr bilan kesishmaydi.",
                "The registered time range does not overlap the selected period.",
            ),
        },
        {
            "id": "datasets_undocumented",
            "value": undocumented,
            "label": _text("Vaqt qamrovi hujjatlashtirilmagan", "Coverage not documented"),
            "explanation": _text(
                "Bu ma’lumot yo‘q degani emas; reyestrda foydalanish mumkin bo‘lgan CE qamrovi ko‘rsatilmagan.",
                "This does not mean data are absent; the registry lacks a usable CE coverage range.",
            ),
        },
        {
            "id": "proxy_rows",
            "value": proxy_rows,
            "label": _text("Tanlangan davrdagi speleotema kuzatuvlari", "Speleothem observations in period"),
            "explanation": _text(
                f"Arxivdagi {proxy_total:,} ta manba kuzatuvidan tanlangan davrga tushgan qatorlar.",
                f"Rows falling within the selected period out of {proxy_total:,} source archive observations.",
            ),
        },
        {
            "id": "proxy_series",
            "value": proxy_series,
            "label": _text("Mustaqil yadro–izotop qatorlari", "Independent core–isotope series"),
            "explanation": _text(
                "Har bir yadro va izotop qatori alohida saqlanadi; ular bitta qatorga qo‘shilmaydi.",
                "Each core and isotope series remains separate; they are not pooled into one series.",
            ),
        },
        {
            "id": "calibrated_models",
            "value": calibrated_models,
            "label": _text("Ilmiy kalibrlangan modellar", "Scientifically calibrated models"),
            "explanation": _text(
                "Proksini harorat yoki yog‘in qiymatiga aylantirish uchun tasdiqlangan transfer-model soni.",
                "Number of validated transfer models for converting proxies into temperature or precipitation.",
            ),
        },
        {
            "id": "regional_matched",
            "value": regional_matched,
            "label": _text("Tanlangan davrga mos hududiy dalillar", "Regional evidence matching the period"),
            "explanation": _text(
                "Faqat mashina o‘qiy oladigan sanasi tanlangan davrga mos manbalar.",
                "Only records with machine-readable dates matching the selected period.",
            ),
        },
        {
            "id": "regional_outside",
            "value": regional_outside,
            "label": _text("Tanlangan davrdan tashqaridagi dalillar", "Evidence outside the selected period"),
            "explanation": _text(
                "Sanasi tanlangan CE oralig‘iga to‘g‘ri kelmaydigan manbalar alohida saqlanadi.",
                "Records dated outside the selected CE interval are kept separate.",
            ),
        },
        {
            "id": "regional_unresolved",
            "value": regional_unresolved,
            "label": _text("Davri aniqlanmagan hududiy dalillar", "Regional evidence with unresolved dates"),
            "explanation": _text(
                "Ushbu manbalar tanlangan davr dalili sifatida hisoblanmaydi.",
                "These records are not counted as evidence for the selected period.",
            ),
        },
    ]

    findings = [
        {
            "id": "period_scope",
            "level": "info",
            "title": _text("Tanlangan davr", "Selected period"),
            "text": _text(
                f"Hisobot {start}–{end} CE oralig‘i uchun tuzildi. Barcha davrga bog‘liq hisoblar shu chegaralar bilan cheklangan.",
                f"This report covers {start}–{end} CE. All period-dependent summaries are scoped to these bounds.",
            ),
        },
        {
            "id": "data_coverage",
            "level": "warning" if undocumented else "info",
            "title": _text("Ma’lumotlar qamrovi", "Data coverage"),
            "text": _text(
                f"{len(datasets)} ta reyestr yozuvidan {overlap} tasi davr bilan kesishadi, {outside} tasi tashqarida, {undocumented} tasining qamrovi hujjatlashtirilmagan. Qamrov kesishishi real kuzatuvlar to‘liqligini isbotlamaydi.",
                f"Of {len(datasets)} registry entries, {overlap} overlap the period, {outside} are outside it, and {undocumented} have undocumented coverage. An overlap does not prove complete observations.",
            ),
        },
        {
            "id": "proxy_scope",
            "level": "info",
            "title": _text("Speleotema proksilari", "Speleothem proxies"),
            "text": _text(
                f"Tanlangan davrda {proxy_rows} ta manba kuzatuvi va {len(series)} ta faol yadro–izotop qatori mavjud. δ¹⁸O va δ¹³C qiymatlari o‘z manba birliklarida tavsiflanadi; ular bevosita °C yoki mm emas.",
                f"The selected period contains {proxy_rows} source observations across {len(series)} active core–isotope series. δ¹⁸O and δ¹³C remain in source units; they are not direct °C or mm values.",
            ),
        },
        {
            "id": "calibration",
            "level": "blocked" if calibrated_models == 0 else "info",
            "title": _text("Kalibrlash holati", "Calibration status"),
            "text": _text(
                "Ilmiy tasdiqlangan transfer-kalibrlash modeli mavjud emas. Shu sababli speleotema qiymatlari mutlaq harorat yoki yog‘ingarchilikka aylantirilmaydi.",
                "No scientifically validated transfer-calibration model is available. Speleothem values are therefore not converted into absolute temperature or precipitation.",
            ) if calibrated_models == 0 else _text(
                f"{calibrated_models} ta ilmiy kalibrlangan model qayd etilgan; ularning aniq qo‘llanish doirasi va validatsiyasi alohida ko‘rsatilishi kerak.",
                f"{calibrated_models} scientifically calibrated models are recorded; their exact scope and validation must be reported separately.",
            ),
        },
        {
            "id": "ml_readiness",
            "level": "blocked" if not ml.get("training_matrix_available") else "info",
            "title": _text("ML tayyorgarligi", "ML readiness"),
            "text": _text(
                "Tekshirilgan to‘liq trening matritsasi mavjud emas. ML natijasi ilmiy rekonstruksiya sifatida berilmaydi.",
                "A verified complete training matrix is unavailable. No ML output is presented as a scientific reconstruction.",
            ) if not ml.get("training_matrix_available") else _text(
                "Trening matritsasi mavjud deb qayd etilgan; model natijasi baribir mustaqil validatsiya bilan tekshirilishi kerak.",
                "A training matrix is recorded as available; model outputs still require independent validation.",
            ),
        },
        {
            "id": "regional_scope",
            "level": "blocked" if not comparison_allowed else "info",
            "title": _text("Hududiy taqqoslash", "Regional comparison"),
            "text": _text(
                f"Tanlangan davrga mos {regional_matched} ta dalil, davrdan tashqari {regional_outside} ta va sanasi aniqlanmagan {regional_unresolved} ta yozuv ajratilgan. Hozircha raqamli iqlim reytingi uchun asos yetarli emas.",
                f"{regional_matched} matching, {regional_outside} out-of-period, and {regional_unresolved} date-unresolved records are separated. Evidence is not yet sufficient for a numerical climate ranking.",
            ) if not comparison_allowed else _text(
                "Hududiy taqqoslash uchun ruxsat qayd etilgan; taqqoslashning aniq ko‘rsatkichlari va manbalari tekshirilishi kerak.",
                "Regional comparison is marked as allowed; the exact metrics and source basis should be reviewed.",
            ),
        },
    ]

    conclusions = [
        {
            "id": "descriptive_result",
            "title": _text("Asosiy xulosa", "Main conclusion"),
            "text": _text(
                f"{start}–{end} CE davri bo‘yicha UzPaC hozircha ma’lumotlar qamrovi va proksi kuzatuvlarini tavsifiy tahlil qiladi. Bu bosqichda qadimgi iqlimning aniq harorat yoki yog‘in qiymati hisoblangan deb aytib bo‘lmaydi.",
                f"For {start}–{end} CE, UzPaC currently provides a descriptive analysis of data coverage and proxy observations. It cannot yet claim absolute ancient temperature or precipitation estimates.",
            ),
        },
        {
            "id": "scientific_limit",
            "title": _text("Ilmiy chegarasi", "Scientific boundary"),
            "text": _text(
                f"Ilmiy kalibrlangan transfer-modellar soni {calibrated_models}. ML holati: {ml.get('status', 'NOT_REPORTED')}. Shuning uchun ilmiy rekonstruksiya holati BLOCKED deb belgilanadi.",
                f"The number of scientifically calibrated transfer models is {calibrated_models}. ML status: {ml.get('status', 'NOT_REPORTED')}. Scientific reconstruction is therefore marked BLOCKED.",
            ),
        },
        {
            "id": "regional_limit",
            "title": _text("Hududiy xulosa", "Regional conclusion"),
            "text": _text(
                "Hududlar bo‘yicha manba va dalil mavjudligi ko‘rsatiladi, lekin tasdiqlanmagan yodgorlik mansubligi yoki tarixiy chegara raqamli iqlim farqi sifatida talqin qilinmaydi.",
                "The report shows where sources and evidence are registered, but unconfirmed site membership or historical boundaries are not interpreted as numerical climate differences.",
            ),
        },
    ]

    next_steps = [
        {
            "id": "coverage",
            "text": _text(
                "Qamrovi hujjatlashtirilmagan to‘plamlar uchun sana, birlik, koordinata va manba metama’lumotlarini to‘ldirish.",
                "Complete date, unit, coordinate, and provenance metadata for datasets with undocumented coverage.",
            ),
        },
        {
            "id": "calibration",
            "text": _text(
                "Har bir proksi turi uchun ustma-ust tushadigan zamonaviy kuzatuvlar va mustaqil tekshiruv asosida alohida transfer-kalibrlash yaratish.",
                "Develop proxy-specific transfer calibration using overlapping modern observations and independent validation.",
            ),
        },
        {
            "id": "regional",
            "text": _text(
                "Hududiy dalillar uchun aniq CE sanalari, manba havolalari va tasdiqlangan yodgorlik mansubligini yig‘ish.",
                "Add exact CE dates, source links, and verified site membership to regional evidence records.",
            ),
        },
    ]

    dataset_rows = []
    for item in datasets:
        coverage = item.get("coverage_for_requested_period", "NOT_DOCUMENTED")
        dataset_rows.append({
            "dataset_id": item.get("dataset_id"),
            "provenance_class": item.get("provenance_class"),
            "status": item.get("status"),
            "coverage": coverage,
            "rows": item.get("rows"),
            "known_issues": item.get("known_issues", []),
        })

    return {
        "report_schema": "uzpac.analysis-interpretation.v1",
        "requested_period_ce": {"start": start, "end": end},
        "status": report_status,
        "scientific_reconstruction_status": scientific_status,
        "status_labels": {
            "EXPLORATORY": _text("Tavsifiy / izlanish bosqichi", "Descriptive / exploratory"),
            "VALIDATED": _text("Mustaqil tekshiruvdan o‘tgan", "Independently validated"),
            "BLOCKED": _text("Ilmiy rekonstruksiya bloklangan", "Scientific reconstruction blocked"),
        },
        "metrics": metrics,
        "findings": findings,
        "conclusions": conclusions,
        "next_steps": next_steps,
        "proxy_series": series,
        "datasets": dataset_rows,
        "formula_summary": {
            "count": formula_registry.get("formula_count", 0),
            "diagnostics_only": formula_registry.get("diagnostics_only", 0),
            "blocked_from_scientific_claims": formula_registry.get("blocked_from_scientific_claims", 0),
        },
        "regional_sources": [
            {
                "source_id": item.get("source_id"),
                "title": item.get("title"),
                "year": item.get("year"),
                "review_status": item.get("review_status"),
                "url": item.get("url"),
                "doi": item.get("doi"),
            }
            for item in sources if isinstance(item, dict)
        ],
        "regional_summary": {
            "comparison_allowed": comparison_allowed,
            "comparison_units": len(comparison_units),
            "candidate_sites_unresolved": candidate_sites,
            "matched": regional_matched,
            "outside": regional_outside,
            "period_unresolved": regional_unresolved,
            "source_catalog_entries": len(sources),
            "reviewed_sources": reviewed_sources,
        },
        "method_note": _text(
            "Hisobot qoidaviy va takrorlanuvchan: u faqat API/reyestrda mavjud qiymatlarni sharhlaydi. AI taxmini, sun’iy kuzatuv, yashirin davr yoki tasdiqlanmagan formula ishlatilmaydi.",
            "This report is rule-based and reproducible: it interprets only values present in the API/registries. It uses no AI guess, synthetic observation, hidden period, or unverified formula.",
        ),
    }
