#!/usr/bin/env python3
"""Build the LI.130 sourced in-field candidate pool from published international classifications.

    python3 tools/build_standard_candidates.py --fetch DIR      # download each source into DIR (records the URL actually fetched)
    python3 tools/build_standard_candidates.py --src DIR        # parse DIR and write the pool and its source manifest

Outputs `data/library/li130/standard_candidates.jsonl` (one candidate per classification entry: id, label, description, standard,
code, edition, source_url, field, standard_parent (the entry's parent in the standard's own hierarchy), and the diagnostic `keyword_parents` and `near_existing`) and `standard_sources.json`
(per source: the URL fetched, HTTP status, SHA-256, edition and the phrases that confirmed it is the classification named).

Descriptions are the classification's own text (ISCO-08 definitions, ISCED-F 2013 field descriptions, SHA 2011 function
descriptions) where it has one, else a plain statement of the entry's place in the classification. No statistics are written.
An entry whose label equals an existing card's label (after normalisation) is dropped; a close match is kept with the card ids in
`near_existing` (alias candidates, diagnostic). The refinement builder shows runners the standard, code, standard_parent and description only:
keyword_parents and near_existing are keyword guesses from our own cards and would anchor the runner's choice of coarse parents.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage.render.basemap import load_all_cards  # noqa: E402

OUT = ROOT / "data/library/li130/standard_candidates.jsonl"
MANIFEST = ROOT / "data/library/li130/standard_sources.json"
UIS = "https://www.uis.unesco.org/sites/default/files/medias/fichiers/2025/04/"

# name -> (standard, file, URL requested, edition, phrases that must occur in the fetched text)
SOURCES = {
    "isced2011": ("ISCED 2011", "isced2011.pdf", UIS + "international-standard-classification-of-education-isced-2011-en.pdf",
                  "ISCED 2011, UNESCO Institute for Statistics, 2012 (UIS/2012/INS/10/REV), English edition",
                  ["International Standard Classification of Education", "ISCED 2011", "Early childhood educational development", "Doctoral or equivalent level"]),
    "iscedf2013": ("ISCED-F 2013", "iscedf2013.pdf",
                   UIS + "international-standard-classification-of-education-fields-of-education-and-training-2013-detailed-field-descriptions-2015-en.pdf",
                   "ISCED Fields of Education and Training 2013 (ISCED-F 2013): Detailed field descriptions, UNESCO Institute for Statistics, 2015",
                   ["Fields of education and training 2013 (ISCED-F 2013)", "Training for pre-school teachers", "List of possible codes"]),
    "isco08": ("ISCO-08", "isco08_defs.xlsx", "https://www.ilo.org/ilostat-files/ISCO/newdocs-08-2021/ISCO-08/ISCO-08%20EN%20Structure%20and%20definitions.xlsx",
               "ISCO-08, International Standard Classification of Occupations, ILO, English structure and definitions (ILOSTAT file, 2021 documents)",
               ["ISCO 08 Code", "Early Childhood Educators", "University and Higher Education Teachers"]),
    "cofog": ("COFOG", "cofog.txt", "https://unstats.un.org/unsd/classifications/Econ/Download/In%20Text/COFOG_English_structure.txt",
              "COFOG, Classification of the Functions of Government, UN Statistics Division structure file; the standard is published as UN Series M No. 84 (ST/ESA/STAT/SER.M/84), see https://unstats.un.org/unsd/classifications/Family/Detail/4",
              ["General public services", "Pre-primary and primary education", "Family and children"]),
    "ford": ("FORD (Frascati 2015)", "frascati2015.pdf",
             "https://www.oecd.org/content/dam/oecd/en/publications/reports/2015/10/frascati-manual-2015_g1g57dcb/9789264239012-en.pdf",
             "Frascati Manual 2015: Guidelines for Collecting and Reporting Data on Research and Experimental Development, OECD Publishing, 2015 (Table 2.2, Fields of R&D classification)",
             ["Frascati Manual 2015", "Fields of R&D classification", "Humanities and the arts"]),
    "fcs": ("UNESCO FCS 2009", "fcs2009.pdf", "https://unstats.un.org/unsd/statcom/doc10/BG-FCS-E.pdf",
            "The 2009 UNESCO Framework for Cultural Statistics, UNESCO Institute for Statistics, as UN Statistical Commission 41st session background document (2010)",
            ["2009 UNESCO Framework for Cultural Statistics", "Performance and Celebration", "Intangible Cultural Heritage"]),
    "sha": ("SHA 2011", "sha2011.pdf", "https://ec.europa.eu/eurostat/documents/3859598/7985806/KS-05-19-103-EN-N.pdf",
            "A System of Health Accounts 2011: Revised edition, OECD, Eurostat and WHO, OECD Publishing, 2017 (Eurostat KS-05-19-103 copy)",
            ["A System of Health Accounts 2011", "Curative care", "Preventive care"]),
}

DEFAULT_PARENT = {"education": "c.school_education", "policy_governance": "c.public_administration", "health": "c.medical_care",
                  "academia": "c.higher_education", "science": "c.science_research_work", "arts": "c.visual_arts",
                  "early_childhood": "c.early_childhood_education"}
FIELD_SECTORS = {"education": {"s.learning"}, "policy_governance": {"s.public"}, "health": {"s.self_care", "s.family"},
                 "academia": {"s.science", "s.learning"}, "science": {"s.science"}, "arts": {"s.leisure", "s.public"},
                 "early_childhood": {"s.learning", "s.family", "s.self_care", "s.leisure"}}
STOP = set("a an and the of for in on to or with by at as from other not elsewhere classified further defined general services service "
           "programmes programme education training work works workers worker".split())


# ---------------------------------------------------------------- fetch

def fetch(dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    log = {}
    for name, (std, fname, url, *_rest) in SOURCES.items():
        out = dst / fname
        w = subprocess.run(["curl", "-sSL", "-m", "240", "-A", "Mozilla/5.0", "-o", str(out), "-w", "%{http_code} %{url_effective}", url],
                           capture_output=True, text=True, check=False).stdout.split(" ", 1)
        log[name] = {"http_status": int(w[0]), "fetched_url": w[1].strip()}
    (dst / "fetch_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    print(json.dumps(log, indent=1))


def pdf_text(path: Path) -> str:
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout


# ---------------------------------------------------------------- helpers

def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def toks(s: str) -> set[str]:
    return {t[:-1] if t.endswith("s") and len(t) > 3 else t for t in norm(s).split() if t not in STOP and len(t) > 2}


def first_sentences(text: str, limit: int = 300) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    out = ""
    for s in re.split(r"(?<=[.;])\s+", text):
        if out and len(out) + len(s) + 1 > limit:
            break
        out = f"{out} {s}".strip()
        if len(out) >= limit * 0.6:
            break
    return out[:limit + 80]


def slug(s: str, n: int = 28) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:n].strip("_")


def row(std_key: str, code: str, label: str, description: str, field: str, extra_code_prefix: str = "") -> dict:
    std = SOURCES[std_key][0]
    return {"id": f"new.std_{std_key}_{code.replace('.', '_').replace(' ', '_').lower()}_{slug(label, 24)}", "label": label,
            "description": description, "standard": std, "code": code, "edition": SOURCES[std_key][3], "source_url": SOURCES[std_key][2],
            "field": field, "kind": "li130_standard_candidate"}


# ---------------------------------------------------------------- ISCO-08

ISCO_FIELD = {}
for f, codes in {
    "early_childhood": "2342 5311",
    "education": "2320 2330 2341 2351 2352 2353 2354 2355 2356 2359 1345 5312 2424",
    "academia": "2310 2631 2632 2633",
    "health": "1342 2211 2212 2221 2222 2230 2240 2261 2262 2263 2264 2265 2266 2267 2269 2634 2635 3211 3212 3213 3214 3221 3222 3230 3251 "
              "3252 3253 3254 3255 3256 3257 3258 3259 3412 5321 5322 5329",
    "policy_governance": "1111 1112 1113 1114 1213 2422 2611 2612 2619 3411 3351 3352 3353 3354 3355 3359 5411 5412 5413 5419",
    "science": "2111 2112 2113 2114 2120 2131 2133 3111 3141",
    "arts": "2161 2162 2163 2165 2166 2621 2622 2641 2642 2643 2651 2652 2653 2654 2655 2656 2659 3431 3432 3433 3435 7312 7313 7314 7315 7316 7317",
}.items():
    for c in codes.split():
        ISCO_FIELD[c] = f


ISCO_MINOR: dict[str, str] = {}


def isco_cells(path: Path) -> list[tuple]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True)
    ws = wb[wb.sheetnames[0]]
    return [r for r in ws.iter_rows(values_only=True)]


def isco_rows(path: Path) -> list[dict]:
    out = []
    for r in isco_cells(path)[1:]:
        if str(r[0]) == "3":
            ISCO_MINOR[str(r[1])] = str(r[2]).strip()
        f = ISCO_FIELD.get(str(r[1]))
        if f and r[3]:
            out.append(row("isco08", str(r[1]), str(r[2]).strip(), first_sentences(str(r[3]), 260), f))
    return out


# ---------------------------------------------------------------- ISCED-F 2013

ISCEDF_FIELD = {
    "0021": "education", "0031": "education", "0111": "education", "0112": "early_childhood", "0113": "education", "0114": "education",
    "0211": "arts", "0212": "arts", "0213": "arts", "0214": "arts", "0215": "arts",
    "0221": "academia", "0222": "academia", "0223": "academia", "0231": "academia", "0232": "academia",
    "0311": "academia", "0312": "academia", "0313": "academia", "0314": "academia",
    "0421": "policy_governance",
    "0511": "science", "0512": "science", "0521": "science", "0522": "science", "0531": "science", "0532": "science", "0533": "science",
    "0541": "science", "0542": "science",
    "0911": "health", "0912": "health", "0913": "health", "0914": "health", "0915": "health", "0916": "health", "0917": "health",
    "0921": "health", "0922": "early_childhood", "0923": "health",
}


def iscedf_rows(text: str) -> list[dict]:
    body = text[: text.index("Appendix I\n")] if "Appendix I\n" in text else text
    lines = body.splitlines()
    out, seen = [], set()
    for i, ln in enumerate(lines):
        m = re.match(r"^(\d{4})\s{2,}(\S.*?)\s*$", ln)
        if not m or "‘" in ln or "’" in ln or m.group(1) not in ISCEDF_FIELD or m.group(1) in seen:
            continue
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        para = []
        while j < len(lines) and lines[j].strip():
            para.append(lines[j].strip())
            j += 1
        seen.add(m.group(1))
        out.append(row("iscedf2013", m.group(1), m.group(2), first_sentences(" ".join(para), 280), ISCEDF_FIELD[m.group(1)]))
    for code, label, f, d in ISCEDF_CONTENT:
        out.append(row("iscedf2013", code, label, d, f))
    return out


# ---------------------------------------------------------------- COFOG

COFOG_FIELD_BY_GROUP = {"01.4": "science", "01.5": "science", "04.8": "science", "05.5": "science", "06.5": "science", "07.5": "science",
                        "08.5": "science", "09.7": "science", "10.8": "science", "02.4": "science", "03.5": "science",
                        "09.1": "education", "09.2": "education", "09.3": "education", "09.4": "academia", "09.5": "education",
                        "09.6": "education", "09.8": "education", "08.2": "arts", "08.3": "arts"}
COFOG_CLASS_FIELD = {"09.1.1": "early_childhood"}
COFOG_DIV_FIELD = {"01": "policy_governance", "03": "policy_governance", "05": "policy_governance", "07": "health", "10": "policy_governance"}
COFOG_SKIP = re.compile(r"n\.e\.c\.|debt transactions|military|defence|Transfers of a general character")


COFOG_LABELS: dict[str, str] = {}


def cofog_rows(text: str) -> list[dict]:
    rows = [ln.rstrip("\r") for ln in text.splitlines()[1:] if ln.strip()]
    entries = []
    for ln in rows:
        m = re.match(r"^(\d{2}(?:\.\d)?(?:\.\d)?)\s+(.*?)(?:\s+\((?:CS|IS)\))?\s*$", ln)
        if m:
            entries.append((m.group(1), m.group(2)))
    div_label = {c: l for c, l in entries if len(c) == 2}
    COFOG_LABELS.update(dict(entries))
    out = []
    for code, label in entries:
        if len(code) == 2 or COFOG_SKIP.search(label) or code.startswith("02"):
            continue
        group = code[:4]
        if len(code) == 6:  # a class: only where a distinct, finer function than its group
            if code not in COFOG_CLASS_FIELD and not (group in ("01.1", "03.1", "03.3", "07.4", "10.1", "10.4", "10.7") and code[-1] != "0"):
                continue
        f = COFOG_CLASS_FIELD.get(code) or COFOG_FIELD_BY_GROUP.get(group) or COFOG_DIV_FIELD.get(code[:2])
        if not f:
            continue
        div = div_label.get(code[:2], "")
        place = f"group {group}" if len(code) == 4 else f"class {code} of group {group}"
        desc = (f"{label}: a function of government in COFOG division {code[:2]} ({div}), {place}. Public bodies carry out and fund it, "
                f"so people meet it as services, rules or benefits.")
        out.append(row("cofog", code, label, desc, f))
    return out


# ---------------------------------------------------------------- FORD

FORD = {
    "1": ("Natural sciences", [("1.1", "Mathematics"), ("1.2", "Computer and information sciences"), ("1.3", "Physical sciences"),
                               ("1.4", "Chemical sciences"), ("1.5", "Earth and related environmental sciences"), ("1.6", "Biological sciences"),
                               ("1.7", "Other natural sciences")]),
    "2": ("Engineering and technology", [("2.1", "Civil engineering"), ("2.2", "Electrical engineering, electronic engineering, information engineering"),
                                         ("2.3", "Mechanical engineering"), ("2.4", "Chemical engineering"), ("2.5", "Materials engineering"),
                                         ("2.6", "Medical engineering"), ("2.7", "Environmental engineering"), ("2.8", "Environmental biotechnology"),
                                         ("2.9", "Industrial biotechnology"), ("2.10", "Nano-technology"), ("2.11", "Other engineering and technologies")]),
    "3": ("Medical and health sciences", [("3.1", "Basic medicine"), ("3.2", "Clinical medicine"), ("3.3", "Health sciences"),
                                          ("3.4", "Medical biotechnology"), ("3.5", "Other medical science")]),
    "4": ("Agricultural and veterinary sciences", [("4.1", "Agriculture, forestry, and fisheries"), ("4.2", "Animal and dairy science"),
                                                   ("4.3", "Veterinary science"), ("4.4", "Agricultural biotechnology"), ("4.5", "Other agricultural sciences")]),
    "5": ("Social sciences", [("5.1", "Psychology and cognitive sciences"), ("5.2", "Economics and business"), ("5.3", "Education"), ("5.4", "Sociology"),
                              ("5.5", "Law"), ("5.6", "Political science"), ("5.7", "Social and economic geography"), ("5.8", "Media and communications"),
                              ("5.9", "Other social sciences")]),
    "6": ("Humanities and the arts", [("6.1", "History and archaeology"), ("6.2", "Languages and literature"), ("6.3", "Philosophy, ethics and religion"),
                                      ("6.4", "Arts (arts, history of arts, performing arts, music)"), ("6.5", "Other humanities")]),
}


def ford_rows(text: str) -> list[dict]:
    flat = re.sub(r"\s+", " ", text[text.index("Table 2.2. Fields of R&D classification"):][:4000])
    out = []
    for b, (blabel, subs) in FORD.items():
        for code, label in subs:
            if f"{code} {label.split(',')[0].split(' (')[0]}" not in flat:
                raise SystemExit(f"FORD entry {code} {label} not found in the fetched Table 2.2")
            f = "arts" if code == "6.4" else "academia" if b in "56" else "science"
            out.append(row("ford", code, f"{label} (field of research and development)" if code in ("5.3", "5.5", "6.4") else f"{label} research",
                           f"{label}, a second-level field of the OECD Fields of Research and Development classification under {b}. {blabel}; "
                           f"the field a research unit, journal or degree is placed in when R&D is classified by discipline.", f))
    return out


# ---------------------------------------------------------------- SHA 2011

SHA_FIELD_DEFAULT = "health"


SHA_T52 = [  # Table 5.2, preventive and public health components (items of maternal and child health in SHA 1.0, mapped to SHA 2011 codes)
    ("HC.6.4 (T5.2 baby health care)", "Baby health care", "early_childhood", "Preventive health care for babies, listed in SHA 2011 Table 5.2 as a component of maternal and child health and coded under healthy condition monitoring programmes (HC.6.4)."),
    ("HC.6.4 (T5.2 pre-school and school child health)", "Pre-school and school child health", "early_childhood", "Preventive health care for children of pre-school and school age, listed in SHA 2011 Table 5.2 as a component of maternal and child health and coded under HC.6.4."),
    ("HC.6.4 (T5.2 prenatal and postnatal care)", "Prenatal and postnatal medical care", "health", "Medical attention before and after birth, listed in SHA 2011 Table 5.2 as a component of maternal and child health and coded under HC.6.4."),
    ("HC.6.1 (T5.2 genetic counselling)", "Genetic counselling", "health", "Counselling on inherited conditions and the prevention of specific congenital abnormalities, listed in SHA 2011 Table 5.2 under information, education and counselling (HC.6.1)."),
]


SHA_LABELS: dict[str, str] = {}


def sha_rows(text: str) -> list[dict]:
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if re.match(r"^\s*HC\.1\s+Curative care\s+HC\.1", ln))
    codes = []
    for ln in lines[start:start + 60]:
        m = re.match(r"^\s*(HC\.\d(?:\.\d){0,2})\s{2,}(\S.*?)(?:\s{3,}.*)?$", ln)
        if m:
            codes.append((m.group(1), m.group(2).strip()))
    # descriptions: heading line "HC.x.y Label" in the body, then its first paragraph
    desc = {}
    for i, ln in enumerate(lines[start + 60:], start + 60):
        m = re.match(r"^\s*(HC\.\d(?:\.\d){0,2})\s+([A-Z][^.]{3,90})$", ln)
        if m and m.group(1) not in desc:
            j, para = i + 1, []
            while j < len(lines) and not lines[j].strip():
                j += 1
            while j < len(lines) and lines[j].strip() and len(para) < 8:
                para.append(lines[j].strip())
                j += 1
            txt = " ".join(para)
            lead = norm(m.group(2)).split()[0] if norm(m.group(2)) else ""
            if lead and lead[:5] in norm(txt[:90]) and len(txt) > 60 and not re.match(r"^HC\.", txt) and len(re.findall(r"\d\d\.\d", txt)) == 0 and re.match(r"^[A-Z][a-z]", txt):
                desc[m.group(1)] = txt
    SHA_LABELS.update({c: re.sub(r"\s+", " ", l) for c, l in codes})
    out = []
    for code, label in codes:
        if code in ("HC.9",) or label.startswith("Other health care services"):
            continue
        label = re.sub(r"\s+", " ", label)
        d = desc.get(code)
        text_d = first_sentences(d, 280) if d else (f"{label}: a function of health care in the System of Health Accounts 2011 classification of health care functions (ICHA-HC), "
                                                  f"code {code}; the kind of health care a person receives or a health system provides.")
        f = "policy_governance" if code.startswith("HC.7") else "health"
        out.append(row("sha", code, label, text_d, f))
    out.append(row("sha", "HC.RI.3.1", "Maternal and child health; family planning and counselling",
                   "Maternal and child health covers a wide range of health care services, such as genetic counselling, prenatal and postnatal care, "
                   "baby health care, pre-school and school child health, and vaccinations (SHA 2011 reporting item HC.RI.3.1).", "early_childhood"))
    for code, label, f, d in SHA_T52:
        out.append(row("sha", code, label, d, f))
    out.append(row("sha", "HC.RI.3.2", "School health services",
                   "Health services delivered in schools to pupils (SHA 2011 reporting item HC.RI.3.2, retained from SHA 1.0), separate from curative care.", "education"))
    return out


# ---------------------------------------------------------------- UNESCO FCS 2009 (domains and activities as the framework defines them)

FCS = [
    ("A", "Cultural and natural heritage", "arts", "Museums, archaeological and historical places, cultural landscapes and natural heritage: the management of sites and collections with historic, aesthetic, scientific, environmental and social significance."),
    ("A.1", "Museums, also virtual", "arts", "Non-profit, permanent institutions open to the public that acquire, conserve, research, communicate and exhibit tangible and intangible heritage for education, study and enjoyment, including living and virtual museums."),
    ("A.2", "Archaeological and historical places", "arts", "Archaeological sites and buildings and historical places that are kept and visited as cultural heritage."),
    ("A.3", "Cultural landscapes", "arts", "Combined works of nature and of humans that express a long and intimate relationship between people and their natural environment."),
    ("A.4", "Natural heritage sites, parks, zoos and botanical gardens", "arts", "Natural features, nature parks and reserves, zoos, aquaria and botanical gardens that are habitat or sites of scientific, conservation or natural-beauty value."),
    ("B", "Performance and celebration", "arts", "All expressions of live cultural events: performing arts, music, and the festivals, feasts and fairs that occur locally."),
    ("B.1", "Performing arts, professional and amateur", "arts", "Theatre, dance, opera and puppetry, professional and amateur."),
    ("B.2", "Music in all formats", "arts", "Live and recorded musical performance, composition, recordings, digital music and musical instruments."),
    ("B.3", "Festivals, feasts and fairs", "arts", "Local celebrations of cultural events, often informal in nature."),
    ("C", "Visual arts and crafts", "arts", "Fine arts, crafts and photography, including the commercial places where the works are exhibited."),
    ("C.1", "Fine arts: painting, drawing and sculpture", "arts", "Art forms that focus on creating works visual in nature, such as paintings, drawings and sculpture."),
    ("C.2", "Photography", "arts", "Photographic art and services, a visual art form of the cultural framework."),
    ("C.3", "Crafts and artisanal products", "arts", "Goods produced by artisans completely by hand or with hand-tools, where the artisan's manual contribution remains the most substantial component."),
    ("D", "Books and press", "arts", "Publishing in all its formats (books, newspapers, periodicals), libraries and book fairs, including electronic and virtual forms."),
    ("D.1", "Books and book fairs", "arts", "Books in print and electronic forms and the fairs where they are shown and traded."),
    ("D.2", "Newspapers and periodicals", "arts", "Newspapers, magazines and other periodical publishing, in print and online."),
    ("D.3", "Libraries, also virtual", "arts", "Physical and virtual libraries as a cultural domain of books and press."),
    ("E", "Audio-visual and interactive media", "arts", "Radio and television broadcasting, film and video, and interactive media such as video games and web content."),
    ("E.1", "Film and video", "arts", "Motion picture and video production, distribution and showing."),
    ("E.2", "Television and radio broadcasting, also internet live streaming", "arts", "Radio and television broadcasting, including live streaming over the internet."),
    ("E.3", "Internet podcasting", "arts", "Audio and video content distributed over the web as podcasts, as a form of interactive media."),
    ("E.4", "Video games, also online", "arts", "Video games and their development, interactive media whose users act on the content."),
    ("F", "Design and creative services", "arts", "Creative, artistic and aesthetic design of objects, buildings and landscape, including architecture and advertising as services."),
    ("F.1", "Fashion design", "arts", "Creative design of clothing and fashion goods."),
    ("F.2", "Graphic design", "arts", "Creative design of visual communication such as print, signage and layout."),
    ("F.3", "Interior design", "arts", "Creative design of the interiors of buildings."),
    ("F.4", "Landscape design", "arts", "Creative design of gardens, parks and outdoor spaces."),
    ("F.5", "Architectural services", "arts", "Architectural advisory and design services for buildings, including historical restoration."),
    ("F.6", "Advertising services", "arts", "Creative advertising services that provide an input to products that are not always cultural themselves."),
    ("T.1", "Intangible cultural heritage", "arts", "Practices, representations, expressions, knowledge and skills that communities recognise as part of their cultural heritage: oral traditions, performing arts, rituals and festive events, knowledge of nature, traditional craftsmanship."),
    ("T.2", "Archiving and preserving cultural forms", "arts", "Collection and repository of cultural forms for preserving for posterity, exhibition and re-use, and conservation and management of cultural and natural properties."),
    ("T.3", "Education and training in culture", "arts", "Education and training that serve cultural activities across the cultural domains."),
]


ISCEDF_CONTENT = [("0031 content", "Parenting courses", "early_childhood", "Training in parenting, listed among the main content of ISCED-F detailed field 0031, Personal skills and development."),
                  ("0031 content (family)", "Family life development training", "early_childhood", "Training in family life development, listed among the main content of ISCED-F detailed field 0031, Personal skills and development.")]


def fcs_rows(text: str) -> list[dict]:
    for need in ("Museums", "Performing Arts", "Fashion Design", "Intangible Cultural Heritage", "ARCHIVING and PRESERVING"):
        if need.lower() not in text.lower():
            raise SystemExit(f"FCS text lacks {need!r}")
    return [row("fcs", c, f"{l} (cultural statistics domain)" if len(c) == 1 else l, d, f) for c, l, f, d in FCS]


# ---------------------------------------------------------------- ISCED 2011 (levels, programme categories and level 0 criteria)

ISCED = [
    ("010", "Early childhood educational development programmes", "early_childhood", "ISCED level 0 category for programmes with educational content designed for children aged 0 to 2 years, led by staff in a learning environment rich in language and play."),
    ("020", "Pre-primary education programmes", "early_childhood", "ISCED level 0 category for programmes designed for children from age 3 years to the start of primary education, building language, social skills and school readiness."),
    ("0 para 105", "Early childhood programme with an intentional education component", "early_childhood", "A programme for the youngest children with a visually stimulating, language-rich learning environment and supervised active play; programmes providing only childcare (supervision, nutrition and health) are not covered."),
    ("0 para 106", "Pre-primary learning through peers, play and first literacy and numeracy", "early_childhood", "Learning by interaction with peers and educators: language and social skills, first reasoning, alphabetical and mathematical concepts, exploring the surroundings, supervised gross motor activity."),
    ("0 para 107", "Centre-based, community-based or home-based early childhood programme", "early_childhood", "An early childhood programme organised for a group of children in a school-based or otherwise institutional setting; purely family-based informal learning is not a programme."),
    ("0 para 109", "Integrated early childhood programme spanning ages 0 to school entry", "early_childhood", "A programme running from birth to the start of primary education, classified into its early childhood development stage and its pre-primary stage by content or by the children's ages."),
    ("0 para 110", "Minimum intensity of an early childhood programme", "early_childhood", "The recommended minimum for counting as education: at least two hours a day and 100 days a year of educational activities."),
    ("0 para 111", "Pedagogically qualified early childhood educator", "early_childhood", "Where a pedagogical qualification is required of the staff, it marks early childhood education as distinct from childcare."),
    ("0 para 112", "Regulatory or curriculum framework for early childhood education", "early_childhood", "A reference or regulatory framework recognised by national authorities that describes the learning opportunities offered to young children."),
    ("0 para 115", "Transition from early childhood education to primary school", "early_childhood", "The boundary between ISCED levels 0 and 1, placed at the end of the stage closest to age 6 where no clear boundary exists."),
    ("0 para 117", "Early childhood programmes for children with special needs", "early_childhood", "Early childhood programmes for children with special needs are included at level 0 whatever the children's ages."),
    ("0 para 100", "Holistic early childhood programme for cognitive, physical, social and emotional development", "early_childhood", "A level 0 programme designed with a holistic approach to support children's early development and introduce them to organised instruction outside the family, building socio-emotional skills for school and society."),
    ("0 para 101", "Play-based early learning guided by educators", "early_childhood", "Organised and purposeful learning activities in a safe physical environment, not necessarily highly structured, where children learn through interaction with other children under staff guidance, typically through creative and play-based activities."),
    ("0 para 103", "Creche, daycare centre or nursery that meets the early childhood education criteria", "early_childhood", "Provision in creches, daycare centres, nurseries, play schools or reception classes that counts as early childhood education only when it meets the level 0 criteria."),
    ("0 para 105 (childcare only)", "Childcare-only provision outside early childhood education", "early_childhood", "Programmes providing only childcare (supervision, nutrition and health) without an education component are not covered by ISCED."),
    ("0 para 113", "Early childhood education before compulsory schooling", "early_childhood", "Non-compulsory programmes designed to take place before compulsory education begins that meet the level 0 criteria; the start of compulsory schooling alone does not separate level 0 from level 1."),
    ("0 para 119", "Attainment of less than primary education", "early_childhood", "Attainment level 0 for people who never attended, who attended some early childhood education, or who began but did not complete primary education."),
    ("02 (attainment)", "Some early childhood education as an attainment", "early_childhood", "Educational attainment coded as having attended some early childhood education but not having completed primary education."),
    ("1 / 100", "Primary education programme", "education", "ISCED level 1: programmes designed to give fundamental reading, writing and mathematics skills and a base for learning, in preparation for lower secondary education."),
    ("244", "Lower secondary general education, level completed with access to upper secondary", "education", "ISCED level 2 general programme category whose level completion gives direct access to upper secondary education."),
    ("254", "Lower secondary vocational education, level completed with access to upper secondary", "education", "ISCED level 2 vocational programme category whose level completion gives direct access to upper secondary education."),
    ("344", "Upper secondary general education, level completed with access to tertiary", "education", "ISCED level 3 general programme category whose completion gives direct access to tertiary education."),
    ("354", "Upper secondary vocational education, level completed with access to tertiary", "education", "ISCED level 3 vocational programme category whose completion gives direct access to tertiary education."),
    ("353", "Upper secondary vocational education without direct access to tertiary", "education", "ISCED level 3 vocational programme category that completes a level but leads to the labour market or to post-secondary non-tertiary programmes."),
    ("4 / 453", "Post-secondary non-tertiary education", "education", "ISCED level 4: programmes that build on secondary education for labour-market entry or tertiary studies, with content more specialised than secondary."),
    ("5 / 544", "Short-cycle tertiary general education, level completed", "academia", "ISCED level 5 general programme category, short tertiary programmes that prepare for further tertiary study."),
    ("5 / 554", "Short-cycle tertiary vocational education, level completed", "academia", "ISCED level 5 vocational programme category, short tertiary programmes aimed at practical occupation-specific skills."),
    ("6 / 640", "Bachelor's or equivalent level, academic", "academia", "ISCED level 6 academic orientation: first tertiary degree programmes that give intermediate academic or professional knowledge."),
    ("6 / 650", "Bachelor's or equivalent level, professional", "academia", "ISCED level 6 professional orientation: first tertiary degree programmes that prepare for a profession."),
    ("665", "First degree of three to four years", "academia", "ISCED attainment code for a completed first degree (bachelor's or equivalent) of three to four years."),
    ("646", "Long first degree of more than four years", "academia", "ISCED attainment code for a long first degree, more than four years, at bachelor's or equivalent level."),
    ("7 / 740", "Master's or equivalent level, academic", "academia", "ISCED level 7 academic orientation: second tertiary programmes giving advanced academic knowledge."),
    ("7 / 750", "Master's or equivalent level, professional", "academia", "ISCED level 7 professional orientation: second tertiary programmes giving advanced professional knowledge."),
    ("747", "Second or further degree after a Bachelor's, academic", "academia", "ISCED attainment code for a master's-level degree following a completed bachelor's degree."),
    ("8 / 840", "Doctoral or equivalent level, academic", "academia", "ISCED level 8: programmes leading to an advanced research qualification, typically requiring a thesis or dissertation of publishable quality."),
    ("8 / 844", "Doctoral level completed", "academia", "ISCED attainment code for sufficient completion of the doctoral level."),
]


def isced_rows(text: str) -> list[dict]:
    for need in ("Early childhood educational development", "Pre-primary education", "Doctoral or equivalent level", "Short-cycle tertiary"):
        if need not in text:
            raise SystemExit(f"ISCED 2011 text lacks {need!r}")
    return [row("isced2011", c, l, d, f) for c, l, f, d in ISCED]


# ---------------------------------------------------------------- the standard's own hierarchy parent

ISCEDF_NARROW = {"002": "Literacy and numeracy", "003": "Personal skills and development", "011": "Education", "021": "Arts", "022": "Humanities (except languages)", "023": "Languages",
                 "031": "Social and behavioural sciences", "042": "Law", "051": "Biological and related sciences", "052": "Environment",
                 "053": "Physical sciences", "054": "Mathematics and statistics", "091": "Health", "092": "Welfare"}
ISCED_LEVEL = {"0": "ISCED level 0: Early childhood education", "1": "ISCED level 1: Primary education", "2": "ISCED level 2: Lower secondary education",
               "3": "ISCED level 3: Upper secondary education", "4": "ISCED level 4: Post-secondary non-tertiary education",
               "5": "ISCED level 5: Short-cycle tertiary education", "6": "ISCED level 6: Bachelor's or equivalent level",
               "7": "ISCED level 7: Master's or equivalent level", "8": "ISCED level 8: Doctoral or equivalent level"}
FCS_DOMAIN = {c: l for c, l, *_ in FCS if len(c) == 1}


def standard_parent(r: dict) -> dict:
    """The parent entry in the standard's own hierarchy (code and label), never a guess from our cards."""
    k, code = r["standard"], r["code"]
    if k == "ISCO-08":
        return {"code": code[:3], "label": re.sub(r"\s+", " ", ISCO_MINOR[code[:3]])}
    if k == "ISCED-F 2013":
        return {"code": code[:3], "label": ISCEDF_NARROW[code[:3]]}
    if k == "COFOG":
        par = code[:4] if len(code) == 6 else code[:2]
        return {"code": par, "label": COFOG_LABELS[par]}
    if k == "FORD (Frascati 2015)":
        return {"code": code[0], "label": FORD[code[0]][0]}
    if k == "UNESCO FCS 2009":
        if len(code) == 1:
            return {"code": "FCS", "label": "Cultural domains"}
        if code.startswith("T."):
            return {"code": "T", "label": "Transversal domains (intangible heritage, archiving, education and training)"}
        return {"code": code[0], "label": FCS_DOMAIN[code[0]]}
    if k == "SHA 2011":
        if code.startswith("HC.RI.3"):
            return {"code": "HC.RI.3", "label": "Prevention and public health services (according to SHA 1.0)"}
        head = code.split(" ")[0]
        par = head.rsplit(".", 1)[0] if head.count(".") > 1 else None
        if "(T5.2" in code:
            par = head
        return {"code": par, "label": SHA_LABELS[par]} if par else {"code": "ICHA-HC", "label": "Classification of health care functions (ICHA-HC)"}
    if k == "ISCED 2011":
        return {"code": code[0] if code[0].isdigit() else "", "label": ISCED_LEVEL[code[0]]}
    raise KeyError(k)


