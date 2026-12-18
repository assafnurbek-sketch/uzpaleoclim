"""Offline bibliographic candidates from ArchaeoMind phase II JSON reports."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

# Explicit labels, never authoritative identifiers inferred from an arbitrary filename.
LABELS = {
    "authors": r"authors?|muallif(?:lar)?|автор(?:ы)?|муаллиф(?:лар)?",
    "title": r"title|document title|sarlavha|asar nomi|название|сарлавҳа|асар номи",
    "year": r"publication year|published|year|nashr yili|yil|год издания|год|нашр йили",
    "journal": r"journal|jurnal|журнал",
    "publisher": r"publisher|nashriyot|издательство|нашриёт",
    "document_type": r"document type|publication type|type|nashr turi|тип публикации|вид издания|нашр тури",
}
ABSTRACT = r"abstract|annotation|annotatsiya|anotatsiya|аннотация|аннотацияси|резюме"
KEYWORDS = r"keywords?|key words|kalit so[‘’ʻʼ']zlar|ключевые слова|калит сўзлар"
REFERENCES = r"references|bibliography|works cited|literature cited|foydalanilgan adabiyotlar(?: ro[‘’ʻʼ']yxati)?|adabiyotlar(?: ro[‘’ʻʼ']yxati)?|список литературы|литература|библиография|использованная литература|фойдаланилган адабиётлар"
PERIODS = {
    "paleolithic": [r"pala?eolithic", r"paleolit", r"палеолит\w*"],
    "mesolithic": [r"mesolithic", r"mezolit", r"мезолит\w*"],
    "neolithic": [r"neolithic", r"neolit", r"неолит\w*"],
    "chalcolithic": [r"chalcolithic", r"eneolithic", r"eneolit", r"энеолит\w*"],
    "bronze_age": [r"bronze age", r"bronza davri", r"бронзов\w+ век\w*", r"эпох\w+ бронзы", r"бронза даври"],
    "iron_age": [r"iron age", r"temir davri", r"железн\w+ век\w*", r"темир даври"],
    "antiquity": [r"antiquity", r"antichn\w*", r"antik davr\w*", r"антич\w+ период\w*", r"антик давр\w*"],
    "medieval": [r"medieval", r"middle ages", r"o[‘’ʻʼ']rta asr\w*", r"средневеков\w*", r"ўрта аср\w*"],
}
# Seed gazetteer, not a complete registry, geopolitical or chronological assignment.
GEO = {
    "country": {
        "Uzbekistan": [r"uzbekistan", r"o[‘’ʻʼ']zbekiston", r"узбекистан\w*", r"ўзбекистон"],
        "Kazakhstan": [r"kazakhstan", r"qozog[‘’ʻʼ']iston", r"казахстан\w*", r"қозоғистон"],
        "Kyrgyzstan": [r"kyrgyzstan", r"kirghizstan", r"qirg[‘’ʻʼ']iziston", r"кыргызстан\w*", r"киргиз\w*", r"қирғизистон"],
        "Tajikistan": [r"tajikistan", r"tojikiston", r"таджикистан\w*", r"тожикистон"],
        "Turkmenistan": [r"turkmenistan", r"туркменистан\w*", r"туркманистон"],
        "Afghanistan": [r"afghanistan", r"afg[‘’ʻʼ']oniston", r"афганистан\w*", r"афғонистон"],
        "Iran": [r"iran", r"eron", r"иран\w*", r"эрон"],
    },
    "region": {
        "Central Asia": [r"central asia", r"markaziy osiyo", r"средн\w+ ази\w*", r"центральн\w+ ази\w*", r"марказий осиё"],
        "Namangan": [r"namangan", r"наманган\w*"],
        "Tashkent": [r"tashkent", r"toshkent", r"ташкент\w*", r"тошкент"],
        "Bukhara": [r"bukhara", r"buxoro", r"бухар\w*", r"бухоро"],
        "Samarkand": [r"samarkand", r"samarqand", r"самарканд\w*", r"самарқанд"],
        "Surkhandarya": [r"surkhandarya", r"surxondaryo", r"сурхандар\w*", r"сурхондарё"],
        "Khorezm": [r"khorezm", r"xorazm", r"хорезм\w*", r"хоразм"],
    },
    "oasis": {
        "Fergana": [r"fergana", r"farg[‘’ʻʼ']ona", r"ферган\w*", r"фарғона"],
        "Chach": [r"chach", r"choch", r"чач\w*", r"чоч"],
        "Zarafshan": [r"zarafshan", r"zarafshon", r"зарафшан\w*", r"зарафшон"],
        "Merv": [r"merv", r"marv", r"мерв\w*", r"марв"],
    },
    "site": {
        "Axsikent": [r"axsikent", r"akhsikent", r"ahsikent", r"ax(s|sh)i", r"ахсикент\w*", r"ахсикат\w*", r"ахсикент"],
        "Qanqa": [r"qanqa", r"kanka", r"канка", r"қанқа"],
        "Paykend": [r"paykend", r"paikend", r"poykent", r"пайкенд\w*", r"пойкент"],
        "Tashbulak": [r"tashbulak", r"toshbuloq", r"ташбулак\w*", r"тошбулоқ"],
        "Dalverzintepa": [r"dalverzintepa", r"dalvarzintepa", r"дальверзинтепа", r"далварзинтепа"],
        "Kampirtepa": [r"kampirtepa", r"кампыртепа", r"кампиртепа"],
        "Quva": [r"quva", r"кува", r"қува"],
    },
}
TYPES = {
    "article": r"article|research article|maqola|статья|мақола",
    "monograph": r"monograph|monografiya|монография",
    "dissertation": r"dissertation|thesis|dissertatsiya|диссертация|диссертацияси",
    "report": r"research report|excavation report|hisobot|отч[её]т|ҳисобот",
}
DOI = re.compile(r"\b10\.\d{4,9}/[-._;()/:a-z0-9]+", re.I)
ISBN = re.compile(r"\bISBN(?:[- ](?:10|13))?\s*[:：]?\s*([0-9Xx][0-9Xx -]{8,24}[0-9Xx])\b", re.I)
YEAR = re.compile(r"(?<!\d)(1[5-9]\d{2}|20\d{2})(?!\d)")
DIGEST = re.compile(r"[a-f0-9]{64}")


def norm(text):
    return unicodedata.normalize("NFC", text).casefold().replace("’", "‘").replace("'", "‘").replace("ʻ", "‘").replace("ʼ", "‘")


def boundary(pattern):
    return re.compile(r"(?<!\w)(?:" + pattern + r")(?!\w)", re.I)


def heading(pattern):
    return re.compile(r"^\s*(?:" + pattern + r")\s*[:：.]?\s*$", re.I)


def labeled(pattern):
    return re.compile(r"^\s*(?:" + pattern + r")\s*[:：]\s*(.+?)\s*$", re.I)


def record(value, page, line, excerpt, method, end_line=None):
    return {"value": value, "page": page, "line_start": line, "line_end": end_line or line,
            "evidence": excerpt, "method": method, "status": "NOT_VALIDATED"}


def unique(items):
    seen = set()
    result = []
    for item in items:
        key = (str(item["value"]).casefold(), item["page"], item["line_start"], item["line_end"])
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def isbn_valid(value):
    digits = re.sub(r"[^0-9X]", "", value.upper())
    if re.fullmatch(r"\d{9}[0-9X]", digits):
        return sum((10-i)*(10 if x == "X" else int(x)) for i, x in enumerate(digits)) % 11 == 0
    if re.fullmatch(r"97[89]\d{10}", digits):
        return sum(int(x)*(1 if i % 2 == 0 else 3) for i, x in enumerate(digits)) % 10 == 0
    return False


def source_pages(reader):
    if reader.get("schema_version") != 1 or not DIGEST.fullmatch(str(reader.get("source_sha256", ""))):
        raise ValueError("Invalid phase II schema or source SHA-256")
    pages = reader.get("pages")
    if not isinstance(pages, list) or not pages:
        raise ValueError("No readable page records")
    if reader.get("page_number_basis") not in {"original", "libreoffice_rendered_pdf"}:
        raise ValueError("Invalid page numbering basis")
    numbers = [p.get("page") for p in pages]
    if any(type(n) is not int or n < 1 for n in numbers) or numbers != sorted(set(numbers)):
        raise ValueError("Page numbers must be positive, unique and ordered")
    if any(p.get("status") not in {"ok", "partial", "error", "empty_or_unreadable"} or not isinstance(p.get("text"), str) for p in pages):
        raise ValueError("Invalid phase II page status or text")
    return pages


def references(pages):
    found = []
    active = False
    current = None
    start_re = re.compile(r"^\s*(?:\[\d+\]|\d{1,4}[.)]\s+)")
    end_re = heading(r"appendix(?: [a-z0-9]+)?|acknowledg(?:e)?ments?|ilova(?: \d+)?|приложение(?: \d+)?|благодарности")
    for p in pages:
        if p["status"] not in {"ok", "partial"}:
            current = None
            active = False
            continue
        for i, line in enumerate(p["text"].splitlines(), 1):
            if heading(REFERENCES).match(line):
                active, current = True, None
                continue
            if end_re.match(line):
                active, current = False, None
            if not active or not line.strip():
                continue
            # Explicit numbered entries, or conservative unnumbered author/year lines.
            starts = bool(start_re.match(line) or (YEAR.search(line) and re.match(r"^\s*[^\W\d_][^,;]{1,60},\s*[^\W\d_]", line)))
            if starts:
                current = {"text": line.strip(), "segments": [record(line.strip(), p["page"], i, line, "reference_entry_line")], "status": "NOT_VALIDATED"}
                found.append(current)
            elif current is not None:
                current["text"] += " " + line.strip()
                current["segments"].append(record(line.strip(), p["page"], i, line, "reference_continuation"))
            else:
                # Preserve unclassified text as a candidate fragment, not invented citation.
                found.append({"text": line.strip(), "segments": [record(line.strip(), p["page"], i, line, "unsegmented_reference_line")], "status": "NOT_VALIDATED"})
    return found


def bibliography(reader):
    pages = source_pages(reader)
    fields = {k: [] for k in (*LABELS, "doi", "isbn", "abstract", "keywords")}
    periods, geography = [], []
    diagnostics = []
    front = {p["page"] for p in pages[:3]}
    in_references = False
    for p in pages:
        if p["status"] not in {"ok", "partial"}:
            continue
        page = p["page"]
        lines = p["text"].splitlines()
        for i, line in enumerate(lines, 1):
            if heading(REFERENCES).match(line):
                in_references = True
            elif heading(r"appendix(?: [a-z0-9]+)?|ilova(?: \d+)?|приложение(?: \d+)?").match(line):
                in_references = False
            if not line.strip():
                continue
            if page in front and not in_references:
                for key, pattern in LABELS.items():
                    m = labeled(pattern).match(line)
                    if m:
                        value = m.group(1).strip()
                        if key == "year":
                            years = YEAR.findall(value)
                            if len(years) != 1:
                                diagnostics.append(f"Ambiguous publication year on page {page}, line {i}")
                                continue
                            value = int(years[0])
                        if key == "document_type":
                            hits = [k for k, pat in TYPES.items() if boundary(pat).search(value)]
                            if len(hits) != 1:
                                diagnostics.append(f"Ambiguous document type on page {page}, line {i}")
                                continue
                            value = hits[0]
                        fields[key].append(record(value, page, i, line, "explicit_label"))
                if i <= 25:
                    # Common title-page forms: initials + surname, copyright year, title-like
                    # archaeological line. Never elevate these to authenticated metadata.
                    if re.fullmatch(r"\s*(?:(?:[^\W\d_]\.\s*){1,3}[^\W\d_][^\W\d_'-]{2,40}|[^\W\d_][^\W\d_'-]{2,40}\s+(?:[^\W\d_]\.\s*){1,3})\s*", line):
                        fields["authors"].append(record(line.strip(), page, i, line, "initials_name_pattern"))
                    years = YEAR.findall(line)
                    if len(years) == 1 and (re.search(r"©|copyright", line, re.I) or re.fullmatch(r"\s*(?:Tashkent|Toshkent|Ташкент|Moscow|Москва|London|Paris|Samarkand|Samarqand|Самарканд)\s*[,—-]?\s*\d{4}\s*", line, re.I)):
                        fields["year"].append(record(int(years[0]), page, i, line, "copyright_or_imprint_year_candidate"))
                    if page == pages[0]["page"] and 4 <= len(line.split()) <= 18 and len(line) <= 180 and line.isupper() and not re.search(r"[:：]|\d{4}", line) and re.search(r"archaeolog|arxeolog|археолог|ancient|qadimgi|древн", line, re.I):
                        fields["title"].append(record(line.strip(), page, i, line, "uppercase_subject_title_candidate"))
                # Standalone genre words on the front pages are weaker type candidates.
                for code, pattern in TYPES.items():
                    if heading(pattern).match(line):
                        fields["document_type"].append(record(code, page, i, line, "standalone_genre_heading"))
                for m in DOI.finditer(line):
                    doi = m.group().rstrip(".,;:")
                    while doi.endswith(")") and doi.count(")") > doi.count("("):
                        doi = doi[:-1]
                    fields["doi"].append(record(doi, page, i, line, "identifier_pattern_unverified"))
                for m in ISBN.finditer(line):
                    value = re.sub(r"[^0-9X]", "", m.group(1).upper())
                    if isbn_valid(value):
                        fields["isbn"].append(record(value, page, i, line, "isbn_checksum_valid_not_verified"))
                    else:
                        diagnostics.append(f"Invalid ISBN checksum on page {page}, line {i}")
                for key, pat in (("abstract", ABSTRACT), ("keywords", KEYWORDS)):
                    m = labeled(pat).match(line)
                    standalone = heading(pat).match(line)
                    if m or standalone:
                        pieces = [m.group(1)] if m else []
                        end = i
                        # Preserve bounded page-local passages; stop at explicit headings.
                        for j in range(i, min(i + (20 if key == "abstract" else 3), len(lines))):
                            following = lines[j]
                            if not following.strip() or re.match(r"^\s*\d+(?:\.\d+)*[.)]?\s+\S", following):
                                break
                            if any(heading(x).match(following) or labeled(x).match(following) for x in (ABSTRACT, KEYWORDS, REFERENCES, r"introduction|kirish|введение|кириш|methods|methodology|results|conclusion|заключение|хулоса", *LABELS.values())):
                                break
                            if key == "keywords" and pieces:
                                break
                            pieces.append(following.strip())
                            end = j + 1
                        if pieces:
                            value = " ".join(pieces)
                            if key == "keywords":
                                value = [w.strip() for w in re.split(r"[,;]", value) if w.strip()]
                            fields[key].append(record(value, page, i, "\n".join(lines[i-1:end]), "explicit_section", end))
            # These are mentions, NOT the publication's definitive geographical/period assignment.
            if not in_references:
                for code, patterns in PERIODS.items():
                    if any(boundary(pat).search(line) for pat in patterns):
                        periods.append(record(code, page, i, line, "controlled_vocabulary_mention"))
                for level, places in GEO.items():
                    for place, patterns in places.items():
                        if any(boundary(pat).search(line) for pat in patterns):
                            item = record(place, page, i, line, "gazetteer_mention")
                            item["level"] = level
                            geography.append(item)
    fields = {k: unique(v) for k, v in fields.items()}
    for key in ("authors", "title", "year", "document_type"):
        explicit = [value for value in fields[key] if value["method"] == "explicit_label"]
        if explicit:
            fields[key] = explicit
    for key in ("title", "year", "document_type", "journal", "publisher"):
        if len({str(x["value"]).casefold() for x in fields[key]}) > 1:
            diagnostics.append(f"Conflicting candidates: {key}")
    missing = [k for k, values in fields.items() if not values]
    return {
        "schema_version": 1,
        "source_name": reader.get("source_name"),
        "source_sha256": reader["source_sha256"],
        "page_number_basis": reader["page_number_basis"],
        "reader_status": reader.get("status", "unknown"),
        "status": "NOT_VALIDATED",
        "extraction_status": "partial" if reader.get("status") != "ok" or any(p["status"] != "ok" for p in pages) else "processed",
        "metadata_candidates": fields,
        "unresolved_fields": missing,
        "period_mentions": periods,
        "geography_mentions": geography,
        "reference_candidates": references(pages),
        "diagnostics": diagnostics,
        "limitations": ["Candidate extraction only, no citation/index registry verification", "Front-page label rules can miss unlabeled or damaged metadata", "Gazetteer mentions are not confirmed historical or spatial classifications", "Bibliography segmentation is heuristic; page lines are extracted text lines"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader_json", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.suffix.lower() != ".json" or output.exists() or output == args.reader_json.resolve():
        parser.error("Output must be a new .json file")
    raw = args.reader_json.read_bytes()
    result = bibliography(json.loads(raw))
    result["reader_report_sha256"] = hashlib.sha256(raw).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Candidates (NOT_VALIDATED) -> {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
