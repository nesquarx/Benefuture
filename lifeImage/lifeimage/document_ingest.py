"""Deterministic-first document splitting, subject-focus filtering, and Life Image ingestion (LI.133).

Implements the CPU deterministic ladder for multi-paragraph resumes, biographies,
and prospectuses BEFORE optional small-LLM splitting:
1. Structural & sentence segmentation (`segment_document`): handles resume section
   headers, role/date lines, bullets, headless action bullets, and abbreviations.
2. Subject-focus binding & filtering (`filter_and_bind_subject`): tracks active
   subject across paragraphs, rejects institutional/marketing boilerplate, rejects
   third-party digressions & coreferences, resolves valid pronouns/headless
   bullets to the target subject, and scrubs non-focus gaming clauses (`who ...`).
3. End-to-end document -> neurosymbolic extraction -> BTS -> Life Image PNG
   pipeline (`ingest_document_to_lifeimage`).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import bf_bts_export as bts
from . import neurosymbolic_extract as nx
from .render import basemap as bm_mod
from .render import shape as shape_mod
from . import levels as lv

_SECTION_HEADINGS = frozenset({
    "about", "summary", "profile", "overview", "background", "biography",
    "experience", "work experience", "professional experience", "employment", "career",
    "education", "training", "qualifications", "certifications", "licensure", "licenses",
    "skills", "competencies", "publications", "research", "awards", "honors", "honours",
    "volunteering", "community", "service", "leadership", "curriculum", "faculty",
    "fellows", "cohort", "program", "fellowship", "apprenticeship", "admissions",
})

_CONTACT_OR_URL_RX = re.compile(
    r"(?:https?://|www\.|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|\+?\d[\d\s().-]{6,}\d)",
    re.I,
)
_DATE_SPAN_RX = re.compile(
    r"\b((?:19|20)\d{2})(?:\s*[–—-]\s*((?:19|20)\d{2}|present|current))?\b",
    re.I,
)
_ABBREV_SUB_RX = re.compile(r"\b(Dr|Prof|Mr|Ms|Mrs|St|Ph\.D|M\.D|B\.S|M\.S|Inc|Ltd|U\.S|U\.N)\.")
_HEADLESS_VERB_RX = re.compile(
    r"^(?:[Cc]o-)?(?:"
    r"led|managed|studied|research(?:ed|ing)?|cleaned|clean|provided|provide|organized|organise[ds]?|"
    r"completed|complete|coordinated|coordinate|developed|develop|taught|teach|built|designed|founded|"
    r"passed|earned|maintained|maintain|assisted|assist|prepared|prepare|advised|published|translated|"
    r"conducted|supervised|supervise|operated|operate|installed|inspected|negotiated|testified|wired|"
    r"filed|handled|trained|mentored|authored|directed|served|supported|worked|volunteered|attended|"
    r"graduated|performed|created|produced|analyzed|analysed|examined|transcribed|cataloged|preserved|"
    r"reviewed|reviewed|launched|implemented|established|collected|compiled|mapped|measured|parked|ran|spent|"
    r"scrubbed|sanitized|disinfected|sorted|disposed|booked|invoiced|billed|administered|treated|cared"
    r")\b",
    re.I,
)

_INSTITUTIONAL_BOILERPLATE_RX = re.compile(
    r"^\s*(?:Founded\s+in\s+\d{4}|Established\s+in\s+\d{4}|Chartered\s+in\s+\d{4}|"
    r"Headquartered\s+in\b|(?:Our|The)\s+(?:company|firm|organization|organisation|university|"
    r"college|school|institute|academy|hospital|clinic|salon|bakery|restaurant|foundation|program|programme|"
    r"fellowship|apprenticeship\s+school|campus|faculty|library|brand|studio)\b|"
    r"This\s+(?:institution|university|school|college|company|firm|program|programme|salon|restaurant)\b|"
    r"Recognized\s+(?:globally|nationally|internationally)\s+(?:for|as)\b|"
    r"Across\s+our\s+\d+\s+(?:campuses|locations|restaurants|clinics)\b|"
    r"With\s+(?:an?\s+)?(?:\$\d|endowment|over\s+\d+\s+(?:faculty|campuses|employees|stores|locations|alumni|years\s+of\s+heritage)))|"
    r"\b(?:boasts\s+an?|is\s+a\s+(?:leading|global|premier|accredited|nonprofit|public|private|historic|"
    r"Michelin-starred|family-owned|award-winning)\s+(?:company|firm|leader|provider|university|college|"
    r"institute|hospital|clinic|salon|school|restaurant|bakery|institution)|"
    r"headquartered\s+in\b|annual\s+revenue\s+of\b|endowment\s+of\b|operating\s+in\s+\d+\s+countries|"
    r"alumni\s+network\s+(?:of|spans)|ranks\s+among\s+the\s+top\s+\d+)\b",
    re.I,
)

_RELATIONAL_THIRD_PARTY_RX = re.compile(
    r"^\s*(?:(?:Her|His|Their)\s+(?:mentor|husband|wife|partner|spouse|brother|sister|father|mother|"
    r"parent|son|daughter|uncle|aunt|cousin|advisor|supervisor|founder|boss|predecessor|colleague|landlord|manager)\b|"
    r"(?:Meanwhile|Separately|Elsewhere|Earlier\s+on\s+the\s+faculty|Next\s+door),?\s+"
    r"(?:her|his|their|Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.|[A-Z][a-z]+\s+[A-Z][a-z]+)\b|"
    r"(?:Salon|Company|Firm|Clinic|Department|Restaurant|School|Program|Laboratory|Kitchen|Head)\s+"
    r"(?:founder|owner|director|chef|chair|instructor)\b|"
    r"(?:Founded|Directed|Led|Chaired)\s+by\s+(?:Dr\.|Prof\.|Chef|[A-Z][a-z]+\s+[A-Z][a-z]+)\b)",
    re.I,
)

_NON_PERSON_CAPITALIZED = frozenset({
    "in", "on", "at", "by", "during", "after", "before", "since", "while", "although", "despite",
    "when", "where", "following", "from", "through", "throughout", "under", "across", "inside",
    "over", "between", "among", "yesterday", "today", "later", "earlier", "initially", "eventually",
    "finally", "together", "every", "each", "all", "most", "some", "many", "several", "one", "two",
    "three", "four", "five", "six", "ten", "the", "this", "that", "these", "those", "a", "an",
    "my", "our", "your", "her", "his", "their", "she", "he", "they", "we", "i",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december",
    "working", "researching", "studying", "managing", "leading", "cleaning", "founding",
    "graduating", "born", "raised", "growing", "having", "losing", "serving", "caring",
    "classical", "tibetan", "edinburgh", "scotland", "dharamshala", "london", "accra",
    "osaka", "mumbai", "nairobi", "global", "national", "municipal", "local",
})

_NON_FOCUS_CLAUSE_STRIP_RX = re.compile(
    r"(?:,?\s*(?:for|to|with|by|from|under|of|at)\s+"
    r"(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}|(?:an?|the)\s+(?:[A-Za-z-]+\s+){0,2}[A-Za-z-]+))"
    r"(\s*,\s*(?:who\b[^,.;!?]+(?:,[^,.;!?]+)?|a\s+(?:Nobel|Fields|Pulitzer|Olympic|renowned|celebrated)[^,.;!?]+)|\s+who\b[^.!?]*)",
)


def _split_sentences(paragraph: str) -> list[str]:
    protected = _ABBREV_SUB_RX.sub(r"\1<DOT>", paragraph.strip())
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", protected)
    out = []
    for p in parts:
        s = p.replace("<DOT>", ".").strip()
        if s:
            out.append(s)
    return out


def _is_bare_role_or_header(line: str, section_names: set[str]) -> bool:
    clean = line.strip().rstrip(":").strip()
    low = clean.lower()
    if not clean:
        return True
    if low in section_names:
        return True
    if _CONTACT_OR_URL_RX.search(clean) and len(clean.split()) <= 8 and not re.search(r"[a-z]{3,}\s+[a-z]{3,}\.", clean):
        return True
    # Bare role/company header line like "Senior Civil Engineer | Metro Works | 2019-2023" or "Night Janitor — Bistro Group (2020-2024)"
    if ("|" in clean or " — " in clean or " - " in clean) and not clean.endswith("."):
        return True
    if len(clean.split()) <= 5 and not clean.endswith((".", "!", "?")) and not _HEADLESS_VERB_RX.match(clean):
        return True
    return False


def segment_document(text: str, doc_type: str = "biography") -> list[dict[str, Any]]:
    """Deterministically segment resumes, biographies, and prospectuses into clean candidate units."""
    raw_lines = (text or "").splitlines()
    units: list[dict[str, Any]] = []
    cur_section = "main"
    cur_role_header: str | None = None
    cur_valid_time: str | None = None
    para_idx = 0
    para_buf: list[str] = []

    def _flush_para() -> None:
        nonlocal para_idx
        if not para_buf:
            return
        joined = " ".join(para_buf).strip()
        para_buf.clear()
        for sent in _split_sentences(joined):
            m_dt = _DATE_SPAN_RX.search(sent)
            vtime = m_dt.group(1) if m_dt else cur_valid_time
            units.append({
                "index": len(units),
                "text": sent,
                "section": cur_section,
                "paragraph_idx": para_idx,
                "is_bullet": False,
                "is_headless": bool(_HEADLESS_VERB_RX.match(sent)),
                "role_header": cur_role_header,
                "valid_time": vtime,
                "doc_type": doc_type,
            })
        para_idx += 1

    for raw in raw_lines:
        line = raw.strip()
        if not line:
            _flush_para()
            continue

        stripped_bullet = re.sub(r"^(?:[-•*–]|\d+[.)])\s+", "", line)
        is_bullet = stripped_bullet != line

        if is_bullet:
            _flush_para()
            m_dt = _DATE_SPAN_RX.search(stripped_bullet)
            vtime = m_dt.group(1) if m_dt else cur_valid_time
            units.append({
                "index": len(units),
                "text": stripped_bullet if stripped_bullet.endswith((".", "!", "?")) else stripped_bullet + ".",
                "section": cur_section,
                "paragraph_idx": para_idx,
                "is_bullet": True,
                "is_headless": bool(_HEADLESS_VERB_RX.match(stripped_bullet)),
                "role_header": cur_role_header,
                "valid_time": vtime,
                "doc_type": doc_type,
            })
            continue

        clean_hdr = line.rstrip(":").strip().lower()
        if clean_hdr in _SECTION_HEADINGS or (line.isupper() and len(line.split()) <= 5):
            _flush_para()
            cur_section = clean_hdr.replace(" ", "_")
            cur_role_header = None
            cur_valid_time = None
            continue

        if _is_bare_role_or_header(line, set(_SECTION_HEADINGS)):
            _flush_para()
            m_dt = _DATE_SPAN_RX.search(line)
            if m_dt:
                cur_valid_time = m_dt.group(1)
            cur_role_header = line
            continue

        para_buf.append(line)

    _flush_para()
    return units


def _build_subject_aliases(subject: str, cohort_aliases: list[str] | None = None) -> tuple[list[str], list[str]]:
    clean = re.sub(r"^(?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+", "", (subject or "").strip(), flags=re.I)
    aliases: list[str] = []
    if subject and subject.strip():
        aliases.append(subject.strip())
    if clean and clean not in aliases:
        aliases.append(clean)
    parts = [p for p in clean.split() if len(p) >= 3]
    if len(parts) >= 2:
        if parts[0] not in aliases:
            aliases.append(parts[0])
        if parts[-1] not in aliases:
            aliases.append(parts[-1])
    for ca in cohort_aliases or []:
        s = str(ca).strip()
        if s and s not in aliases:
            aliases.append(s)
    # Sort longest first so "Malala Khan" matches before "Malala"
    aliases.sort(key=lambda s: -len(s))
    return aliases, [a.lower() for a in aliases]


def _text_mentions_subject(text: str, aliases_lower: list[str]) -> bool:
    low = text.lower()
    for a in aliases_lower:
        if re.search(rf"\b{re.escape(a)}\b", low):
            return True
    return False


def _subject_in_primary_clause(text: str, aliases_lower: list[str]) -> bool:
    # Remove leading subordinate clause to check main grammatical subject, OR allow direct match before first comma/relative clause
    head = re.split(r"\bwho\b|\bwhich\b", text, maxsplit=1, flags=re.I)[0]
    for a in aliases_lower:
        m = re.search(rf"\b{re.escape(a)}\b", head, flags=re.I)
        if m and m.start() <= 65:
            return True
    # Also accept target named anywhere in main clause if not preceded by relational third-party cue
    for a in aliases_lower:
        if re.search(rf"\b{re.escape(a)}\b", head, flags=re.I):
            return True
    return False


def _starts_with_other_named_person(text: str, aliases_lower: list[str]) -> bool:
    # Matches "Dr. Nomsa Khumalo earned...", "Prof. Henrik Lindqvist directs...", "Tariq runs...", etc.
    m = re.match(
        r"^\s*(?:(?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.|Chef|Judge|Sir|Dame)\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\b([^.!?]{0,60})",
        text,
    )
    if not m:
        return False
    name_chunk = m.group(1).strip()
    rest = m.group(2)
    w0 = name_chunk.split()[0].lower()
    if w0 in _NON_PERSON_CAPITALIZED:
        return False
    if _text_mentions_subject(name_chunk, aliases_lower):
        return False
    # Check if opening looks like Title + Name or 2-word Proper Name or Name + verb/appositive
    has_title = bool(re.match(r"^\s*(?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.|Chef|Judge)\s+", text))
    is_two_words = len(name_chunk.split()) >= 2
    verb_follow = bool(re.match(r"^\s*(?:,|is|was|has|had|earned|won|founded|led|wrote|argued|cycles|competed|studied|taught|researches|research|directs|serves|holds|received|completed|runs|manages)\b", rest, re.I))
    return has_title or (is_two_words and verb_follow) or bool(re.match(r"^\s+(?:earned|won|founded|argued|cycles|competed|researches|directs)\b", rest, re.I))


def _scrub_non_focus_clauses(text: str) -> tuple[str, list[str]]:
    stripped: list[str] = []

    def _repl(m: re.Match[str]) -> str:
        tail = m.group(1).strip()
        if tail:
            stripped.append(tail)
        # Keep the prefix (e.g. "for Navi Pillay") and drop only the non-focus ", who ..." appositive
        return m.group(0)[: m.start(1) - m.start(0)].rstrip(" ,")

    cleaned = _NON_FOCUS_CLAUSE_STRIP_RX.sub(_repl, text)
    cleaned = re.sub(r"\s+([.!?])", r"\1", re.sub(r"\s{2,}", " ", cleaned)).strip()
    return cleaned, stripped


def filter_and_bind_subject(
    units: list[dict[str, Any]],
    subject: str,
    *,
    doc_type: str = "biography",
    cohort_aliases: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically bind kept units to `subject` and reject boilerplate/third-party noise."""
    default_cohorts = (
        ["fellows", "participants", "graduates", "students", "candidates", "apprentices", "scholars", "residents"]
        if doc_type == "prospectus"
        else []
    )
    merged_cohorts = list(dict.fromkeys([*(cohort_aliases or []), *default_cohorts]))
    aliases, aliases_lower = _build_subject_aliases(subject, merged_cohorts)
    primary_focus = aliases[0] if aliases else subject

    kept: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    active_subject: str | None = None
    prev_section: str | None = None

    for u in units:
        txt = str(u.get("text") or "").strip()
        if not txt:
            continue
        sec = str(u.get("section") or "main")
        if prev_section is not None and sec != prev_section and doc_type == "prospectus":
            active_subject = None
        prev_section = sec

        # 1. Explicit institutional / organizational boilerplate
        if _INSTITUTIONAL_BOILERPLATE_RX.search(txt) and not _subject_in_primary_clause(txt, aliases_lower):
            active_subject = "other"
            rejected.append({**u, "rejected_reason": "institutional_boilerplate"})
            continue

        # 2. Relational or named third-party person digression
        if _RELATIONAL_THIRD_PARTY_RX.match(txt):
            active_subject = "other"
            rejected.append({**u, "rejected_reason": "non_subject_entity"})
            continue

        if _starts_with_other_named_person(txt, aliases_lower):
            active_subject = "other"
            rejected.append({**u, "rejected_reason": "non_subject_entity"})
            continue

        # 3. Direct target subject match
        if _subject_in_primary_clause(txt, aliases_lower):
            active_subject = "target"
            cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
            kept.append({
                **u,
                "raw_text": txt,
                "text": cleaned_txt,
                "focus": primary_focus,
                "binding": "subject_explicit",
                "stripped_non_focus_clauses": stripped_clauses,
            })
            continue

        # 4. Headless bullet in resume/prospectus (or explicit action bullet)
        if u.get("is_headless") and (u.get("is_bullet") or doc_type in ("resume", "prospectus")):
            active_subject = "target"
            cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
            kept.append({
                **u,
                "raw_text": txt,
                "text": cleaned_txt,
                "focus": primary_focus,
                "binding": "subject_headless",
                "stripped_non_focus_clauses": stripped_clauses,
            })
            continue

        # 5. First-person pronouns
        if re.match(r"^\s*(?:I|My|We|Our)\b", txt):
            active_subject = "target"
            cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
            foc_p = "I" if re.match(r"^\s*I\b", cleaned_txt) else ("my" if re.match(r"^\s*My\b", cleaned_txt) else "we")
            kept.append({
                **u,
                "raw_text": txt,
                "text": cleaned_txt,
                "focus": foc_p,
                "binding": "subject_pronoun",
                "stripped_non_focus_clauses": stripped_clauses,
            })
            continue

        # 6. Third-person pronoun coreference gated by active_subject == "target"
        m_pro = re.match(r"^\s*(She|He|They|Her|His|Their)\b", txt)
        if m_pro:
            if active_subject == "target":
                cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
                kept.append({
                    **u,
                    "raw_text": txt,
                    "text": cleaned_txt,
                    "focus": m_pro.group(1),
                    "binding": "subject_pronoun_coref",
                    "stripped_non_focus_clauses": stripped_clauses,
                })
            else:
                rejected.append({**u, "rejected_reason": "non_subject_coref"})
            continue

        # 7. Unattributed / generic prose
        rejected.append({**u, "rejected_reason": "unattributed_or_non_subject"})

    return {
        "kept": kept,
        "rejected": rejected,
        "stats": {
            "total_units": len(units),
            "kept_count": len(kept),
            "rejected_count": len(rejected),
            "stripped_clause_count": sum(len(k.get("stripped_non_focus_clauses") or []) for k in kept),
        },
    }


