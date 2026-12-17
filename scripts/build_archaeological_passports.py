"""Generate a read-only 220-site evidence ledger from the archived VMQ register.

The PDF text is spatially lossy: candidate matches are NOT confirmations.
No canonical site attributes are modified. Only independently reviewed rows
may be confirmed. Dates refer to the listed object, not occupation bounds.
"""
import argparse
import csv
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

VMQ_URL = "https://www.lex.uz/acts/-4543266?ONDATE=13.05.2026+00"
ARCHIVE_SHA256 = "6fa9655d8dc0399a8363b1bb9e5a1715e6d09f11e8c4da5c6daf51a8387f63ea"
REGION_PAGES = {2:"Qoraqalpogʻiston Respublikasi",34:"Andijon viloyati",76:"Buxoro viloyati",142:"Jizzax viloyati",180:"Qashqadaryo viloyati",334:"Navoiy viloyati",372:"Namangan viloyati",397:"Samarqand viloyati",557:"Surxondaryo viloyati",616:"Sirdaryo viloyati",624:"Toshkent viloyati",695:"Fargʻona viloyati",748:"Xorazm viloyati",772:"Toshkent shahri"}
REGION_UNITS = {
    "fergana_valley":["Andijon","Namangan","Fargʻona"],
    "tashkent_oasis":["Toshkent"],"ustrushana":["Jizzax","Sirdaryo","Samarqand"],
    "samarkand_zarafshan":["Samarqand"],"qashqadaryo":["Qashqadaryo"],
    "bukhara_lower_zarafshan":["Buxoro"],"navoi_nurota_karmana":["Navoiy"],
    "surkhandarya_north_bactria":["Surxondaryo"],"khorezm_lower_amudarya":["Xorazm","Qoraqalpogʻiston"],
    "lower_syrdarya_tagisken":[]}
