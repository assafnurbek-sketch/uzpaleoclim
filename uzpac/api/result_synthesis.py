"""Deterministic, evidence-gated bilingual analysis and conclusion synthesis.

This module summarizes registered evidence. It does not infer climate values,
convert proxies, assign sites to regions, or rank oases.
"""
from __future__ import annotations

from typing import Any


TEXT = {
    "uz": {
        "title": "Ilmiy tahlil va xulosa",
        "period": "Tanlangan davr",
        "coverage": "Ma'lumotlar qamrovi",
        "proxy": "Proksi dalillari",
        "calibration": "Kalibrlash holati",
        "limitations": "Cheklovlar",
        "next": "Keyingi ilmiy qadamlar",
        "no_period": "Davr belgilanmagan; davrga bog'liq xulosa chiqarilmadi.",
        "no_datasets": "Tanlangan davrga mosligi tasdiqlangan dataset qayd etilmagan.",
        "some_datasets": "Reyestrda tanlangan davr bilan qamrovi mos deb belgilangan {n} ta dataset bor. Bu ularning barchasi ilmiy validatsiyadan o'tganini anglatmaydi.",
        "no_proxy": "Tanlangan davrda speleotem kuzatuvlari qayd etilmagan.",
        "proxy_count": "Tanlangan davrda {n} ta speleotem proksi kuzatuvi qayd etilgan; qatorlar alohida saqlanadi.",
        "no_calibration": "Tasdiqlangan transfer-kalibrlash modeli yo'q. Harorat yoki yog'inning mutlaq qiymatlari rekonstruksiya sifatida berilmaydi.",
        "calibration_exists": "Reyestrda {n} ta kalibrlangan model qayd etilgan; ushbu hisobot model validatsiyasini mustaqil ravishda tasdiqlamaydi.",
        "not_reconstruction": "Bu tavsifiy dalillar tahlili; paleoiqlim rekonstruksiyasi bajarilmadi.",
        "oasis_blocked": "Voha bo'yicha sonli taqqoslash uchun hududiy mansublik, tasdiqlangan geometriya va umumiy vaqt qamrovi yetarli darajada tasdiqlanmagan.",
        "lim_missing": "Ma'lumotlar qamrovi, xronologiya yoki manba metama'lumotlaridagi bo'shliqlar xulosani cheklaydi.",
        "lim_proxy": "Proksi ko'rsatkichlari bevosita °C yoki mm qiymati emas; ularni iqlim o'zgaruvchisiga aylantirish uchun alohida kalibrlash zarur.",
        "lim_region": "Yodgorliklarning vohalarga mansubligi tasdiqlanmagan bo'lsa, hududiy natijalar nomzod sifatida qoladi.",
        "step_metadata": "Manba, birlik, xronologiya va qamrov metama'lumotlarini to'ldirish.",
        "step_calibration": "Har bir proksi uchun zamonaviy instrumental ma'lumotlar bilan mustaqil kalibrlash va back-test o'tkazish.",
        "step_region": "Hududiy geometriya va yodgorlik mansubligini manbalar bilan tasdiqlash.",
        "step_uncertainty": "Xronologik va o'lchov noaniqligini hisoblashga kiritish.",
        "status_insufficient": "Ma'lumot yetarli emas",
        "status_descriptive": "Tavsifiy dalillar mavjud",
        "status_not_validated": "Ilmiy validatsiya yakunlanmagan",
    },
    "en": {
        "title": "Scientific analysis and conclusion",
        "period": "Selected period",
        "coverage": "Data coverage",
        "proxy": "Proxy evidence",
        "calibration": "Calibration status",
        "limitations": "Limitations",
        "next": "Next scientific steps",
        "no_period": "No period was specified; no period-dependent conclusion was generated.",
        "no_datasets": "No dataset is documented as confirmed to overlap the selected period.",
        "some_datasets": "{n} dataset(s) are marked in the registry as overlapping the selected period. This does not mean that all are scientifically validated.",
        "no_proxy": "No speleothem observations are recorded for the selected period.",
        "proxy_count": "{n} speleothem proxy observation(s) are recorded for the selected period; individual series remain separate.",
        "no_calibration": "No scientifically approved transfer-calibration model is registered. Absolute temperature or precipitation values are not presented as a reconstruction.",
        "calibration_exists": "{n} calibrated model(s) are registered; this report does not independently certify their validation.",
        "not_reconstruction": "This is a descriptive evidence analysis; no palaeoclimate reconstruction was performed.",
        "oasis_blocked": "Regional numeric comparison is not supported because regional assignment, confirmed geometry and common-period coverage are not sufficiently established.",
        "lim_missing": "Gaps in data coverage, chronology or source metadata limit the conclusions.",
        "lim_proxy": "Proxy measurements are not direct °C or mm values; conversion to climate variables requires separate calibration.",
        "lim_region": "Where site-to-oasis membership is unconfirmed, regional results remain candidate evidence.",
        "step_metadata": "Complete source, unit, chronology and coverage metadata.",
        "step_calibration": "Calibrate each proxy independently against modern instrumental data and conduct out-of-sample back-testing.",
        "step_region": "Verify regional geometry and archaeological site membership using cited sources.",
        "step_uncertainty": "Propagate chronological and measurement uncertainty into subsequent analyses.",
        "status_insufficient": "Insufficient data",
        "status_descriptive": "Descriptive evidence available",
        "status_not_validated": "Scientific validation incomplete",
    },
}