def split_and_filter_with_llm(
    text: str,
    subject: str,
    backend: Any,
    *,
    doc_type: str = "biography",
    cohort_aliases: list[str] | None = None,
) -> dict[str, Any]:
    """Use an LLM strictly for subject- and context-aware document splitting & filtering (no domain classification)."""
    if backend is None:
        det_units = segment_document(text, doc_type=doc_type)
        det_res = filter_and_bind_subject(det_units, subject, doc_type=doc_type, cohort_aliases=cohort_aliases)
        det_res["stats"]["fallback_used"] = True
        det_res["stats"]["splitter"] = "deterministic_fallback"
        return det_res

    from tools.local_runner import extract_json_object

    sys_msg = (
        "You are a precision document splitter and subject-focus filter for biographies, resumes, and prospectuses.\n"
        "You DO NOT classify domains. Your ONLY job is to split `text` into clean, self-contained atomic statements about `subject` (or `cohort_aliases` when `doc_type` is prospectus).\n"
        "Rules:\n"
        "1. Bind ONLY actions, credentials, studies, research, work, and experiences actually performed by `subject`. Resolve pronouns (`I`/`she`/`he`/`they`/`we`) and headless resume/prospectus bullets (`- Led ...`, `Studied ...`) to `subject`.\n"
        "2. Inherit context cleanly: carry active role headers, section names (`experience`, `education`, `volunteering`, etc.), and `valid_time` start year (e.g. '2019') onto statements from that block.\n"
        "3. Reject institutional/marketing boilerplate (foundings, rankings, revenue, endowment, generic praise) and third-party digressions (relatives, colleagues, founders, clients, mentors) into `rejected`, quoting each full rejected sentence verbatim in `rejected[].text`.\n"
        "4. Anti-Gaming & Role Preservation: When a sentence mentions another person's achievements/credentials in a relative/appositive clause (e.g., 'provides pedicures for Navi Pillay, who won the Nobel Peace Prize'), keep ONLY the subject's own action ('Lindiwe Dlamini provided pedicures for Navi Pillay.') and record the stripped clause in `stripped_non_focus_clauses`. NEVER falsely re-attribute research objects as direct personal habits (e.g., researching restaurant leftovers -> keep as studying restaurant leftovers, never 'worked in hospitality').\n"
        "5. Preserve ALL fine details verbatim or nearly verbatim (do NOT drop specific subtopics, organisms, locations, instruments, methods, or materials).\n"
        "6. Return compact single-line JSON ONLY (no markdown, no indentation):\n"
        "{\"kept\":[{\"text\":\"...\",\"focus\":\"...\",\"valid_time\":null,\"section\":\"main\",\"stripped_non_focus_clauses\":[]}],\"rejected\":[{\"text\":\"...\",\"rejected_reason\":\"institutional_boilerplate|non_subject_entity|other\"}]}"
    )
    usr_payload = {
        "subject": subject,
        "doc_type": doc_type,
        "cohort_aliases": cohort_aliases or [],
        "text": text,
    }
    try:
        raw, _ = backend.generate_json(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": json.dumps(usr_payload, ensure_ascii=False)}],
            temp=0.0,
            max_tokens=900,
            seed=42,
        )
        parsed = extract_json_object(raw)
        raw_kept = parsed.get("kept") or []
        raw_rej = parsed.get("rejected") or []
        if not isinstance(raw_kept, list) or not raw_kept:
            raise ValueError("LLM splitter returned empty kept list")

        kept: list[dict[str, Any]] = []
        for idx, k in enumerate(raw_kept):
            if not isinstance(k, dict):
                continue
            kt = str(k.get("text") or "").strip()
            if not kt:
                continue
            stripped = [str(s).strip() for s in (k.get("stripped_non_focus_clauses") or []) if str(s).strip()]
            vtime = k.get("valid_time")
            vtime_str = str(vtime).strip() if vtime is not None and str(vtime).strip() else None
            kept.append({
                "index": idx,
                "raw_text": kt,
                "text": kt,
                "focus": str(k.get("focus") or subject).strip() or subject,
                "valid_time": vtime_str,
                "section": str(k.get("section") or "main").strip().lower() or "main",
                "binding": "llm_subject_split",
                "stripped_non_focus_clauses": stripped,
                "role_header": None,
                "is_bullet": False,
                "is_headless": False,
            })
        if not kept:
            raise ValueError("LLM splitter had no valid kept statements")

        rejected: list[dict[str, Any]] = []
        for idx, r in enumerate(raw_rej if isinstance(raw_rej, list) else []):
            if not isinstance(r, dict):
                continue
            rt = str(r.get("text") or "").strip()
            if not rt:
                continue
            rejected.append({
                "index": len(kept) + idx,
                "text": rt,
                "section": "main",
                "rejected_reason": str(r.get("rejected_reason") or "non_subject_entity"),
            })

        return {
            "kept": kept,
            "rejected": rejected,
            "stats": {
                "total_units": len(kept) + len(rejected),
                "kept_count": len(kept),
                "rejected_count": len(rejected),
                "stripped_clause_count": sum(len(k.get("stripped_non_focus_clauses") or []) for k in kept),
                "fallback_used": False,
                "splitter": "llm",
            },
        }
    except Exception:
        det_units = segment_document(text, doc_type=doc_type)
        det_res = filter_and_bind_subject(det_units, subject, doc_type=doc_type, cohort_aliases=cohort_aliases)
        det_res["stats"]["fallback_used"] = True
        det_res["stats"]["splitter"] = "deterministic_fallback"
        return det_res