# Explicit search spellings, not accepted aliases until reviewed.
SEARCH_VARIANTS = {3:["Chilhujra","Chilxujra","Chilxoʻjra"],6:["Dalvarzin tepa"],7:["Sopollitepa","Sopolli tepa","Sopollitepa manzilgohi"],8:["Mizdaxkon","Mizdahkan","Mizdaxkan"],11:["Adamli qalʼa","Adamli"],16:["Aqchaxon qalʼa","Aqchaxan qalʼa"],19:["Ayazqalʼa","Ayozqalʼa","Ayazqalʼa 1","Ayazqalʼa 2","Ayazqalʼa 3"],24:["Bolalik tepa"],27:["Boʻston VI","Boʻston 6"],33:["Chor Bakr","Chorbakr","Chor Bakr majmuasi"],37:["Dalvarzin tepa"],49:["Fayoz tepa buddizm ibodatxonasi","Fayoz tepa"],52:["Guldursun","Guldursun qalʼa","Katta Guldursun"],59:["Hammom qoldiqlari","Karvonsaroy va Hammom qoldiqlari"],67:["Jarqoʻton","Jarkutan","Jarqoʻton-2","Jarqoʻton-3","Jarqoʻrton-1"],73:["Jonbos IV","Jonbos 4"],78:["Kampir tepa"],83:["Kindiktepa"],84:["Kofirqalʼa"],85:["Kojtepa","Qoʻjtepa"],90:["Koʻlbuloq"],93:["Kugaittepa","Qoʻgʻaytepa"],102:["Afrosiyob"],103:["Ming oʻrik"],112:["Mugʻtepa","Koson shahristoni"],124:["Eski Termiz","Termiz shahristoni"],126:["Omonqoʻton gʻori"],146:["Sarmishsoy"],147:["Shahruhiya","Shohruxiya","Shoxruxiya"],158:["Siypantosh"],171:["Teshik qalʼa","Yerikli qala"],172:["Teshiktosh","Teshik tosh"],182:["Tuproqqalʼa","Toproqqalʼa","Tuproqqala harobasi","Tuproqqalʼa shaharchasi"],190:["Varaxsha","Varakhsha","Varaxsho shaxristoni","Varaxsho qoʻrgʻoni"],191:["Vardonze","Vardanza","Vardonze qoʻrgʻon"],198:["Yakka porson"],213:["Zarautsoy","Zarautsoy qoyatosh rasmlari","Zarautsoydagi qoyatosh rasmlari"],218:["Myk","Mik","Miq qalʼasi"],219:["Kuloltepa","Kulal tepa"],220:["Sariqtepa"]}
# Documented names/components located on a final manual pass of the archived text.
# Component spellings are search keys only, never automatic identity approvals.
SEARCH_VARIANTS.update({
    8:["Mizdaxkon","Mizdahkan","Mizdaxkan","Mizdakhan","Gyaurqalʼa"],
    21:["Baraktam-1 (haoʻli)","Baraktam-2 (haoʻli)"],
    30:["Chigʻatoy Oqtepa"],
    33:["Chor Bakr","Chorbakr","Chor Bakr majmuasi","Nasriddinxoja xazira (Chor Bakr majmuasi)","Podshooyim xazirasi (Chor Bakr majmuasi)","Minora (Chor Bakr majmuasi)"],
    41:["Mavlono Orif Degaroniy","Mavlono Orif Degaroniy majmuasi"],
    49:["Fayoz tepa buddizm inshooti","Fayoz tepa buddizm ibodatxonasi","Fayoz tepa"],
    52:["Guldursin","Katta Guldursin","Kichik Guldursin"],
    102:["Afrosiyob qalʼasi","Afrosiyob"],
    124:["Eski Termiz","Termiz shahristoni"],
    144:["Sartepa"],
    175:["Qorabogʻish Toshtepa-jingirtepa","Toshtepa-jingirtepa"],
    194:["Xolchayontepa","Xolchayontepa-1","Xolchayontepa-2","Xolchayon qalʼa devori"],
    198:["Yakka porsan"],
    211:["Qalʼai Zahoki-Maron tepa"],
    218:["Miqqalʼasi va hududi","Miq qalʼasi","Myk","Mik"]
})
CAT_RE = re.compile(r"(Arxeologiya yodgorliklari|Arxitektura yodgorliklari|Monumental san[ʻʼ‘’']at yodgorliklar[i]?|Diqqatga sazovor joylar)",re.I)
DIST_RE = re.compile(r"([A-Zʻʼ][\wʻʼ‘’'-]*(?: [A-Zʻʼ][\wʻʼ‘’'-]*){0,2} (?:tumani|shahri|shahar))\s*$")
# Split only an integer label with period followed by whitespace, not decimal or house identifiers.
ENTRY_RE = re.compile(r"(?<![\w/.-])(\d{1,4})\s*\.\s+(?=[A-ZʻʼА-ЯЁ“])")
DATE_RE = re.compile(r"(?<!\w)(?:[Mm]il\s*\.\s*(?:avv\s*\.?)?|[Ee]r\s*\.\s*avv\s*\.?|[Ee]ramizdan avvvalgi|[Aa]niqlanmagan|[Nn]o[ʼʻ‘’']?ma[ʼʻ‘’']?lum|(?:[Ii]lk|[Ss]o[ʻʼ‘’']nggi|[Oo][ʻʼ‘’']rta|[Kk]echki|[Aa]ntik|[Bb]ronza|[Tt]emir|[Nn]eolit|[Pp]aleolit|[Mm]ezolit|[Ee]neolit|[Xx]alkolit)\s+(?:davr\w*|antik|o[ʻʼ‘’']rta|asr\w*|paleolit|neolit|mezolit)|[IVXLCDM]+(?=\s*(?:[-–—,]|asr|mil\s*\.))|\d{3,4}\s*(?=[-–— ]*(?:\d{3,4}\s*[-–— ]*)?yil))")
ADDRESS_RE = re.compile(r'(?<=\s)[“"«]|(?<=\s)(?:[A-Z][\wʻʼ‘’\-]+\s+(?:qishloq\w*|shahar\w*|ko[ʻʼ‘’]cha\w*|MFY|QFY|OFY|aholi))')
OWN_RE=re.compile(r'\b(?:Davlat mulki|Xususiy mulk|Ko[ʻʼ‘’]chmas mulkka|Fuqarolar? mulki|Mulk huquqi|Oldingi tahrirga qarang)\b')
def norm(s):
    s=unicodedata.normalize("NFKC",s).casefold().translate(str.maketrans("", "", "ʻʼ‘’'`´"))
    return "".join(c for c in s if c.isalnum())
