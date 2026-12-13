"""Evidence-gated bilingual narrative synthesis for UzPaC results.

The synthesis describes what the selected evidence can and cannot support.
It does not infer missing observations, convert proxies, or claim reconstruction.
"""
from __future__ import annotations

from typing import Any


WORDS = {
    "uz": {
        "title": "Ilmiy tahlil va xulosa",
        "insufficient": "Ilmiy natijani aniqlash uchun ma'lumot yetarli emas.",
        "no_period": "Tahlil uchun yaroqli vaqt oralig'i belgilanmagani sababli davrga oid ilmiy natija aniqlanmadi.",
        "no_datasets": "Tanlangan davr bilan qamrovi tasdiqlangan ma'lumotlar to'plami reyestrda qayd etilmagan.",
        "datasets": "Tanlangan davr bilan qamrovi mos deb belgilangan {n} ta ma'lumotlar to'plami aniqlandi, biroq bu holat ularning ilmiy jihatdan validatsiyadan o'tganini anglatmaydi.",
        "no_proxy": "Tanlangan davr uchun speleotem proksi kuzatuvlari qayd etilmagan.",
        "proxy": "Tanlangan davr uchun {n} ta speleotem proksi kuzatuvi qayd etilgan; ular alohida qatorlar sifatida ko'rib chiqildi va bevosita harorat yoki yog'in miqdori deb talqin qilinmadi.",
        "no_calibration": "Ushbu tahlilda tasdiqlangan transfer-kalibrlash modeli mavjud emasligi sababli qadimgi harorat yoki yog'inning sonli qiymatlari rekonstruksiya qilinmadi.",
        "calibration": "Reyestrda {n} ta kalibrlangan model qayd etilgan, ammo modelning validatsiya holati alohida tekshirilmaguncha undan tasdiqlangan rekonstruksiya sifatida foydalanilmadi.",
        "descriptive": "Mavjud dalillar tanlangan davr bo'yicha tavsifiy tahlil o'tkazish imkonini beradi, ammo ular mustaqil ravishda sonli paleoiqlim rekonstruksiyasini asoslamaydi.",
        "oasis_blocked": "Voha miqyosidagi sonli taqqoslash bajarilmadi, chunki hududiy mansublik, tarixiy geometriya yoki umumiy vaqt qamrovi yetarlicha tasdiqlanmagan.",
        "metadata_limit": "Manba metama'lumotlari, xronologiya yoki qamrovdagi bo'shliqlar xulosa ishonchliligini cheklaydi.",
        "proxy_limit": "Proksi ko'rsatkichlarini iqlim o'zgaruvchilariga aylantirish uchun har bir proksi turi bo'yicha mustaqil kalibrlash talab etiladi.",
        "region_limit": "Hududiy mansubligi tasdiqlanmagan yodgorliklar voha natijalariga qo'shilmadi.",
        "next_metadata": "Keyingi bosqichda manba, birlik, xronologiya va qamrov metama'lumotlarini to'ldirish lozim.",
        "next_calibration": "Proksi qatorlarini instrumental kuzatuvlar bilan mustaqil kalibrlash va alohida back-testdan o'tkazish zarur.",
        "next_region": "Voha chegaralari va yodgorliklarning hududiy mansubligini manbalar asosida tasdiqlash zarur.",
        "status_insufficient": "Ma'lumot yetarli emas",
        "status_descriptive": "Tavsifiy dalillar mavjud",
        "status_review": "Model validatsiyasi tekshirilishi kerak",
    },
    "en": {
        "title": "Scientific analysis and conclusion",
        "insufficient": "The available evidence is insufficient to determine a scientific result.",
        "no_period": "No period-specific scientific result was determined because a valid analysis interval was not specified.",
        "no_datasets": "The registry contains no dataset documented as having confirmed coverage of the selected period.",
        "datasets": "{n} dataset(s) are marked as overlapping the selected period; this does not establish that they have passed scientific validation.",
        "no_proxy": "No speleothem proxy observations are recorded for the selected period.",
        "proxy": "{n} speleothem proxy observation(s) are recorded for the selected period; they were treated as separate series and not interpreted as direct temperature or precipitation measurements.",
        "no_calibration": "No approved transfer-calibration model is available for this analysis, so numerical values for past temperature or precipitation were not reconstructed.",
        "calibration": "{n} calibrated model(s) are listed in the registry, but they were not treated as validated reconstructions without a separate review of each model's validation status.",
        "descriptive": "The available evidence supports a descriptive analysis of the selected period, but does not independently justify a numerical palaeoclimate reconstruction.",
        "oasis_blocked": "A numerical oasis-level comparison was not performed because regional assignment, historical geometry or common-period coverage has not been sufficiently established.",
        "metadata_limit": "Gaps in source metadata, chronology or coverage limit the reliability of the conclusion.",
        "proxy_limit": "Conversion of proxy measurements into climate variables requires independent calibration for each proxy type.",
        "region_limit": "Sites with unconfirmed regional membership were not included in oasis-level results.",
        "next_metadata": "The next step is to complete source, unit, chronology and coverage metadata.",
        "next_calibration": "Proxy series require independent calibration against instrumental observations and separate back-testing.",
        "next_region": "Oasis boundaries and archaeological site membership must be verified against documented sources.",
        "status_insufficient": "Insufficient data",
        "status_descriptive": "Descriptive evidence available",
        "status_review": "Model validation requires review",
    },
}


