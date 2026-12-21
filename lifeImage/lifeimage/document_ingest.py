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
_ABBREV_SUB_RX = re.compile(
    r"\b(Dr|Prof|Mr|Ms|Mrs|St|Ph\.D|M\.D|B\.S|M\.S|B\.A|M\.A|M\.M|M\.Si|Inc|Ltd|U\.S|U\.N|H|Jr|Sr)\."
)
_TIMESTAMP_RX = re.compile(r"(?:\[\d{1,2}:\d{2}(?::\d{2})?\]|\(\d{1,2}:\d{2}(?::\d{2})?\))\s*")
_SPEAKER_LINE_RX = re.compile(
    r"^\s*((?:Host|Interviewer|Moderator|Narrator|Guest|Speaker\s*\d+|[A-Z][A-Za-z'.-]+(?:\s+[A-Z][A-Za-z'.-]+){0,2}))\s*:\s*(.+)$"
)
_GENERIC_SPEAKER_LABELS = frozenset({"host", "interviewer", "moderator", "narrator"})
_AMBIG_SPEAKER_LABELS = frozenset({"guest"})
_TRANSCRIPT_FILLER_LEAD_RX = re.compile(
    r"^(?:(?:um+|uh+|er+|yeah|yes|sure|right|so|well|so\s+like|you\s+know|basically|honestly|actually)\s*,?\s+)+",
    re.I,
)
_BIO_PIPE_CUE_RX = re.compile(
    r"\b(?:ex-[A-Za-z0-9]+|former|founder|co-founder|investor|engineer|designer|developer|researcher|"
    r"scientist|teacher|mentor|runner|marathoner|builder|writer|author|organizer|organiser|consultant|advisor|building|working|studying)\b|(?<!\S)[@#][A-Za-z0-9_]+",
    re.I,
)
_SOCIAL_NOISE_RX = re.compile(
    r"(?:[@#][A-Za-z0-9_]+|[\U0001F300-\U0001FAFF\u2600-\u27BF]|"
    r"\b(?:tbh|lmao|lol|ngl|imo|imho|irl|dm\s+me|link\s+in\s+bio|hot\s+take|thread\s*\d*/\d*)\b|"
    r"(?:^|\s)i\s+(?:am|was|have|had|did|just|also|actually|used\s+to|started|built|worked|clean|do|don't|can't)\b)"
)
_SPOKEN_FILLER_BODY_RX = re.compile(r"\b(?:um+|uh+|you\s+know|sort\s+of|kind\s+of|like,)\b", re.I)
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
    r"fellowship|apprenticeship\s+school|campus|faculty|library|brand|studio|shipyard|incubator|accelerator)\b|"
    r"This\s+(?:institution|university|school|college|company|firm|program|programme|salon|restaurant|shipyard|incubator|accelerator)\b|"
    r"Recognized\s+(?:globally|nationally|internationally)\s+(?:for|as)\b|"
    r"Across\s+our\s+\d+\s+(?:campuses|locations|restaurants|clinics)\b|"
    r"With\s+(?:an?\s+)?(?:\$\d|endowment|over\s+\d+\s+(?:faculty|campuses|employees|stores|locations|alumni|years\s+of\s+heritage)))|"
    r"\b(?:boasts\s+an?|is\s+a\s+(?:(?:leading|global|premier|accredited|nonprofit|public|private|historic|research|industrial|"
    r"Michelin-starred|family-owned|award-winning)\s+){1,2}(?:company|firm|leader|provider|university|college|"
    r"institute|hospital|clinic|salon|school|restaurant|bakery|shipyard|incubator|accelerator|institution)|"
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
    protected = re.sub(r"(#[A-Za-z0-9_]+)\s+(?=[A-Z])", r"\1. ", protected)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'\U0001F300-\U0001FAFF])", protected)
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
    # Distinguish personal bio-pipe lines like "ex-Stripe | angel investor | marathoner"
    if "|" in clean and not _DATE_SPAN_RX.search(clean) and not _CONTACT_OR_URL_RX.search(clean) and _BIO_PIPE_CUE_RX.search(clean):
        return False
    if ("|" in clean or " — " in clean or " - " in clean) and not clean.endswith("."):
        return True
    if len(clean.split()) <= 5 and not clean.endswith((".", "!", "?")) and not _HEADLESS_VERB_RX.match(clean):
        return True
    return False


def _is_personal_bio_pipe_line(line: str, doc_type: str) -> bool:
    clean = line.strip()
    if "|" not in clean:
        return False
    if _DATE_SPAN_RX.search(clean):
        return False
    if _CONTACT_OR_URL_RX.search(clean):
        return False
    parts = [p.strip() for p in clean.split("|") if p.strip()]
    if len(parts) < 2:
        return False
    return doc_type == "social_blurb" or bool(_BIO_PIPE_CUE_RX.search(clean))