def synthesize_data_analysis(data: dict[str, Any]) -> dict[str, Any]:
    """Build deterministic Uzbek/English findings from an evidence API payload."""
    if not isinstance(data, dict):
        raise TypeError("data analysis payload must be an object")
    inventory = data.get("data_analysis") if isinstance(data.get("data_analysis"), dict) else {}
    proxy = data.get("speleothem_proxy_evidence") if isinstance(data.get("speleothem_proxy_evidence"), dict) else {}
    calibration = data.get("calibration_validation") if isinstance(data.get("calibration_validation"), dict) else {}
    datasets = inventory.get("datasets") if isinstance(inventory.get("datasets"), list) else []
    overlap_count = sum(
        1 for row in datasets
        if isinstance(row, dict) and row.get("coverage_for_requested_period") == "OVERLAP"
    )
    proxy_count = proxy.get("requested_period_observations")
    if type(proxy_count) is not int or proxy_count < 0:
        proxy_count = 0
    calibrated = calibration.get("scientifically_calibrated_models")
    if type(calibrated) is not int or calibrated < 0:
        calibrated = 0
    period = inventory.get("requested_period_ce") or proxy.get("requested_period_ce")
    valid_period = (
        isinstance(period, dict)
        and type(period.get("start")) is int
        and type(period.get("end")) is int
        and period["start"] <= period["end"]
    )
    oasis = data.get("oasis_comparison") if isinstance(data.get("oasis_comparison"), dict) else {}
    oasis_blocked = oasis.get("comparison_allowed") is False
    if not valid_period or (overlap_count == 0 and proxy_count == 0):
        status = "INSUFFICIENT_EVIDENCE"
    elif calibrated == 0:
        status = "DESCRIPTIVE_EVIDENCE_ONLY"
    else:
        # A non-zero registry count is not enough to claim validation.
        status = "VALIDATION_REQUIRES_MODEL_LEVEL_REVIEW"
    limitations = ["missing_coverage_or_metadata"]
    if proxy_count:
        limitations.append("proxy_not_direct_climate_measurement")
    if oasis_blocked:
        limitations.append("regional_assignment_unresolved")
    next_steps = ["complete_metadata", "independent_proxy_calibration", "propagate_uncertainty"]
    if oasis_blocked:
        next_steps.append("verify_regional_geography")
    result = {
        "schema_version": "1.0",
        "algorithm": "EVIDENCE_GATED_RULES_V1",
        "status": status,
        "is_climate_reconstruction": False,
        "period": period if valid_period else None,
        "metrics": {
            "registered_datasets_overlapping_period": overlap_count,
            "speleothem_observations_in_period": proxy_count,
            "scientifically_calibrated_models": calibrated,
        },
        "limitations_codes": limitations,
        "next_step_codes": next_steps,
        "conclusions": {},
    }
    for lang, words in TEXT.items():
        conclusions = []
        if not valid_period:
            conclusions.append(words["no_period"])
        if overlap_count:
            conclusions.append(words["some_datasets"].format(n=overlap_count))
        else:
            conclusions.append(words["no_datasets"])
        if proxy_count:
            conclusions.append(words["proxy_count"].format(n=proxy_count))
        else:
            conclusions.append(words["no_proxy"])
        if calibrated:
            conclusions.append(words["calibration_exists"].format(n=calibrated))
        else:
            conclusions.append(words["no_calibration"])
        conclusions.append(words["not_reconstruction"])
        if oasis_blocked:
            conclusions.append(words["oasis_blocked"])
        result["conclusions"][lang] = {
            "title": words["title"],
            "status_label": (
                words["status_insufficient"] if status == "INSUFFICIENT_EVIDENCE"
                else words["status_descriptive"] if status == "DESCRIPTIVE_EVIDENCE_ONLY"
                else words["status_not_validated"]
            ),
            "sections": [
                {"id": "coverage", "title": words["coverage"], "items": conclusions[:2]},
                {"id": "proxy", "title": words["proxy"], "items": conclusions[2:3]},
                {"id": "calibration", "title": words["calibration"], "items": conclusions[3:4]},
                {"id": "limitations", "title": words["limitations"], "items": [
                    words["lim_missing"],
                    *([words["lim_proxy"]] if proxy_count else []),
                    *([words["lim_region"]] if oasis_blocked else []),
                ]},
                {"id": "next_steps", "title": words["next"], "items": [
                    words["step_metadata"], words["step_calibration"], words["step_uncertainty"],
                    *([words["step_region"]] if oasis_blocked else []),
                ]},
            ],
            "summary": conclusions,
        }
    return result