def tidy(t): return " ".join(t.split())
def base(s): return tidy(s.split("(")[0])
def strip_suffix(s):
    for suffix in ("shahristoni","shahriston","qadimiymanzilgohi","qadimiymanzilgohi","tepaligi","yodgorligi","qorgon","qorgoni","qalasi","qalasi","harobasi","shaxristoni","majmuasi"):
        if s.endswith(suffix) and len(s)>len(suffix)+4:
            return s[:-len(suffix)]
    return s
def page_text(raw):
    for m in re.finditer(r"=== PAGE (\d+) / 807 ===\n(.*?)(?=\n=== PAGE |\Z)",raw,re.S):
        page=int(m.group(1))
        if page<2: continue
        text=m.group(2).split("https://www.lex.uz")[0]
        text=re.sub(r"^846-сон.*\n","",text)
        text=re.sub(r"^16/12/26[^\n]*\n","",text)
        # Keep numbered objects and inter-page continuations. Strip legal preamble
        # only when a new region begins.
        if page in REGION_PAGES:
            pos=text.find("T/r Obyekt")
            if pos>=0:
                text=text[pos:]
                text=re.sub(r"^T/r Obyekt toʻliq nomi Obyekt davri Obyekt manzili\s*(?:Koʻchmas mulkka boʻlgan [xh]uquq\s*)?","",text)
        yield page,text
def parse_rows(raw):
    # Concatenate page bodies; row numbers can precede a page break.
    chunks=[]; offsets=[]; j=0
    for p,t in page_text(raw):
        offsets.append((j,p)); chunks.append(t+"\n"); j+=len(t)+1
    text="".join(chunks)
    import bisect
    starts=[a for a,p in offsets]
    page_at=lambda pos: offsets[bisect.bisect_right(starts,pos)-1][1]
    matches=list(ENTRY_RE.finditer(text)); region=district=category=""
    rows=[]; previous=0
    for i,m in enumerate(matches):
        page=page_at(m.start())
        r=REGION_PAGES[max(p for p in REGION_PAGES if p<=page)]
        if r!=region: region=r; district=category=""
        # A category heading before the number can mark a district transition.
        before=text[previous:m.start()]
        cats=list(CAT_RE.finditer(before))
        if cats:
            for c in cats:
                d=DIST_RE.search(before[:c.start()])
                if d:
                    district=tidy(d.group(1))
                    district=re.sub(r"^.*\b(?:MFY|OFY|QFY|QFY,|aholi)\s+","",district)
                    district=re.sub(r"^.*(?:xoʻjaligi|xoʻjaligi)\s+","",district)
                category=c.group(1)
        previous=m.end()
        row=tidy(text[m.end():matches[i+1].start() if i+1<len(matches) else len(text)])
        row=CAT_RE.split(row)[0]
        row=OWN_RE.split(row)[0]
        md=DATE_RE.search(row)
        if not md: continue
        name=row[:md.start()].strip(" ,;.")
        if not name or len(name)>170: continue
        rest=row[md.start():]
        ma=ADDRESS_RE.search(rest)
        period=rest[:ma.start()].strip(" ,;.") if ma else rest
        address=rest[ma.start():].strip() if ma else ""
        # When address is unquoted, separate after the final century/day marker.
        date_end=re.match(r"(?is)^((?:mil\s*\.\s*(?:avv\s*\.\s*)?|[IVXLCDM ,—–\-.]|va |asrdan |asrlar, |asr, |mil\. |mil\.avv\. |[0-9]){1,100}(?:asrgacha|asrlar|asr|yillar|yil)(?:\s+(?:oxiri|boshi|o[ʻʼ‘’]rtalari))?)(?:\s+)(.+)$",period)
        if date_end and len(date_end[1])<120: period=date_end[1]; address=tidy(date_end[2]+" "+address)
        elif re.match(r"(?i)^Aniqlanmagan\s+",period):
            extra=period[len("Aniqlanmagan"):].strip(); period="Aniqlanmagan"; address=tidy(extra+" "+address)
        if len(period)>160: period=""
        # District headings may be appended after last row. They are not addresses.
        address=DIST_RE.sub("",address).strip()
        if len(address)>300: address=""
        rows.append(dict(page=page,entry=m.group(1),official_name=name,period_text=period,address=address,
                         region=region,district=district,category=category,
                         extract_note="Text extraction; verify page and district/period/address before promotion."))
    return rows