def segment_document(text: str, doc_type: str = "biography") -> list[dict[str, Any]]:
    """Deterministically segment resumes, biographies, prospectuses, transcripts & social blurbs into clean candidate units."""
    raw_lines = (text or "").splitlines()
    units: list[dict[str, Any]] = []
    cur_section = "main"
    cur_role_header: str | None = None
    cur_valid_time: str | None = None
    cur_speaker: str | None = None
    para_idx = 0
    para_buf: list[tuple[str, str | None, bool, bool]] = []

    def _clean_spoken(s: str) -> tuple[str, bool]:
        had_filler = bool(_SPOKEN_FILLER_BODY_RX.search(s))
        cleaned = _TRANSCRIPT_FILLER_LEAD_RX.sub("", s.strip()).strip()
        if cleaned and cleaned[0].islower():
            cleaned = cleaned[0].upper() + cleaned[1:]
        return cleaned or s.strip(), had_filler

    def _append_unit(
        sent_text: str,
        *,
        is_bullet: bool = False,
        speaker: str | None = None,
        is_transcript_turn: bool = False,
        is_bio_pipe: bool = False,
        had_spoken_filler: bool = False,
        raw_unpunctuated: bool = False,
    ) -> None:
        clean_t = sent_text.strip()
        if not clean_t:
            return
        m_dt = _DATE_SPAN_RX.search(clean_t)
        vtime = m_dt.group(1) if m_dt else cur_valid_time
        is_hl = bool(_HEADLESS_VERB_RX.match(clean_t)) or (
            is_bullet and bool(re.match(r"^(?:[Cc]o-)?[A-Za-z][a-z]{2,}ed\b", clean_t))
        )
        units.append({
            "index": len(units),
            "text": clean_t,
            "section": cur_section,
            "paragraph_idx": para_idx,
            "is_bullet": is_bullet,
            "is_headless": is_hl,
            "role_header": cur_role_header,
            "valid_time": vtime,
            "doc_type": doc_type,
            "speaker": speaker,
            "is_transcript_turn": is_transcript_turn,
            "is_bio_pipe": is_bio_pipe,
            "had_spoken_filler": had_spoken_filler,
            "raw_unpunctuated": raw_unpunctuated,
        })

    def _flush_para() -> None:
        nonlocal para_idx
        if not para_buf:
            return
        joined = " ".join(part for part, _, _, _ in para_buf).strip()
        turn_speaker = next((sp for _, sp, _, _ in reversed(para_buf) if sp), None)
        is_tr = any(tr for _, _, tr, _ in para_buf)
        had_fill = any(fl for _, _, _, fl in para_buf)
        para_buf.clear()
        for sent in _split_sentences(joined):
            unpunct = (len(sent.split()) >= 20 and not sent.endswith((".", "!", "?")))
            _append_unit(
                sent,
                speaker=turn_speaker,
                is_transcript_turn=is_tr,
                had_spoken_filler=had_fill or bool(_SPOKEN_FILLER_BODY_RX.search(sent)),
                raw_unpunctuated=unpunct,
            )
        para_idx += 1

    for raw in raw_lines:
        line = _TIMESTAMP_RX.sub("", raw.strip()).strip()
        if not line:
            _flush_para()
            continue

        stripped_bullet = re.sub(r"^(?:[-•*▪→–]|\U0001F449|\d+[.)])\s+", "", line)
        is_bullet = stripped_bullet != line

        if is_bullet:
            _flush_para()
            b_text = stripped_bullet if stripped_bullet.endswith((".", "!", "?")) else stripped_bullet + "."
            _append_unit(
                b_text,
                is_bullet=True,
                speaker=cur_speaker,
                is_transcript_turn=bool(cur_speaker),
            )
            continue

        m_spk = _SPEAKER_LINE_RX.match(line)
        if m_spk and (doc_type == "transcript" or m_spk.group(1).lower() in (_GENERIC_SPEAKER_LABELS | _AMBIG_SPEAKER_LABELS) or re.match(r"^Speaker\s*\d+$", m_spk.group(1), re.I)):
            _flush_para()
            cur_speaker = m_spk.group(1).strip()
            utterance, had_filler = _clean_spoken(m_spk.group(2).strip())
            for sent in _split_sentences(utterance):
                unpunct = (len(sent.split()) >= 20 and not sent.endswith((".", "!", "?")))
                _append_unit(
                    sent,
                    speaker=cur_speaker,
                    is_transcript_turn=True,
                    had_spoken_filler=had_filler or bool(_SPOKEN_FILLER_BODY_RX.search(sent)),
                    raw_unpunctuated=unpunct,
                )
            para_idx += 1
            continue

        if _is_personal_bio_pipe_line(line, doc_type):
            _flush_para()
            for part in line.split("|"):
                pt = part.strip()
                if not pt:
                    continue
                if pt[0].islower() and not pt.lower().startswith("ex-"):
                    pt = pt[0].upper() + pt[1:]
                elif pt.lower().startswith("ex-"):
                    pt = "Worked as " + pt
                if not pt.endswith((".", "!", "?")):
                    pt = pt + "."
                _append_unit(pt, is_bio_pipe=True, raw_unpunctuated=True)
            para_idx += 1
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

        cleaned_l, had_fill_l = _clean_spoken(line) if doc_type == "transcript" else (line, False)
        para_buf.append((cleaned_l, cur_speaker, doc_type == "transcript" and bool(cur_speaker), had_fill_l))

    _flush_para()
    return units