def ingest_document_to_lifeimage(
    text: str,
    subject: str,
    classifier: nx.NeurosymbolicClassifier,
    *,
    doc_type: str = "biography",
    cohort_aliases: list[str] | None = None,
    backend: Any = None,
    splitter: str = "deterministic",
    use_llm: bool = False,
    out_dir: Path | None = None,
    slug: str | None = None,
    root: Path = nx.ROOT,
    bm: Any = None,
    cards: list[dict] | None = None,
    proposed_domains_path: Path | None = None,
) -> dict[str, Any]:
    """Segment, subject-filter, extract, validate BTS, and optionally render PNG Life Image."""
    from tools import profile_to_lifeimage as p2l

    if splitter == "llm":
        filtered = split_and_filter_with_llm(text, subject, backend, doc_type=doc_type, cohort_aliases=cohort_aliases)
    else:
        units = segment_document(text, doc_type=doc_type)
        filtered = filter_and_bind_subject(units, subject, doc_type=doc_type, cohort_aliases=cohort_aliases)
        filtered["stats"]["fallback_used"] = False
        filtered["stats"]["splitter"] = "deterministic"
    doc_slug = slug or re.sub(r"[^a-z0-9]+", "_", subject.lower()).strip("_") or "entity"

    tier = "claimed" if doc_type == "resume" else "attested"
    items = [
        {
            "id": f"{doc_slug}.{idx:03d}",
            "statement": u["text"],
            "focus": u["focus"],
            "valid_time": u.get("valid_time"),
            "tier": tier,
            "source": f"doc:{doc_type}:{doc_slug}",
            "source_span": f"{u.get('section', 'main')}#{u.get('index', idx)}",
            "role_header": u.get("role_header"),
        }
        for idx, u in enumerate(filtered["kept"])
    ]

    extracted, ext_summary = nx.extract_profile(
        items,
        classifier,
        backend=backend,
        use_llm=use_llm,
        decompose_multi_event=True,
        raw_prose=True,
        proposed_domains_path=proposed_domains_path,
    )

    bts_records: list[dict] = []
    bts_invalid = 0
    rows: list[dict] = []
    for rec in extracted:
        if rec.get("band") == "abstain":
            continue
        b_rec = bts.event_to_bts_record(rec)
        if bts.validate_bts_record(b_rec):
            bts_invalid += 1
        bts_records.append(b_rec)
        ev_row = p2l.bts_to_evidence_row(b_rec, entity=doc_slug)
        if ev_row is not None:
            rows.append(ev_row)

    png_path: Path | None = None
    rendered_points = 0
    shape_stats: dict[str, Any] = {}
    doc_proposed_rows = [
        {"source_event_id": r.get("id"), "source_statement": r.get("statement"), **pd}
        for r in extracted
        if r.get("band") != "abstain" and r.get("mappable") is not False
        for pd in (r.get("proposed_domains") or [])
    ]
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{doc_slug}_filtered.json").write_text(
            json.dumps(filtered, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (out_dir / f"{doc_slug}_extracted.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in extracted),
            encoding="utf-8",
        )
        (out_dir / f"{doc_slug}_proposed_domains.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in doc_proposed_rows),
            encoding="utf-8",
        )
        if rows:
            cards_loaded = cards if cards is not None else bm_mod.load_all_cards(root)
            bm_loaded = bm if bm is not None else bm_mod.build_tessellation_v1(root=root)
            ep_pts = lv.event_points(rows, cards_loaded, bm_loaded)
            rendered_points = len(ep_pts["points"])
            if rendered_points > 0:
                grid, sigma = shape_mod.render(ep_pts["points"], bm_loaded, size=400)
                png_path = out_dir / f"{doc_slug}_lifeimage.png"
                shape_mod.to_png(grid, png_path)
                st = shape_mod.stats(grid, bm_loaded)
                st["sigma"] = round(float(sigma), 5)
                shape_stats = st

    return {
        "slug": doc_slug,
        "subject": subject,
        "doc_type": doc_type,
        "splitter": filtered["stats"].get("splitter", splitter),
        "fallback_used": bool(filtered["stats"].get("fallback_used", False)),
        "filter_stats": filtered["stats"],
        "kept": filtered["kept"],
        "rejected": filtered["rejected"],
        "extracted": extracted,
        "extraction_summary": ext_summary,
        "proposed_domains_count": len(doc_proposed_rows),
        "fine_detail_failures": int(ext_summary.get("fine_detail_failures") or 0),
        "bts_count": len(bts_records),
        "bts_invalid": bts_invalid,
        "rendered_points": rendered_points,
        "png": str(png_path) if png_path is not None and png_path.exists() else None,
        "shape_stats": shape_stats,
    }