def synthesize_data_analysis(data: dict[str, Any]) -> dict[str, Any]:
    """Generate context-dependent continuous prose in Uzbek and English."""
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
        status = "VALIDATION_REQUIRES_MODEL_LEVEL_REVIEW"

    limitations = []
    if not valid_period or overlap_count == 0:
        limitations.append("period_coverage_insufficient")
    if proxy_count:
        limitations.append("proxy_not_direct_climate_measurement")
    if oasis_blocked:
        limitations.append("regional_assignment_unresolved")
    next_steps = []
    if not valid_period or overlap_count == 0:
        next_steps.append("complete_period_and_source_metadata")
    if proxy_count and calibrated == 0:
        next_steps.append("independent_proxy_calibration")
    if oasis_blocked:
        next_steps.append("verify_regional_geography")
    if proxy_count or calibrated:
        next_steps.append("propagate_uncertainty")

    result = {
        "schema_version": "1.1",
        "algorithm": "EVIDENCE_GATED_NARRATIVE_V1",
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
    for lang, words in WORDS.items():
        sentences = []
        if not valid_period:
            sentences.append(words["no_period"])
        if overlap_count:
            sentences.append(words["datasets"].format(n=overlap_count))
        else:
            sentences.append(words["no_datasets"])
        if proxy_count:
            sentences.append(words["proxy"].format(n=proxy_count))
        elif overlap_count == 0:
            sentences.append(words["no_proxy"])
        if calibrated:
            sentences.append(words["calibration"].format(n=calibrated))
        else:
            sentences.append(words["no_calibration"])
        if status == "INSUFFICIENT_EVIDENCE":
            sentences.insert(0, words["insufficient"])
        elif status == "DESCRIPTIVE_EVIDENCE_ONLY":
            sentences.append(words["descriptive"])
        if oasis_blocked:
            sentences.append(words["oasis_blocked"])
        if "period_coverage_insufficient" in limitations:
            sentences.append(words["metadata_limit"])
        if proxy_count and calibrated == 0:
            sentences.append(words["proxy_limit"])
        if oasis_blocked:
            sentences.append(words["region_limit"])
        if next_steps:
            actions = []
            if "complete_period_and_source_metadata" in next_steps:
                actions.append(words["next_metadata"])
            if "independent_proxy_calibration" in next_steps:
                actions.append(words["next_calibration"])
            if "verify_regional_geography" in next_steps:
                actions.append(words["next_region"])
            if actions:
                sentences.append(" ".join(actions))
        result["conclusions"][lang] = {
            "title": words["title"],
            "status_label": (
                words["status_insufficient"] if status == "INSUFFICIENT_EVIDENCE"
                else words["status_descriptive"] if status == "DESCRIPTIVE_EVIDENCE_ONLY"
                else words["status_review"]
            ),
            "text": " ".join(sentence.strip() for sentence in sentences if sentence.strip()),
        }
    return result