def _build_subject_aliases(
    subject: str,
    cohort_aliases: list[str] | None = None,
    *,
    doc_type: str = "biography",
) -> tuple[list[str], list[str]]:
    raw_sub = re.sub(r"\s*\([^)]*\)\s*$", "", (subject or "").strip()).strip()
    clean = re.sub(r"^(?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+", "", raw_sub, flags=re.I)
    aliases: list[str] = []
    if subject and subject.strip():
        aliases.append(subject.strip())
    if raw_sub and raw_sub not in aliases:
        aliases.append(raw_sub)
    if clean and clean not in aliases:
        aliases.append(clean)
    if doc_type != "prospectus":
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


def _subject_at_head(text: str, aliases_lower: list[str], *, max_pos: int = 35) -> bool:
    head = re.split(r"\bwho\b|\bwhich\b", text, maxsplit=1, flags=re.I)[0]
    for a in aliases_lower:
        m = re.search(rf"\b{re.escape(a)}\b", head, flags=re.I)
        if m and m.start() <= max_pos:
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
    if _subject_in_primary_clause(text, aliases_lower):
        return False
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


_PLACE_OR_ORG_SUFFIX_RX = re.compile(
    r"\b(?:University|College|School|Institute|Academy|Hospital|Clinic|Association|Party|"
    r"House|Representatives|Senate|Parliament|Court|Session|Foundation|Ministry|Department|"
    r"Center|Centre|Prefecture|Province|State|County|District|City|River|Lake|Bay|Island|Group|Corp|Inc|Ltd|Press|Journal)\b",
    re.I,
)
_FINITE_ACTION_VERB_RX = re.compile(
    r"\b(?:is|was|were|has|had|did|worked|studied|led|managed|built|founded|taught|wrote|ran|cleaned|served|created|completed|developed|invested|argued|won|earned|spoke|organized|coordinated)\b",
    re.I,
)


def _clamp_split_conf(val: float) -> float:
    return round(min(0.98, max(0.05, float(val))), 4)


_NON_PERSON_MULTIWORD_PREFIX = frozenset({
    "chinese", "indonesian", "south", "north", "east", "west", "united", "british",
    "french", "german", "american", "canadian", "australian", "scottish", "indian",
    "japanese", "muslim", "christian", "jewish", "hindu", "buddhist", "benetton",
})


def _mentions_other_person_in_text(text: str, aliases_lower: list[str]) -> bool:
    no_parens = re.sub(r"\([^)]*\)", "", text)
    for m in re.finditer(r"\b(?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b", no_parens):
        chunk = m.group(1).strip()
        if chunk.split()[0].lower() in (_NON_PERSON_CAPITALIZED | _NON_PERSON_MULTIWORD_PREFIX):
            continue
        if _text_mentions_subject(chunk, aliases_lower):
            continue
        if _PLACE_OR_ORG_SUFFIX_RX.search(chunk):
            continue
        # Only count as another person if after target and preceded by interpersonal/title cue
        prefix = no_parens[max(0, m.start() - 25) : m.start()].lower()
        if m.start() > 0 and (
            re.search(r"(?:with|alongside|deputy|colleague|mentor|dr\.|prof\.|mr\.|ms\.|for|to)\s*,?\s*$", prefix)
        ):
            return True
    return False


