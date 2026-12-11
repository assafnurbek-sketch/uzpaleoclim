"""Build controlled writing instructions for future AI-generated UzPaC reports.

This module does not call an AI provider or generate scientific conclusions.
It assembles a deterministic instruction/context block from approved project
terminology and evidence-handling rules.
"""
from .terms import get_definition, get_guidance, get_term, get_catalog_version, load_catalog, translate


_TEXT_TYPES = {
    "short_summary": {
        "uz": ["Maqsad va qamrov", "Asosiy dalillar", "Muhim natijalar", "Cheklovlar"],
        "en": ["Aim and scope", "Main evidence", "Key findings", "Limitations"],
    },
    "extended_analysis": {
        "uz": ["Tadqiqot savoli va qamrov", "Ma’lumotlar va ularning kelib chiqishi", "Tahlil usullari", "Natijalar va kuzatilgan qonuniyatlar", "Ilmiy talqin va muqobil izohlar", "Noaniqlik va cheklovlar", "Xulosa"],
        "en": ["Research question and scope", "Data and provenance", "Analytical methods", "Results and observed patterns", "Scientific interpretation and alternative explanations", "Uncertainty and limitations", "Conclusion"],
    },
    "methodology": {
        "uz": ["Tadqiqot dizayni", "Manbalar va ma’lumotlar", "Namuna olish yoki tanlash mezonlari", "Tahlil va qayta ishlash bosqichlari", "Parametrlar va taxminlar", "Validatsiya va takrorlanuvchanlik", "Metodologik cheklovlar"],
        "en": ["Research design", "Sources and data", "Sampling or selection criteria", "Analysis and processing steps", "Parameters and assumptions", "Validation and reproducibility", "Methodological limitations"],
    },
    "results_discussion": {
        "uz": ["Natijalar", "Asosiy tendensiyalar va farqlar", "Oldingi tadqiqotlar bilan qiyos", "Natijalarning talqini", "Noaniqlik va cheklovlar"],
        "en": ["Results", "Main trends and differences", "Comparison with previous research", "Interpretation of findings", "Uncertainty and limitations"],
    },
    "scientific_report": {
        "uz": ["Sarlavha", "Annotatsiya", "Kalit so‘zlar", "Kirish va tadqiqot savoli", "Ilmiy kontekst", "Materiallar va metodlar", "Natijalar", "Muhokama", "Xulosa", "Ma’lumotlar va cheklovlar", "Foydalanilgan adabiyotlar"],
        "en": ["Title", "Abstract", "Keywords", "Introduction and research question", "Scientific background", "Materials and methods", "Results", "Discussion", "Conclusion", "Data and limitations", "References"],
    },
    "literature_review": {
        "uz": ["Sharhning savoli va qamrovi", "Qidiruv strategiyasi va manbalar (faqat berilgan bo‘lsa)", "Mavzuviy yo‘nalishlar", "Tadqiqotlar metodlari va natijalarini qiyoslash", "Ilmiy kelishuvlar va bahsli masalalar", "Tadqiqot bo‘shliqlari", "Sintez va xulosa", "Foydalanilgan adabiyotlar"],
        "en": ["Review question and scope", "Search strategy and sources (only if supplied)", "Thematic strands", "Comparison of methods and findings", "Areas of agreement and debate", "Research gaps", "Synthesis and conclusion", "References"],
    },
}