ROM={"I":1,"V":5,"X":10,"L":50,"C":100}
def roman(s):
    if not re.fullmatch(r"I{1,3}|IV|V(?:I{0,3})|IX|X(?:I{0,3}|IV|V(?:I{0,3})|IX)|XX(?:I{0,3})",s): return None
    return sum(-ROM[c] if i+1<len(s) and ROM[c]<ROM[s[i+1]] else ROM[c] for i,c in enumerate(s))

def century_interval(text):
    # Conservative: bare Roman CE centuries and explicitly BCE single-interval
    # only; discontinuities and mixed ambiguous dating are left in original form.
    t=tidy(text).strip(".")
    explicit=re.fullmatch(r"mil\s*\.\s*avv\s*\.\s*([IVX]+)\s*asrdan\s*[-–—]\s*mil\s*\.\s*([IVX]+)\s*asrgacha",t,re.I)
    if explicit:
        a,b=[roman(x.upper()) for x in explicit.groups()]
        if a and b: return -100*a,100*b
    m=re.fullmatch(r"([IVX]+)(?:\s*[-–—]\s*([IVX]+))?\s+asr(?:lar)?",t)
    if m:
        a=roman(m[1]); b=roman(m[2] or m[1])
        if a and b and a<=b:return (a-1)*100+1,b*100
    m=re.fullmatch(r"mil\s*\.\s*avv\s*\.\s*([IVX]+)(?:\s*[-–—]\s*([IVX]+))?\s+asr(?:lar)?",t,re.I)
    if m:
        a=roman(m[1].upper()); b=roman((m[2] or m[1]).upper())
        if a and b and a>=b:return -a*100,-((b-1)*100+1)
    return None

def write_csv(path, rows):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)