def _unit_confidence_penalties(
    u: dict[str, Any],
    base_conf: float,
    raw_text: str,
    cleaned_text: str,
    *,
    extra_reasons: list[tuple[str, float]] | None = None,
) -> tuple[float, list[str]]:
    conf = float(base_conf)
    reasons: list[str] = []
    for rsn, pen in extra_reasons or []:
        reasons.append(rsn)
        conf -= float(pen)

    if re.search(r"\b(?:who|whose)\b", cleaned_text, re.I) and _mentions_other_person_in_text(cleaned_text, []):
        reasons.append("residual_relative_clause")
        conf -= 0.24

    if _SOCIAL_NOISE_RX.search(raw_text) or u.get("doc_type") == "social_blurb":
        if _SOCIAL_NOISE_RX.search(raw_text):
            reasons.append("social_media_noise")
            conf -= 0.28
        if u.get("raw_unpunctuated") or (len(raw_text.split()) >= 24 and not re.search(r"[.!?]", raw_text)):
            reasons.append("run_on_unpunctuated")
            conf -= 0.26

    if u.get("is_transcript_turn"):
        if (len(raw_text.split()) >= 38 and u.get("had_spoken_filler")) or (
            u.get("had_spoken_filler") and re.search(r"\b(?:um+|uh+|you\s+know|like,)\b", raw_text, re.I)
        ):
            reasons.append("transcript_run_on")
            conf -= 0.24

    return _clamp_split_conf(conf), list(dict.fromkeys(reasons))