# ---------------------------------------------------------------- parents, aliases, dedupe

def propose_parents(r: dict, coarse: list[dict], secs_of: dict[str, set[str]]) -> list[str]:
    want = FIELD_SECTORS[r["field"]]
    tl, td = toks(r["label"]), toks(r["description"][:160]) - toks(r["label"])
    scored = []
    for c in coarse:
        if not (secs_of[c["id"]] & want):
            continue
        s = 3 * len(tl & toks(c["label"])) + len(tl & toks(c.get("description") or ""))
        if s > 0:
            scored.append((-s, c["id"]))
    scored.sort()
    out = [cid for sc, cid in scored[:2] if -sc >= 3]
    d = DEFAULT_PARENT[r["field"]]
    return out if out else [d]


def near_existing(r: dict, cards: list[dict]) -> list[str]:
    t = toks(r["label"])
    if not t:
        return []
    out = []
    for c in cards:
        if c["id"].startswith("s."):
            continue
        u = toks(c["label"])
        if u and len(t & u) / len(t | u) >= 0.5:
            out.append(c["id"])
    return out[:5]


def build(src: Path) -> tuple[list[dict], list[dict], dict]:
    texts = {k: (src / v[1]) for k, v in SOURCES.items()}
    rows = (isced_rows(pdf_text(texts["isced2011"])) + iscedf_rows(pdf_text(texts["iscedf2013"])) + isco_rows(texts["isco08"])
            + cofog_rows(texts["cofog"].read_text(encoding="utf-8", errors="replace")) + ford_rows(pdf_text(texts["ford"]))
            + fcs_rows(pdf_text(texts["fcs"])) + sha_rows(pdf_text(texts["sha"])))
    cards = load_all_cards(ROOT)
    coarse = [c for c in cards if c["id"].startswith("c.")]
    secs_of = {c["id"]: {l["id"] for l in c.get("links") or [] if l["id"].startswith("s.") and l["rel"] == "upstream"} for c in coarse}
    existing = {norm(c["label"]): c["id"] for c in cards}
    kept, dropped, seen = [], [], set()
    for r in rows:
        n = norm(r["label"])
        if n in existing:
            dropped.append({"id": r["id"], "label": r["label"], "reason": f"same label as existing {existing[n]}"})
            continue
        if n in seen:
            dropped.append({"id": r["id"], "label": r["label"], "reason": "same label as an earlier standard entry"})
            continue
        seen.add(n)
        r["keyword_parents"] = propose_parents(r, coarse, secs_of)  # diagnostic only: keyword overlap with our cards, never shown to runners
        r["standard_parent"] = standard_parent(r)
        r["near_existing"] = near_existing(r, cards)
        kept.append(r)
    return kept, dropped, {}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fetch", type=Path, default=None, help="download every source into this directory and exit")
    ap.add_argument("--src", type=Path, default=None, help="directory with the fetched sources (and fetch_log.json)")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    if args.fetch:
        fetch(args.fetch)
        return
    kept, dropped, _ = build(args.src)
    log = json.loads((args.src / "fetch_log.json").read_text(encoding="utf-8"))
    manifest = {"note": "Each source was downloaded for this pool; fetched_url is the URL the download ended at. title_confirmed lists phrases found in the fetched text.", "sources": []}
    for k, (std, fname, url, edition, phrases) in SOURCES.items():
        p = args.src / fname
        txt = (pdf_text(p) if fname.endswith(".pdf") else
               " ".join(" ".join(str(c) for c in r) for r in isco_cells(p)) + " ISCO 08 Code" if fname.endswith(".xlsx") else p.read_bytes().decode("cp1252", errors="replace"))
        found = [ph for ph in phrases if ph.lower() in txt.lower()]
        manifest["sources"].append({"standard": std, "edition": edition, "requested_url": url, "fetched_url": url, "redirected_to": log[k]["fetched_url"],
                                    "http_status": log[k]["http_status"], "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                                    "bytes": p.stat().st_size, "title_confirmed": found, "all_phrases_found": len(found) == len(phrases),
                                    "rows": sum(r["standard"] == std for r in kept)})
        assert len(found) == len(phrases), (k, found)
    manifest["dropped_duplicates"] = dropped
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in kept) + "\n", encoding="utf-8")
    MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    from collections import Counter
    print(len(kept), "rows;", dict(Counter(r["standard"] for r in kept)), dict(Counter(r["field"] for r in kept)), "dropped", len(dropped))


if __name__ == "__main__":
    main()