def build(sites,legacy,reviewed,raw,out,external=None,admin=None):
    assert len(sites)==len(legacy)==220
    assert len({s["site_id"] for s in sites})==220
    previous={int(x["site_id"]):x for x in reviewed}
    registry=parse_rows(raw)
    index=defaultdict(list)
    for row in registry:
        for name in sorted({norm(row["official_name"]),norm(base(row["official_name"])),strip_suffix(norm(row["official_name"]))}):
            index[name].append(row)
    result=[]; candidates=[]
    external=external or []
    evidence_by_id=defaultdict(list)
    for item in external:evidence_by_id[int(item["legacy_site_id"])].append(item)
    legacy_by_id={l["site_id"]:l for l in legacy}
    admin_by_id={r["site_id"]:r for r in (admin or [])}
    if admin is None or len(admin)!=220 or set(admin_by_id)!={s["site_id"] for s in sites}:raise ValueError("Administrative point screen must have exactly the canonical 220 IDs")
    def admin_norm(x):
        return norm(x).replace("toshkentsh","toshkentshahri") if x=="Toshkent sh." else norm(x)
    assert len(legacy_by_id)==220
    for s in sites:
        l=legacy_by_id[int(s["site_id"].split("_")[-1])]
        n=int(s["site_id"].split("_")[-1])
        assert n==l["site_id"] and s["name"]==l["name"] and (s["lat"],s["lon"])==(l["lat"],l["lon"])
        name=s["name"]
        names=[base(name),name]+SEARCH_VARIANTS.get(n,[])
        # Parentheses without a place/period may be an alternate name; search only.
        par=re.search(r"\(([^()]*)\)",name)
        if par and not re.search(r"viloyati|tumani|vohasi|vodiysi|asr|Surxondaryo|Samarqand|Xorazm|Sherobod|Ustrushona|saroy|qadimiy shahar",par[1],re.I):
            names.append(par[1])
        units=([s["region_id"]] if s.get("region_id") else [])+s.get("candidate_region_ids",[])
        region_prefixes={norm(x) for u in units for x in REGION_UNITS.get(u,[])}
        ap=admin_by_id.get(s["site_id"],{})
        if ap and (float(ap["latitude"]),float(ap["longitude"]))!=(s["lat"],s["lon"]):raise ValueError("Administrative screen coordinate mismatch")
        if ap.get("region_screen_status")=="SINGLE_INTERIOR":
            point_region=admin_norm(ap["point_region"])
        else:point_region=""
        found={}
        for q in names:
            nq=norm(q)
            for k in sorted({nq,strip_suffix(nq)}):
                for r in index.get(k,[]):
                    key=(r["page"],r["entry"])
                    score=3 if nq==norm(r["official_name"]) else 2 if nq==norm(base(r["official_name"])) else 1
                    compatible=(admin_norm(r["region"])==point_region) if point_region else any(norm(r["region"]).startswith(x) for x in region_prefixes) if region_prefixes else None
                    if not r["category"].lower().startswith(("arxeologiya","arxitektura","diqqatga")): score-=1
                    item=dict(site_id=s["site_id"],**r,search_name=q,name_match_score=score,
                              coarse_region_screen="compatible" if compatible else "outside_candidate_regions" if compatible is False else "unknown",
                              point_region_screen_basis="OSM-derived polygon" if point_region else "coarse geographic candidates",
                              point_district_screen=("compatible" if norm(r["district"])==norm(ap["point_district"]) else "different_or_unparsed") if ap.get("district_screen_status")=="SINGLE_INTERIOR" else "not_available")
                    if key not in found or score>found[key]["name_match_score"]:found[key]=item
        possible=sorted(found.values(),key=lambda x:(x["coarse_region_screen"]=="compatible",x["name_match_score"]),reverse=True)
        for x in possible:candidates.append(x)
        review=previous.get(n)
        if review and review["match_status"]=="confirmed_name_and_context":
            chosen={k:review.get(k,"") for k in ("official_name","region","district","period_text","address","property_rights")}
            chosen.update(page=review["source_page"],entry=review["source_entry_number"],category="")
            status="REVIEWED_NAME_CONTEXT"
            note="Existing human-reviewed VMQ record; coordinates not independently validated."
        else:
            local=[a for a in possible if a["coarse_region_screen"]=="compatible" and a["name_match_score"]>=1]
            top=[a for a in local if a["name_match_score"]==max((k["name_match_score"] for k in local),default=0)]
            district_top=[a for a in top if a["point_district_screen"]=="compatible"]
            if district_top:top=district_top
            chosen=top[0] if len(top)==1 else {}
            status="SINGLE_SCREENED_CANDIDATE" if chosen else "MULTIPLE_OR_UNSCREENED_CANDIDATES" if possible else "NO_NAME_MATCH"
            note="Name and coarse archaeological geography only; not verified identity. Review original page and independent location."
        # Explicit source/registry clashes override automated single-name selection.
        if n in {3,31}:
            chosen={};status="SOURCE_IDENTITY_CONFLICT"
            note="UNESCO 6649 names the Pop settlement Chilhujra/Chillamozortepa; ID 031 coordinates match that source while VMQ Quva name match conflicts. ID 003 must be distinguished from it."
        if n in {8,21,33,41,52,194} and possible:
            chosen={};status="COMPLEX_COMPONENT_REVIEW"
            note="Whole-site identity may differ from one or more listed components; compare the source and VMQ rows before merging."
        if n==102:
            chosen={};status="SOURCE_IDENTITY_CONFLICT"
            note="Maracanda is a historical name for ancient Samarkand; relationship with ID 004 Afrosiyob needs explicit extent review, not automatic deduplication."
        if n in {14,86}:
            chosen={};status="SOURCE_IDENTITY_CONFLICT"
            note="Existing canonical identity review: "+s["identity_review"]["note"]["en"]
        date=century_interval(chosen.get("period_text") or "")
        source=s.get("classification_source") or {}
        chronology=s.get("occupation_chronology") or {}
        phase_refs=[]
        for phase in chronology.get("phases",[]):
            psource=phase.get("source") or {}
            if psource.get("url"):phase_refs.append(psource["url"])
        external_rows=evidence_by_id[n]
        coordinate_refs=[]
        for item in external_rows:
            if item.get("source_lat") is not None and item.get("source_lon") is not None:
                distance=haversine(s["lat"],s["lon"],item["source_lat"],item["source_lon"])
                item["distance_km"]=round(distance,3)
                coordinate_refs.append(item)
        extstatus="NO_COMPARED_COORDINATES"
        if coordinate_refs: extstatus="WITHIN_1KM" if all(x["distance_km"]<=1 for x in coordinate_refs) else "SOURCE_DISCREPANCY_REVIEW" if any(x["distance_km"]>1 for x in coordinate_refs) else extstatus
        if any(x.get("coordinate_note") for x in external_rows) and not coordinate_refs:extstatus="SOURCE_COORDINATE_FORMAT_REVIEW"
        result.append(dict(site_id=s["site_id"],legacy_site_id=n,site_name_uz=name,site_name_en=next((x["source_name"] for x in external_rows if x["source_name"] and n not in {3,6,14,35,38,86,102}),name),
            latitude=s["lat"],longitude=s["lon"],coordinate_status="CANONICAL_UNCHANGED_UNVERIFIED",
            original_type=s.get("type",""),original_source=s.get("source",""),verified_geo_unit=s.get("region_id") or "",
            candidate_geo_units=";".join(s.get("candidate_region_ids",[])),geo_classification_status=s.get("classification_status",""),
            geo_source=source.get("url",""),chronology_status=chronology.get("status",""),chronology_sources=";".join(sorted(set(phase_refs))),
            match_status=status,register_candidate_count=len(possible),official_name_candidate=chosen.get("official_name",""),
            region_candidate=chosen.get("region",""),district_candidate=chosen.get("district",""),
            address_candidate=chosen.get("address",""),register_category=chosen.get("category",""),
            register_period_original=chosen.get("period_text",""),listed_date_start_ce=date[0] if date else "",
            listed_date_end_ce=date[1] if date else "",occupation_start_ce="",occupation_end_ce="",
            property_rights=chosen.get("property_rights") or "",register_page=chosen.get("page",""),
            register_entry=chosen.get("entry",""),register_source_url=VMQ_URL if chosen else "",
            coordinate_note=note,confidence="reviewed_name_context" if status.startswith("REVIEWED") else "candidate_only" if possible else "unresolved",
            name_translation_note="Source-reported name where available; otherwise proper name preserved. Not a verified alternative identity.",
            independent_source_status="record-level source found" if external_rows else "existing citations only" if source or phase_refs else "pending",
            source_reported_names=";".join(sorted({x["source_name"] for x in external_rows if x["source_name"]})),
            independent_source_urls=";".join(sorted({x["url"] for x in external_rows})),
            independent_source_regions=";".join(sorted({x["source_region"] for x in external_rows if x["source_region"]})),
            alternative_names_search_only=";".join(SEARCH_VARIANTS.get(n,[])),
            coordinate_comparison_status=extstatus,source_distances_km=";".join(str(x["distance_km"]) for x in coordinate_refs),
            portal_status="no record-level export verified",caal_status="public location detail limited; record-level check pending",
            review_notes_en="Existing review only" if status.startswith("REVIEWED") else "Candidate or unresolved: do not promote without independent identification",
            review_notes_uz="Avvalgi manba va kontekst tekshiruvi; koordinata alohida tasdiqlanmagan." if status.startswith("REVIEWED") else "Nomzod yoki ochiq masala; mustaqil joylashuv tekshiruvisiz tasdiqlanmaydi.",
            point_region=ap.get("point_region",""),point_region_status=ap.get("region_screen_status","NOT_RUN"),point_district=ap.get("point_district",""),point_district_status=ap.get("district_screen_status","NOT_RUN"),
            microclimate_use="REVIEW_COORDINATE_BEFORE_DEM" if extstatus in {"SOURCE_DISCREPANCY_REVIEW","SOURCE_COORDINATE_FORMAT_REVIEW"} or status in {"SOURCE_IDENTITY_CONFLICT","COMPLEX_COMPONENT_REVIEW"} or ap.get("region_screen_status") in {"OUTSIDE_POLYGONS","BORDER_REVIEW","OVERLAP_REVIEW"} or n==167 else "REFERENCE_CONCORDANT_SCREEN_ONLY" if extstatus=="WITHIN_1KM" else "CANONICAL_POINT_ONLY_NOT_INDEPENDENTLY_VALIDATED"))
    # Never promote duplicate proposed register identities.
    groups=defaultdict(list)
    for r in result:
        if r["register_page"]: groups[(r["region_candidate"],r["register_page"],str(r["register_entry"]))].append(r)
    for group in groups.values():
        if len(group)>1:
            for r in group:
                r["coordinate_note"]+=" Shared register entry with "+", ".join(x["site_id"] for x in group if x is not r)+"."
                if r["match_status"]=="SINGLE_SCREENED_CANDIDATE":r["match_status"]="SHARED_ENTRY_REVIEW";r["microclimate_use"]="REVIEW_COORDINATE_BEFORE_DEM"
    for row in result:
        if row["match_status"]=="SHARED_ENTRY_REVIEW":row["microclimate_use"]="REVIEW_COORDINATE_BEFORE_DEM"
    out.mkdir(parents=True,exist_ok=True)
    write_csv(out/"passports.csv",result);write_csv(out/"register_candidates.csv",candidates)
    if external:
        for x in external:x.setdefault("distance_km","")
        write_csv(out/"independent_evidence.csv",external)
    summary={"sites":len(result),"register_parsed_rows":len(registry),"matches":dict(Counter(r["match_status"] for r in result)),
             "sites_with_register_candidates":sum(r["register_candidate_count"]>0 for r in result),
             "candidate_rows":len(candidates),"listed_date_intervals":sum(r["listed_date_start_ce"]!="" for r in result),
             "verified_geo_unit":sum(bool(r["verified_geo_unit"]) for r in result),
             "existing_chronology_sources":sum(bool(r["chronology_sources"]) for r in result),
             "ownership_reviewed":sum(bool(r["property_rights"]) for r in result),
             "register_sha256":hashlib.sha256(raw.encode()).hexdigest(),
             "canonical_coordinates_changed":0,"independent_evidence_sites":len(evidence_by_id.keys() & {int(x["legacy_site_id"]) for x in external}),"independent_coordinate_compared_sites":sum(bool(r["source_distances_km"]) for r in result),
             "region_point_screen":dict(Counter(r["point_region_status"] for r in result)),
             "district_point_screen":dict(Counter(r["point_district_status"] for r in result)),
             "coordinate_comparison":dict(Counter(r["coordinate_comparison_status"] for r in result)),
             "dem_dispositions":dict(Counter(r["microclimate_use"] for r in result)),
             "sites_without_register_candidates":sum(r["register_candidate_count"]==0 for r in result),
             "staging_audit_status":"COMPLETE_220_DISPOSITIONS",
             "production_identity_validation":"NOT_COMPLETE"}
    (out/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return summary

def haversine(lat1,lon1,lat2,lon2):
    a,b,c,d=map(math.radians,(lat1,lon1,lat2,lon2))
    t=math.sin((c-a)/2)**2+math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2
    return 6371.0088*2*math.asin(math.sqrt(min(1,t)))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--sites",type=Path,required=True)
    p.add_argument("--legacy",type=Path,required=True)
    p.add_argument("--reviewed",type=Path,required=True)
    p.add_argument("--register",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--external",type=Path,required=True)
    p.add_argument("--admin",type=Path,required=True)
    a=p.parse_args()
    raw=a.register.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=ARCHIVE_SHA256:
        raise ValueError("Archived register hash mismatch; review new source before use")
    with a.admin.open(encoding="utf-8") as f: admin=list(csv.DictReader(f))
    print(json.dumps(build(json.loads(a.sites.read_text()),json.loads(a.legacy.read_text())["sites"],
      json.loads(a.reviewed.read_text())["records"],raw.decode(),a.out,json.loads(a.external.read_text()),admin),ensure_ascii=False,indent=2))

if __name__=="__main__":main()