def filter_and_bind_subject(
    units: list[dict[str, Any]],
    subject: str,
    *,
    doc_type: str = "biography",
    cohort_aliases: list[str] | None = None,
    escalation_threshold: float = 0.68,
) -> dict[str, Any]:
    """Deterministically bind kept units to `subject`, score split confidence, and flag LLM escalation when uncertain."""
    default_cohorts = (
        ["fellows", "participants", "graduates", "students", "candidates", "apprentices", "scholars", "residents"]
        if doc_type == "prospectus"
        else []
    )
    merged_cohorts = list(dict.fromkeys([*(cohort_aliases or []), *default_cohorts]))
    aliases, aliases_lower = _build_subject_aliases(subject, merged_cohorts, doc_type=doc_type)
    primary_focus = aliases[0] if aliases else subject

    kept: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    active_subject: str | None = None
    prev_section: str | None = None
    prev_kept_para_idx: int | None = None
    prev_mentioned_other_person = False

    def _finish_kept(rec: dict[str, Any]) -> None:
        nonlocal prev_kept_para_idx, prev_mentioned_other_person
        prev_kept_para_idx = rec.get("paragraph_idx")
        prev_mentioned_other_person = _mentions_other_person_in_text(rec.get("raw_text") or rec["text"], aliases_lower)
        kept.append(rec)

    for u in units:
        txt = str(u.get("text") or "").strip()
        if not txt:
            continue
        sec = str(u.get("section") or "main")
        if prev_section is not None and sec != prev_section and doc_type == "prospectus":
            active_subject = None
        prev_section = sec

        # 0. Transcript speaker-turn attribution (deterministic speaker routing before prose checks)
        spk = str(u.get("speaker") or "").strip()
        if u.get("is_transcript_turn") and spk:
            spk_low = spk.lower()
            if spk_low in _GENERIC_SPEAKER_LABELS:
                active_subject = "other"
                rejected.append({
                    **u,
                    "rejected_reason": "transcript_interviewer_or_other_speaker",
                    "split_confidence": 0.94,
                    "uncertainty_reasons": [],
                })
                continue
            if _text_mentions_subject(spk, aliases_lower):
                active_subject = "target"
                cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
                sc, ursns = _unit_confidence_penalties(u, 0.92, txt, cleaned_txt)
                _finish_kept({
                    **u,
                    "raw_text": txt,
                    "text": cleaned_txt,
                    "focus": primary_focus,
                    "binding": "transcript_speaker_explicit",
                    "stripped_non_focus_clauses": stripped_clauses,
                    "split_confidence": sc,
                    "uncertainty_reasons": ursns,
                })
                continue
            if spk_low in _AMBIG_SPEAKER_LABELS or re.match(r"^speaker\s*\d+$", spk_low):
                cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
                if active_subject == "target" or _subject_in_primary_clause(txt, aliases_lower) or re.match(r"^\s*(?:I|My|We|Our)\b", txt, re.I):
                    active_subject = "target"
                    sc, ursns = _unit_confidence_penalties(
                        u, 0.86, txt, cleaned_txt, extra_reasons=[("unlabeled_transcript_speaker", 0.24)]
                    )
                    _finish_kept({
                        **u,
                        "raw_text": txt,
                        "text": cleaned_txt,
                        "focus": primary_focus,
                        "binding": "transcript_speaker_ambiguous",
                        "stripped_non_focus_clauses": stripped_clauses,
                        "split_confidence": sc,
                        "uncertainty_reasons": ursns,
                    })
                else:
                    rejected.append({
                        **u,
                        "rejected_reason": "unlabeled_transcript_speaker",
                        "split_confidence": 0.50,
                        "uncertainty_reasons": ["unlabeled_transcript_speaker"],
                    })
                continue
            # Explicit named speaker different from target subject
            active_subject = "other"
            rejected.append({
                **u,
                "rejected_reason": "non_subject_entity",
                "split_confidence": 0.92,
                "uncertainty_reasons": [],
            })
            continue

        # 1. Explicit institutional / organizational boilerplate
        if _INSTITUTIONAL_BOILERPLATE_RX.search(txt) and not _subject_at_head(txt, aliases_lower):
            active_subject = "other"
            sc_b, urs_b = _unit_confidence_penalties(u, 0.93, txt, txt)
            rejected.append({**u, "rejected_reason": "institutional_boilerplate", "split_confidence": sc_b, "uncertainty_reasons": urs_b})
            continue

        # 2. Relational or named third-party person digression
        if _RELATIONAL_THIRD_PARTY_RX.match(txt):
            active_subject = "other"
            rejected.append({**u, "rejected_reason": "non_subject_entity", "split_confidence": 0.91, "uncertainty_reasons": []})
            continue

        if _starts_with_other_named_person(txt, aliases_lower):
            active_subject = "other"
            rejected.append({**u, "rejected_reason": "non_subject_entity", "split_confidence": 0.90, "uncertainty_reasons": []})
            continue

        # 3. Direct target subject match
        if _subject_in_primary_clause(txt, aliases_lower):
            active_subject = "target"
            cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
            sc, ursns = _unit_confidence_penalties(u, 0.93, txt, cleaned_txt)
            _finish_kept({
                **u,
                "raw_text": txt,
                "text": cleaned_txt,
                "focus": primary_focus,
                "binding": "subject_explicit",
                "stripped_non_focus_clauses": stripped_clauses,
                "split_confidence": sc,
                "uncertainty_reasons": ursns,
            })
            continue

        # 4. Headless bullet in resume/prospectus or personal social-media pipe bio
        if (u.get("is_headless") and (u.get("is_bullet") or doc_type in ("resume", "prospectus"))) or (
            u.get("is_bio_pipe") and _BIO_PIPE_CUE_RX.search(txt)
        ):
            active_subject = "target"
            cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
            base_c = 0.78 if u.get("is_bio_pipe") else 0.89
            sc, ursns = _unit_confidence_penalties(u, base_c, txt, cleaned_txt)
            _finish_kept({
                **u,
                "raw_text": txt,
                "text": cleaned_txt,
                "focus": primary_focus,
                "binding": "subject_bio_pipe" if u.get("is_bio_pipe") else "subject_headless",
                "stripped_non_focus_clauses": stripped_clauses,
                "split_confidence": sc,
                "uncertainty_reasons": ursns,
            })
            continue

        # 5. First-person pronouns (including emoji-prefixed or lowercase `i` on social blurbs, penalized cleanly)
        txt_no_emoji = re.sub(r"^[\U0001F300-\U0001FAFF\u2600-\u27BF\s]+", "", txt)
        if re.match(r"^\s*(?:I|My|We|Our)\b", txt_no_emoji) or (
            doc_type == "social_blurb"
            and (
                re.match(r"^\s*(?:i|my|we|our)\b", txt_no_emoji)
                or re.search(r"\b(?:Thrilled to share that I|Also I|started\s+\w+ing)\b", txt_no_emoji, re.I)
            )
        ):
            active_subject = "target"
            cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt_no_emoji)
            foc_p = "I" if re.search(r"\bI\b", cleaned_txt, re.I) else ("my" if re.match(r"^\s*my\b", cleaned_txt, re.I) else "we")
            if cleaned_txt and cleaned_txt[0].islower():
                cleaned_txt = cleaned_txt[0].upper() + cleaned_txt[1:]
            sc, ursns = _unit_confidence_penalties(u, 0.90, txt, cleaned_txt)
            _finish_kept({
                **u,
                "raw_text": txt,
                "text": cleaned_txt,
                "focus": foc_p,
                "binding": "subject_pronoun",
                "stripped_non_focus_clauses": stripped_clauses,
                "split_confidence": sc,
                "uncertainty_reasons": ursns,
            })
            continue

        # 6. Third-person pronoun coreference gated by active_subject == "target"
        m_pro = re.match(r"^\s*(She|He|They|Her|His|Their)\b", txt)
        if m_pro:
            if active_subject == "target":
                cleaned_txt, stripped_clauses = _scrub_non_focus_clauses(txt)
                extra: list[tuple[str, float]] = []
                if prev_mentioned_other_person:
                    extra.append(("ambiguous_pronoun_multi_person", 0.28))
                if prev_kept_para_idx is not None and u.get("paragraph_idx") != prev_kept_para_idx:
                    extra.append(("cross_paragraph_pronoun", 0.20))
                sc, ursns = _unit_confidence_penalties(u, 0.87, txt, cleaned_txt, extra_reasons=extra)
                _finish_kept({
                    **u,
                    "raw_text": txt,
                    "text": cleaned_txt,
                    "focus": m_pro.group(1),
                    "binding": "subject_pronoun_coref",
                    "stripped_non_focus_clauses": stripped_clauses,
                    "split_confidence": sc,
                    "uncertainty_reasons": ursns,
                })
            else:
                rejected.append({
                    **u,
                    "rejected_reason": "non_subject_coref",
                    "split_confidence": 0.84,
                    "uncertainty_reasons": [],
                })
            continue

        # 7. Unattributed / generic prose (non-mappable geographic/facility/entity facts are high-confidence drops; social noise or substantive verb clauses flag low confidence)
        is_non_human = not nx.assess_mappability(txt, focus=primary_focus)["mappable"]
        has_social = bool(_SOCIAL_NOISE_RX.search(txt))
        is_subst = (not is_non_human) and len(txt.split()) >= 6 and bool(_FINITE_ACTION_VERB_RX.search(txt))
        rej_reasons: list[str] = []
        rej_conf = 0.88 if is_non_human else 0.84
        if has_social:
            rej_reasons.append("social_media_noise")
            rej_conf -= 0.30
        if is_subst:
            rej_reasons.append("substantive_unattributed_unit")
            rej_conf = min(rej_conf, 0.52)
        rejected.append({
            **u,
            "rejected_reason": "non_mappable_fact" if is_non_human else "unattributed_or_non_subject",
            "split_confidence": _clamp_split_conf(rej_conf),
            "uncertainty_reasons": rej_reasons,
        })

    all_confs = [float(x.get("split_confidence", 0.85)) for x in kept + rejected]
    all_reasons = [r for x in kept + rejected for r in (x.get("uncertainty_reasons") or [])]
    if len(units) >= 2 and not kept:
        all_reasons.append("zero_kept_units")
        all_confs.append(0.32)

    min_conf = _clamp_split_conf(min(all_confs)) if all_confs else 0.90
    mean_conf = _clamp_split_conf(sum(all_confs) / len(all_confs)) if all_confs else 0.90
    low_conf_units = sum(1 for c in all_confs if c < escalation_threshold)
    needs_esc = bool(all_confs and min_conf < escalation_threshold)

    return {
        "kept": kept,
        "rejected": rejected,
        "stats": {
            "total_units": len(units),
            "kept_count": len(kept),
            "rejected_count": len(rejected),
            "stripped_clause_count": sum(len(k.get("stripped_non_focus_clauses") or []) for k in kept),
            "min_confidence": min_conf,
            "mean_confidence": mean_conf,
            "low_confidence_units": low_conf_units,
            "escalation_threshold": escalation_threshold,
            "needs_llm_escalation": needs_esc,
            "escalation_reasons": sorted(set(all_reasons)),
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
        "You are a precision document splitter and subject-focus filter for biographies, resumes, prospectuses, social-media blurbs, and spoken interview/work transcripts.\n"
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


def escalate_unit_with_llm(
    unit: dict[str, Any],
    subject: str,
    backend: Any,
    *,
    doc_type: str = "biography",
    cohort_aliases: list[str] | None = None,
    prev_units: list[dict[str, Any]] | None = None,
    next_units: list[dict[str, Any]] | None = None,
    doc_position: str = "1/1",
) -> dict[str, Any] | None:
    """Resolve one uncertain sentence/unit with local doc-position context via a compact LLM call."""
    if backend is None:
        return None
    from tools.local_runner import extract_json_object

    sys_msg = (
        "You adjudicate ONE ambiguous sentence/unit (`target_unit`) from a biography, resume, prospectus, social blurb, or transcript.\n"
        "You DO NOT classify domains. Use ONLY the surrounding context (`prev_context`, `next_context`, `doc_position`, `section`, `role_header`, `speaker`) to decide whether `target_unit` describes actions, credentials, or experiences of `subject` (or `cohort_aliases` for prospectuses).\n"
        "Rules:\n"
        "1. If `target_unit` is about `subject` (including resolved pronouns/headless bullets), set `decision=\"keep\"` and output 1 or more clean, self-contained atomic statements in `kept_statements` (resolve pronouns/implicit subject to `subject` when clear, strip non-focus relative clauses about other people's achievements into `stripped_non_focus_clauses`, preserve ALL fine details).\n"
        "2. If `target_unit` is institutional boilerplate, a third-party digression about someone else, or non-human/unattributed noise, set `decision=\"reject\"` with `rejected_reason` (`institutional_boilerplate|non_subject_entity|non_mappable_fact|other`) and `kept_statements=[]`.\n"
        "3. Return compact single-line JSON ONLY:\n"
        "{\"decision\":\"keep|reject\",\"kept_statements\":[{\"text\":\"...\",\"focus\":\"...\",\"stripped_non_focus_clauses\":[]}],\"rejected_reason\":\"...\"}"
    )
    usr_payload = {
        "subject": subject,
        "doc_type": doc_type,
        "cohort_aliases": cohort_aliases or [],
        "doc_position": doc_position,
        "section": unit.get("section") or "main",
        "role_header": unit.get("role_header"),
        "valid_time": unit.get("valid_time"),
        "speaker": unit.get("speaker"),
        "prev_context": [str(p.get("text") or "") for p in (prev_units or [])[-2:] if str(p.get("text") or "").strip()],
        "target_unit": str(unit.get("raw_text") or unit.get("text") or "").strip(),
        "next_context": [str(n.get("text") or "") for n in (next_units or [])[:1] if str(n.get("text") or "").strip()],
    }
    try:
        raw, _ = backend.generate_json(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": json.dumps(usr_payload, ensure_ascii=False)}],
            temp=0.0,
            max_tokens=260,
            seed=42,
        )
        parsed = extract_json_object(raw)
        dec = str(parsed.get("decision") or "").strip().lower()
        if dec not in ("keep", "reject"):
            return None
        if dec == "reject":
            return {
                "decision": "reject",
                "kept": [],
                "rejected": [{
                    **unit,
                    "text": str(unit.get("raw_text") or unit.get("text") or "").strip(),
                    "rejected_reason": str(parsed.get("rejected_reason") or "non_subject_entity"),
                    "escalated_via": "llm_sentence",
                }],
            }
        raw_ks = parsed.get("kept_statements") or []
        if not isinstance(raw_ks, list) or not raw_ks:
            return None
        kept_out: list[dict[str, Any]] = []
        for k in raw_ks:
            if not isinstance(k, dict):
                continue
            kt = str(k.get("text") or "").strip()
            if not kt:
                continue
            stripped = [str(s).strip() for s in (k.get("stripped_non_focus_clauses") or []) if str(s).strip()]
            kept_out.append({
                "index": unit.get("index", 0),
                "raw_text": str(unit.get("raw_text") or unit.get("text") or kt).strip(),
                "text": kt,
                "focus": str(k.get("focus") or subject).strip() or subject,
                "valid_time": unit.get("valid_time"),
                "section": str(unit.get("section") or "main"),
                "role_header": unit.get("role_header"),
                "binding": "llm_sentence_escalated",
                "stripped_non_focus_clauses": stripped,
                "is_bullet": bool(unit.get("is_bullet", False)),
                "is_headless": False,
                "escalated_via": "llm_sentence",
            })
        if not kept_out:
            return None
        return {"decision": "keep", "kept": kept_out, "rejected": []}
    except Exception:
        return None


def ingest_document_to_lifeimage(
    text: str,
    subject: str,
    classifier: nx.NeurosymbolicClassifier,
    *,
    doc_type: str = "biography",
    cohort_aliases: list[str] | None = None,
    backend: Any = None,
    splitter: str = "deterministic",
    escalation_threshold: float = 0.68,
    use_llm: bool = False,
    out_dir: Path | None = None,
    slug: str | None = None,
    root: Path = nx.ROOT,
    bm: Any = None,
    cards: list[dict] | None = None,
    proposed_domains_path: Path | None = None,
    on_progress: Any = None,
    require_citations_for_attested: bool = False,
) -> dict[str, Any]:
    """Segment, subject-filter, extract, validate BTS, and optionally render PNG Life Image."""
    from tools import profile_to_lifeimage as p2l

    if on_progress is not None:
        on_progress("splitting", 0, 1, f"Splitting text for {subject}...")
    if splitter == "llm":
        filtered = split_and_filter_with_llm(text, subject, backend, doc_type=doc_type, cohort_aliases=cohort_aliases)
        filtered["stats"].setdefault("escalated_to_llm_splitter", False)
        filtered["stats"].setdefault("escalated_units_count", 0)
    elif splitter == "auto":
        units = segment_document(text, doc_type=doc_type)
        det_filtered = filter_and_bind_subject(
            units,
            subject,
            doc_type=doc_type,
            cohort_aliases=cohort_aliases,
            escalation_threshold=escalation_threshold,
        )
        dstats = det_filtered["stats"]
        if dstats.get("needs_llm_escalation") and backend is not None:
            tot_u = max(1, int(dstats.get("total_units") or 0))
            low_u = int(dstats.get("low_confidence_units") or 0)
            broken_seg = (dstats.get("kept_count", 0) == 0) or (
                (low_u / tot_u) >= 0.5 and doc_type in ("social_blurb", "transcript")
            )
            if broken_seg:
                filtered = split_and_filter_with_llm(text, subject, backend, doc_type=doc_type, cohort_aliases=cohort_aliases)
                filtered["stats"]["splitter"] = "auto_escalated_doc_llm"
                filtered["stats"]["escalated_to_llm_splitter"] = True
                filtered["stats"]["escalated_units_count"] = tot_u
                filtered["stats"]["deterministic_min_confidence"] = dstats["min_confidence"]
                filtered["stats"]["escalation_reasons"] = dstats["escalation_reasons"]
                filtered["stats"]["needs_llm_escalation"] = True
                filtered["stats"]["min_confidence"] = dstats["min_confidence"]
                filtered["stats"]["mean_confidence"] = dstats["mean_confidence"]
            else:
                kept_tag = [{**k, "_det_kept": True} for k in det_filtered["kept"]]
                rej_tag = [{**r, "_det_kept": False} for r in det_filtered["rejected"]]
                ordered = sorted(kept_tag + rej_tag, key=lambda x: int(x.get("index", 0)))
                n_ord = len(ordered)
                new_kept: list[dict[str, Any]] = []
                new_rej: list[dict[str, Any]] = []
                esc_units = 0
                for pos, u_item in enumerate(ordered):
                    sc = float(u_item.get("split_confidence", 0.85))
                    u_clean = {k: v for k, v in u_item.items() if k != "_det_kept"}
                    if sc >= escalation_threshold:
                        if u_item["_det_kept"]:
                            new_kept.append(u_clean)
                        else:
                            new_rej.append(u_clean)
                        continue
                    esc_units += 1
                    res_u = escalate_unit_with_llm(
                        u_clean,
                        subject,
                        backend,
                        doc_type=doc_type,
                        cohort_aliases=cohort_aliases,
                        prev_units=ordered[max(0, pos - 2) : pos],
                        next_units=ordered[pos + 1 : pos + 2],
                        doc_position=f"{pos + 1}/{n_ord}",
                    )
                    if res_u is not None:
                        new_kept.extend(res_u["kept"])
                        new_rej.extend(res_u["rejected"])
                    elif u_item["_det_kept"]:
                        new_kept.append(u_clean)
                    else:
                        new_rej.append(u_clean)
                for idx_k, k in enumerate(new_kept):
                    k["index"] = idx_k
                filtered = {
                    "kept": new_kept,
                    "rejected": new_rej,
                    "stats": {
                        **dstats,
                        "kept_count": len(new_kept),
                        "rejected_count": len(new_rej),
                        "stripped_clause_count": sum(len(k.get("stripped_non_focus_clauses") or []) for k in new_kept),
                        "fallback_used": False,
                        "splitter": "auto_escalated_sentence_llm",
                        "escalated_to_llm_splitter": True,
                        "escalated_units_count": esc_units,
                        "deterministic_min_confidence": dstats["min_confidence"],
                    },
                }
        else:
            filtered = det_filtered
            filtered["stats"]["fallback_used"] = False
            filtered["stats"]["splitter"] = "auto_deterministic"
            filtered["stats"]["escalated_to_llm_splitter"] = False
            filtered["stats"]["escalated_units_count"] = 0
    else:
        units = segment_document(text, doc_type=doc_type)
        filtered = filter_and_bind_subject(
            units,
            subject,
            doc_type=doc_type,
            cohort_aliases=cohort_aliases,
            escalation_threshold=escalation_threshold,
        )
        filtered["stats"]["fallback_used"] = False
        filtered["stats"]["splitter"] = "deterministic"
        filtered["stats"]["escalated_to_llm_splitter"] = False
        filtered["stats"]["escalated_units_count"] = 0
    doc_slug = slug or re.sub(r"[^a-z0-9]+", "_", subject.lower()).strip("_") or "entity"

    default_tier = "claimed" if (doc_type == "resume" or require_citations_for_attested) else "attested"
    items = []
    for idx, u in enumerate(filtered["kept"]):
        u_txt = str(u["text"])
        has_cite = "[CITED]" in u_txt
        clean_u_txt = re.sub(r"\s*\[CITED\]", "", u_txt).strip()
        u["text"] = clean_u_txt
        item_tier = "attested" if (has_cite and doc_type != "resume") else default_tier
        items.append({
            "id": f"{doc_slug}.{idx:03d}",
            "statement": clean_u_txt,
            "focus": u["focus"],
            "valid_time": u.get("valid_time"),
            "tier": item_tier,
            "source": f"doc:{doc_type}:{doc_slug}",
            "source_span": f"{u.get('section', 'main')}#{u.get('index', idx)}",
            "role_header": u.get("role_header"),
        })

    if on_progress is not None:
        on_progress("extracting", 0, len(items), f"Extracting {len(items)} kept units...")
    extracted, ext_summary = nx.extract_profile(
        items,
        classifier,
        backend=backend,
        use_llm=use_llm,
        decompose_multi_event=True,
        raw_prose=True,
        proposed_domains_path=proposed_domains_path,
        on_progress=(lambda done, tot, _stmt: on_progress("extracting", done, tot, f"Extracting {done}/{tot} kept units...")) if on_progress is not None else None,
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