def build_report_guidance(language, text_type="scientific_report", topic=None,
                          term_ids=None, path=None):
    """Return a prompt-ready instruction block with approved glossary entries.

    If term_ids is omitted, all approved catalog terms are included. An explicit
    iterable limits the glossary to those IDs. Unapproved terms are excluded.
    """
    if language not in ("uz", "en"):
        raise ValueError("language must be 'uz' or 'en'.")
    if text_type not in _TEXT_TYPES:
        raise ValueError("Unsupported text_type: {}".format(text_type))

    catalog = load_catalog(path=path)
    if term_ids is None:
        candidates = [
            item.get("term_id") for item in catalog.get("terms", [])
            if isinstance(item, dict) and item.get("status") == "approved"
        ]
    else:
        if isinstance(term_ids, str):
            raise TypeError("term_ids must be an iterable of IDs, not a string.")
        candidates = list(term_ids)

    approved_terms = []
    seen = set()
    for term_id in candidates:
        if not isinstance(term_id, str) or term_id in seen:
            continue
        seen.add(term_id)
        term = get_term(term_id, approved_only=True, path=path)
        if term is None:
            continue
        preferred = translate(term_id, language, approved_only=True, path=path)
        if not preferred:
            continue
        definition = get_definition(term_id, language, approved_only=True, path=path)
        guidance = get_guidance(term_id, language, text_type=text_type,
                                approved_only=True, path=path)
        approved_terms.append((preferred, definition, guidance))

    if language == "uz":
        heading = "UZPAC — ILMIY MATN YOZISH QOIDALARI"
        rules = [
            "Faqat berilgan ma’lumotlar, manbalar va hisoblangan natijalarga tayaning; mavjud bo‘lmagan dalil yoki natijani to‘qimang.",
            "Kuzatuv, model natijasi, proksi dalil, ilmiy talqin va gipotezani bir-biridan aniq ajrating.",
            "Raqamlar, formulalar, birliklar, koordinatalar, sanalar, dataset identifikatorlari va ilmiy nomlarni tarjima qilmang yoki o‘zgartirmang.",
            "Metod, asbob, namuna soni, statistik ko‘rsatkich, validatsiya natijasi yoki aniqlik darajasini faqat manbada berilgan bo‘lsa yozing.",
            "Noaniqlik, ma’lumot sifati, vaqt va makon qamrovi hamda metodologik cheklovlarni ochiq ko‘rsating.",
            "Sabab-oqibat aloqasini dalilsiz da’vo qilmang; korrelyatsiya yoki birga kuzatilishni sababiyat deb atamang.",
            "Adabiyotlar, mualliflar, DOI, nashr yili va bibliografik yozuvlarni to‘qimang. Faqat taqdim etilgan yoki tekshirilgan manbalardan foydalaning.",
            "Tasdiqlangan terminlarning preferred shaklini izchil qo‘llang. Katalogda bo‘lmagan terminni o‘zingizcha tasdiqlangan deb ko‘rsatmang.",
            "Ma’lumot yetishmasa, bo‘shliqni taxmin bilan to‘ldirmang; yetishmayotgan ma’lumotni aniq qayd eting.",
        ]
        outline_title = "Tavsiya etilgan bo‘limlar"
        glossary_title = "Tasdiqlangan terminologiya"
        topic_title = "Mavzu"
        version_title = "Terminologiya katalogi versiyasi"
    else:
        heading = "UZPAC — SCIENTIFIC WRITING RULES"
        rules = [
            "Use only supplied data, sources, and calculated results; never invent evidence or findings.",
            "Clearly distinguish observations, model outputs, proxy evidence, scientific interpretations, and hypotheses.",
            "Do not translate or alter numbers, formulas, units, coordinates, dates, dataset identifiers, or scientific names.",
            "Describe methods, instruments, sample sizes, statistical metrics, validation results, and accuracy only when supplied by the source.",
            "State uncertainty, data quality, temporal and spatial coverage, and methodological limitations explicitly.",
            "Do not claim causation without evidence; do not describe correlation or co-occurrence as causation.",
            "Never invent references, authors, DOIs, publication years, or bibliographic records. Use only supplied or verified sources.",
            "Use the preferred form of approved terms consistently. Do not present an uncatalogued term as approved.",
            "When evidence is missing, do not fill the gap with assumptions; identify the missing information clearly.",
        ]
        outline_title = "Recommended section structure"
        glossary_title = "Approved terminology"
        topic_title = "Topic"
        version_title = "Terminology catalog version"

    lines = [heading, ""]
    if topic:
        lines.extend(["{}: {}".format(topic_title, topic), ""])
    lines.append("{}: {}".format(version_title, get_catalog_version(path=path) or "unknown"))
    lines.extend(["", "RULES:" if language == "en" else "QOIDALAR:"])
    lines.extend("- " + rule for rule in rules)
    lines.extend(["", outline_title + ":"])
    lines.extend("{}. {}".format(index, section)
                 for index, section in enumerate(_TEXT_TYPES[text_type][language], 1))
    lines.extend(["", glossary_title + ":"])
    if approved_terms:
        for preferred, definition, guidance in approved_terms:
            entry = "- " + preferred
            if definition:
                entry += " — " + definition
            if guidance:
                entry += " | " + guidance
            lines.append(entry)
    else:
        lines.append("- " + ("Tegishli tasdiqlangan termin topilmadi." if language == "uz"
                              else "No matching approved terms were found."))

    return "\n".join(lines)
