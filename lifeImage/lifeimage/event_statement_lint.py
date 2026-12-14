"""Deterministic semantic & provenance linter for Life Image event statements and notes.

Guards bulk/automated event generation against nonsense predicate-object combinations
(e.g. "produced an exam", "consumed a birthday", "participant in a credential"),
taxonomy-jargon template leaks, T1 (a)-(d) denominator/cadence bugs, and privileged-rarity
or canonical-domain defects.
"""
from __future__ import annotations

import re

from . import credentials as cred
from . import library as lib

LIFE_STAGES = frozenset(lib.STAGES)
COHORTS = frozenset(lib.COHORTS)
NEGATIVE_ROLES = frozenset({"perpetrator", "victim", "investigator"})

_ADJ_SPAN = r"(?:[a-z][a-z'-]*\s+){0,3}"
_DET = r"(?:a|an|the|his|her|their|some|several|many|annual|local|official|new)\s+"

_ONTOLOGY_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "semantic.assessment_verb",
        "nonsensical verb applied to an assessment/exam",
        re.compile(
            r"\b(?:produced|manufactured|fabricated|consumed|ate|drank|ingested|wore|inhabited|lived in)\s+"
            + _DET + r"?" + _ADJ_SPAN
            + r"(?:exam|examination|quiz|assessment|oral defense|driving test|bar exam|midterm|tests?)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "semantic.credential_verb",
        "nonsensical verb or participant framing applied to a credential/award",
        re.compile(
            r"\b(?:participant in|participated in|attended|visited|played|consumed|ate|drank|ingested|wore|cooked|baked|repaired)\s+"
            + _DET + r"?" + _ADJ_SPAN
            + r"(?:credential|diploma|degree|certificate|certification|licen[cs]e|badge|medal|award|prize|fellowship|grant|scholarship|accreditation)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "semantic.milestone_verb",
        "nonsensical verb applied to a milestone/ceremony",
        re.compile(
            r"\b(?:consumed|ate|drank|ingested|manufactured|fabricated|installed|repaired|operated|graduated from)\s+"
            + _DET + r"?" + _ADJ_SPAN
            + r"(?:birthday|anniversary|wedding|funeral|graduation|retirement|holiday|ceremony|commencement|baptism)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "semantic.illness_harm_verb",
        "nonsensical celebratory/consumptive verb applied to an illness or harm",
        re.compile(
            r"\b(?:consumed|ate|drank|graduated from|celebrated|earned|was awarded|won)\s+"
            + _DET + r"?" + _ADJ_SPAN
            + r"(?:illness|disease|injury|fracture|depression|flu|asthma|diabetes|hypertension|burglary|assault|robbery|fraud|theft|embezzlement|arson)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "semantic.occupation_verb",
        "nonsensical object verb applied to an occupation title",
        re.compile(
            r"\b(?:consumed|ate|drank|graduated from|attended|participated in|manufactured)\s+"
            + _DET + r"?" + _ADJ_SPAN
            + r"(?:nurse|doctor|physician|surgeon|teacher|electrician|carpenter|plumber|engineer|accountant|lawyer|chef|farmer|firefighter|paramedic|pharmacist)s?\b",
            re.IGNORECASE,
        ),
    ),
)

_TEMPLATE_LEAKS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "template.jargon_phrase",
        "mechanical taxonomy/template phrasing in statement",
        re.compile(
            r"\b(?:engaged in the activity of|performed the domain|in the category of|activity code|"
            r"participant in (?:a|an|the) (?:credential|degree|diploma|certificate|licen[cs]e|award|certification)|"
            r"post-secondary non-tertiary|short-cycle general programme|pre-compulsory early childhood|"
            r"social protection R&D|R&D economic affairs|international classification standards|lower secondary vocational)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "template.taxonomy_acronym",
        "raw taxonomy/dataset acronym leaked into statement prose",
        re.compile(r"\b(?:ISCO|NACE|ATUS|HETUS|ICATUS|O\*NET|ESCO|Eurostat|ISCED|COFOG|OECD|FOS)\b|\bFORD\b(?:\s+\d+(?:\.\d+)?)?"),
    ),
    (
        "template.placeholder",
        "unresolved placeholder or domain identifier in statement",
        re.compile(r"(\{[a-zA-Z0-9_ -]+\}|\[[a-zA-Z0-9_ -]+\]|\b[csf]\.[a-z][a-z0-9_]+\b|\b[a-z]+_[a-z]+_[a-z_]+\b)"),
    ),
    (
        "template.role_colon_prefix",
        "headline/bullet colon prefix on role noun",
        re.compile(r"^[A-Z][A-Za-z\s-]{2,35}:\s+[A-Z]"),
    ),
    (
        "template.static_job_desc",
        "static document description instead of human life event",
        re.compile(r"\bjob description\b.*\blisted\b", re.IGNORECASE),
    ),
    (
        "template.ai_filler_scaffold",
        "synthetic AI filler scaffold phrasing",
        re.compile(r"\b(?:was observed working|to solve a complex problem)\b", re.IGNORECASE),
    ),
)

# LI.127: statements are natural concrete acts, never the registry class pasted into a sentence.
_CLASS_NOUN = r"(?:professional|specialist|worker|technician|associate|clerk|operator|manager|laborer|labourer|official|officer|assistant|driver|analyst|engineer|developer|clinician|coordinator|administrator|practitioner|farmer)s?"
_CLASS_LABEL_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    (
        "class_label.and_or_list",
        "list of occupations joined by or/and before a class noun (registry label pasted)",
        re.compile(
            r"\bas\s+an?\s+(?:[\w&'-]+,?\s+){0,5}?[\w&'-]+,?\s+(?:or|and)\s+(?:[\w&'-]+\s+){0,3}?" + _CLASS_NOUN + r"\b",
            re.IGNORECASE,
        ),
    ),
    (
        "class_label.or_list",
        "'or' list of occupations after 'as a' (registry label pasted)",
        re.compile(r"\bas\s+an?\s+(?:[\w&'-]+\s+){0,4}?[\w&'-]+\s+or\s+[\w&'-]+\b", re.IGNORECASE),
    ),
    (
        "class_label.slash_list",
        "slash or and/or between words (occupation list pasted)",
        re.compile(r"\b[A-Za-z][A-Za-z-]*\s*/\s*[A-Za-z][A-Za-z-]*\b"),
    ),
    (
        "class_label.registry_jargon",
        "registry jargon (associate professional, clerical support) in statement",
        re.compile(r"\b(?:associate professionals?|clerical support|elementary occupations?|plant and machine operators?)\b", re.IGNORECASE),
    ),
    (
        "class_label.doubled_verb",
        "doubled verb (works ... working)",
        re.compile(r"\b(work|serv|operat|labou?r|act)(?:s|es|ed|ing)?\s+(?:\w+ly\s+)?\1(?:ing)\b", re.IGNORECASE),
    ),
)

# LI.122: an event a person has at most once in a life carries the stock (ever had it) and per lifetime.
_LIFETIME_ONCE_RE = re.compile(
    r"\bgraduat(?:es|ed|ing|ion)\b|\bcommencement\b|"
    r"\b(?:receiv(?:es|ed|ing)|earn(?:s|ed|ing)|awarded|accept(?:s|ed|ing)|complet(?:es|ed|ing))\s+(?:his|her|their|a|an)\s+(?:[\w'-]+\s+){0,6}?"
    r"(?:diploma|degree|doctorate|PhD|qualification)\b|\bis awarded (?:his|her|their) (?:[\w'-]+\s+){0,4}?(?:doctorate|PhD|degree)\b|"
    r"\bgave birth\b|\bgiving birth\b|\bbirth of (?:a|her|his|their)\b|\bnewborn\b|"
    r"\b(?:died|dies|passed away|passes away)\b|\bdeath of\b|\bend-of-life\b|\bpalliative\b|\bhospice\b",
    re.IGNORECASE,
)
_FLOW_WORDS_RE = re.compile(r"\b(?:annual|annually|yearly|per[ -]year|a year|each year|incidence|flow|graduating cohort|graduates?\s*/)\b", re.IGNORECASE)
_STOCK_WORDS_RE = re.compile(r"\b(?:stock|ever)\b", re.IGNORECASE)


def is_lifetime_once(statement: str) -> bool:
    return bool(isinstance(statement, str) and _LIFETIME_ONCE_RE.search(statement))


def _check_lifetime_once(statement: str, freq: dict | None, basis: str) -> list[dict]:
    if not is_lifetime_once(statement):
        return []
    errs: list[dict] = []
    if isinstance(freq, dict) and freq.get("per") in ("day", "week", "month", "year"):
        errs.append(_err("lifetime.frequency_per", f"a lifetime-once event cannot occur per {freq.get('per')}; use per lifetime"))
    if isinstance(basis, str) and _FLOW_WORDS_RE.search(basis) and not _STOCK_WORDS_RE.search(basis):
        errs.append(_err("lifetime.share_flow", "a lifetime-once event's share must be the stock (ever had it), not an annual incidence or flow"))
    return errs


_DUP_WORD_RE = re.compile(r"\b(a|an|the|in|on|at|to|for|with|and|or|of|by|every|each)\s+\1\b", re.IGNORECASE)
_BAD_DET_COMBO_RE = re.compile(r"\b(?:a\s+an|an\s+a|the\s+the)\b", re.IGNORECASE)
_A_BEFORE_VOWEL_RE = re.compile(r"\ba\s+([a-z]+)\b", re.IGNORECASE)
_A_VOWEL_OK_PREFIXES = ("uni", "use", "usu", "uk", "ut", "eu", "one", "once", "ubi", "ura", "ure", "uro")
_SYNTHETIC_STR_RE = re.compile(r"\b(TODO|TBD|placeholder|example\.com)\b", re.IGNORECASE)
_ORG_ACTOR_RE = re.compile(
    r"\b(?:Initiative|Board|Committee|Foundation|Council|Association|Department|Ministry|Agency|Institute|Corporation|Company|Commission|Organization|Organisation)\b"
)
_PERSON_TITLE_END_RX = re.compile(
    r"\b(?:Official|Officer|Director|Manager|Coordinator|Representative|Researcher|Member|Worker|Analyst|Specialist|Clerk|Inspector|Advisor|Adviser|Head|Chief|Chair|Secretary|Minister)$",
    re.IGNORECASE,
)


def _err(code: str, message: str) -> dict:
    return {"code": code, "message": message, "severity": "error"}


def lint_statement(statement: str, focus: str) -> list[dict]:
    """Check a single natural-language event statement for semantic nonsense, leaks, and fluency."""
    errs: list[dict] = []
    if not isinstance(statement, str) or not statement.strip():
        return [_err("fluency.empty", "statement must be a non-empty string")]
    s = statement.strip()
    if "\n" in s or "\r" in s:
        errs.append(_err("fluency.multiline", "statement must be a single line"))
    if not (45 <= len(s) <= 340):
        errs.append(_err("fluency.length", f"statement length {len(s)} outside [45, 340]"))
    if not (s[0].isupper() or s[0].isdigit()):
        errs.append(_err("fluency.capitalization", "statement must start uppercase or with an age/number"))
    if s[-1] not in ".!?":
        errs.append(_err("fluency.punctuation", "statement must end with terminal punctuation"))

    if not isinstance(focus, str) or not focus.strip():
        errs.append(_err("focus.missing", "focus must be non-empty"))
    elif focus.strip() not in s:
        errs.append(_err("focus.not_in_statement", f"focus {focus!r} not found verbatim in statement"))
    elif _ORG_ACTOR_RE.search(focus.strip()) and not _PERSON_TITLE_END_RX.search(focus.strip()):
        errs.append(_err("template.org_actor", f"focus {focus!r} names an organization rather than an individual human"))

    if _DUP_WORD_RE.search(s):
        errs.append(_err("fluency.duplicate_word", f"duplicate adjacent word: {_DUP_WORD_RE.search(s).group(0)!r}"))
    if _BAD_DET_COMBO_RE.search(s):
        errs.append(_err("fluency.determiner", f"bad determiner pair: {_BAD_DET_COMBO_RE.search(s).group(0)!r}"))
    for m in _A_BEFORE_VOWEL_RE.finditer(s):
        nxt = m.group(1).lower()
        if nxt[0] in "aeiou" and not nxt.startswith(_A_VOWEL_OK_PREFIXES) and m.group(1).isupper() is False:
            # Skip single letters/abbreviations starting with lowercase vowel rarely, focus on normal words >=2 chars
            if len(nxt) >= 2:
                errs.append(_err("fluency.article_a_an", f"likely missing 'an' before {m.group(1)!r}"))
                break

    for code, msg, pat in _ONTOLOGY_RULES:
        m = pat.search(s)
        if m:
            errs.append(_err(code, f"{msg}: {m.group(0)!r}"))

    for code, msg, pat in _TEMPLATE_LEAKS:
        m = pat.search(s)
        if m:
            errs.append(_err(code, f"{msg}: {m.group(0)!r}"))

    for code, msg, pat in _CLASS_LABEL_RULES:
        m = pat.search(s)
        if m:
            errs.append(_err(code, f"{msg}: {m.group(0)!r}"))

    return errs


def _check_cadence_alignment(statement: str, freq: dict | None) -> list[dict]:
    if not isinstance(freq, dict):
        return [_err("notes.frequency_missing", "notes.frequency object is required")]
    per = freq.get("per")
    typical = freq.get("typical")
    if per not in lib.PER:
        return [_err("notes.frequency_per", f"invalid frequency.per {per!r}")]
    if not isinstance(typical, (int, float)) or isinstance(typical, bool) or typical <= 0:
        return [_err("notes.frequency_typical", f"frequency.typical must be > 0, got {typical!r}")]

    if per == "lifetime" and is_lifetime_once(statement):
        return []  # an annual ceremony does not make the person's own event yearly
    s = statement.lower()
    errs: list[dict] = []
    if re.search(r"\b(every\s+weekday|each\s+weekday|weekdays)\b", s):
        if not ((per == "week" and 4 <= typical <= 6) or per == "day"):
            errs.append(_err("cadence.weekday_mismatch", f"weekday phrasing mismatches frequency={freq}"))
    elif re.search(r"\b(every\s+day|each\s+day|daily|every\s+morning|every\s+evening|every\s+night)\b", s):
        if not (per == "day" or (per == "week" and typical >= 5)):
            errs.append(_err("cadence.daily_mismatch", f"daily phrasing mismatches frequency={freq}"))
    elif re.search(
        r"\b(?<![a-z-])(?:weekly|once\s+a\s+week|twice\s+a\s+week|three\s+times\s+a\s+week|"
        r"(?:every|each)\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekend))\b",
        s,
    ):
        if per != "week":
            errs.append(_err("cadence.weekly_mismatch", f"weekly phrasing mismatches frequency={freq}"))
    elif re.search(r"\b(monthly|once\s+a\s+month|every\s+month|each\s+month)\b", s):
        if not (per == "month" or (per == "year" and 10 <= typical <= 14)):
            errs.append(_err("cadence.monthly_mismatch", f"monthly phrasing mismatches frequency={freq}"))
    elif re.search(r"\b(annual|annually|once\s+a\s+year|every\s+year|each\s+year|yearly)\b", s):
        if per != "year":
            errs.append(_err("cadence.annual_mismatch", f"annual phrasing mismatches frequency={freq}"))
    elif re.search(r"\b(once\s+in\s+(?:a|his|her|their)\s+lifetime|for\s+the\s+first\s+time\s+in\s+(?:his|her|their)\s+life)\b", s):
        if per not in ("lifetime", "year"):
            errs.append(_err("cadence.lifetime_mismatch", f"lifetime phrasing mismatches frequency={freq}"))
    return errs


def _check_privileged_rarities(pv: dict) -> list[dict]:
    errs: list[dict] = []
    if "share_global_by_stage" in pv:
        gs = pv["share_global_by_stage"]
        if not isinstance(gs, dict) or not gs:
            errs.append(_err("rarity.stage_empty", "share_global_by_stage must be a non-empty mapping"))
        else:
            for k, v in gs.items():
                if k not in COHORTS:
                    errs.append(_err("rarity.stage_key", f"invalid stage key {k!r} in share_global_by_stage"))
                if not isinstance(v, (int, float)) or isinstance(v, bool) or not (0 < v <= 1.0):
                    errs.append(_err("rarity.stage_val", f"invalid share_global_by_stage[{k!r}]={v!r}"))
    if "share_by_relative_age" in pv:
        sra = pv["share_by_relative_age"]
        if "typical_age" not in pv:
            errs.append(_err("rarity.rel_age_missing_typical", "share_by_relative_age requires typical_age"))
        if not isinstance(sra, list) or len(sra) < 2:
            errs.append(_err("rarity.rel_age_shape", "share_by_relative_age must be a list of >=2 [rel_age, share] pairs"))
        else:
            prev = 0.0
            for pt in sra:
                if not isinstance(pt, (list, tuple)) or len(pt) != 2:
                    errs.append(_err("rarity.rel_age_point", f"invalid point {pt!r} in share_by_relative_age"))
                    break
                a, sh = pt
                if not (isinstance(a, (int, float)) and a > prev and a <= 100 and isinstance(sh, (int, float)) and 0 < sh <= 1.0):
                    errs.append(_err("rarity.rel_age_order", f"non-increasing or out-of-range point {pt!r} in share_by_relative_age"))
                    break
                prev = float(a)
    if "context_rates" in pv:
        cr = pv["context_rates"]
        if not isinstance(cr, dict) or not cr:
            errs.append(_err("rarity.context_empty", "context_rates must be a non-empty dict"))
        else:
            for key, entries in cr.items():
                if key not in cred.CONTEXT_RATE_KEYS:
                    errs.append(_err("rarity.context_key", f"invalid context_rates key {key!r}"))
                    continue
                if not isinstance(entries, dict) or not entries:
                    errs.append(_err("rarity.context_sub_empty", f"context_rates[{key!r}] must be non-empty"))
                    continue
                for lbl, ent in entries.items():
                    if not isinstance(ent, dict) or "share" not in ent or not (isinstance(ent["share"], (int, float)) and 0 < ent["share"] <= 1.0):
                        errs.append(_err("rarity.context_share", f"invalid share in context_rates[{key!r}][{lbl!r}]"))
    return errs


def lint_event_record(
    rec: dict,
    *,
    coarse_ids: set[str],
    fine_ids: set[str],
    strict_credentials: bool = True,
) -> list[dict]:
    """Validate statement semantics plus full T1 (a)-(d), domain, and privileged-rarity rules."""
    errs = lint_statement(rec.get("statement", ""), rec.get("focus", ""))

    # Domain checks
    doms = rec.get("intended_domains")
    known = coarse_ids | fine_ids
    if not isinstance(doms, list) or not doms:
        errs.append(_err("domain.empty", "intended_domains must be a non-empty list"))
    else:
        for d in doms:
            did = d.get("id") if isinstance(d, dict) else None
            if did not in known:
                errs.append(_err("domain.unknown", f"unknown domain id {did!r}"))
            if isinstance(d, dict) and "confidence" in d:
                dc = d["confidence"]
                if not isinstance(dc, (int, float)) or isinstance(dc, bool) or not (0.0 < float(dc) < 1.0):
                    errs.append(_err("domain.confidence", f"intended_domains confidence must be in (0, 1), got {dc!r}"))

    # Negative utility track check (LI.125)
    if rec.get("track") == "negative_utility" and rec.get("negative_role") not in NEGATIVE_ROLES:
        errs.append(_err("track.negative_role", f"negative_utility requires role in {sorted(NEGATIVE_ROLES)}"))

    notes = rec.get("notes") or {}
    pv = notes.get("prevalence") or {}
    sp = pv.get("share_pure")
    se = pv.get("share_engaged")
    if not (isinstance(sp, (int, float)) and 0 < sp <= 1.0):
        errs.append(_err("rarity.share_pure", f"share_pure missing or invalid: {sp!r}"))
    if not (isinstance(se, (int, float)) and 0 < se <= 1.0):
        errs.append(_err("rarity.share_engaged", f"share_engaged missing or invalid: {se!r}"))
    if isinstance(sp, (int, float)) and isinstance(se, (int, float)) and se + 1e-9 < sp:
        errs.append(_err("rarity.share_order", f"share_engaged={se} < share_pure={sp}"))

    # Denominator check (T1 a, d)
    den = pv.get("denominator")
    if not isinstance(den, dict) or not {"population", "share_of_population", "source"} <= set(den):
        errs.append(_err("rarity.denominator", "notes.prevalence.denominator must define population, share_of_population, source"))
    else:
        ds = den.get("share_of_population")
        if not (isinstance(ds, (int, float)) and 0 < ds <= 1.0):
            errs.append(_err("rarity.denominator_share", f"invalid denominator.share_of_population={ds!r}"))
        elif abs(float(ds) - 1.0) <= 1e-6 and pv.get("cohort") != "all":
            errs.append(_err("rarity.cohort_all", f"denominator=1.0 requires cohort='all', got {pv.get('cohort')!r}"))
        if strict_credentials and (not isinstance(den.get("source"), str) or "http" not in den["source"]):
            errs.append(_err("rarity.denominator_source", "denominator.source must carry a source URL"))
        elif not isinstance(den.get("source"), str) or not den["source"].strip():
            errs.append(_err("rarity.denominator_source", "denominator.source must be non-empty"))

        sub_ent = (pv.get("context_rates") or {}).get("demographics", {}).get("subpopulation_rate")
        if isinstance(sub_ent, dict) and isinstance(sub_ent.get("share"), (int, float)) and isinstance(sp, (int, float)) and isinstance(ds, (int, float)):
            expected = float(sub_ent["share"]) * float(ds)
            tol = max(0.002, 0.025 * sp)
            if abs(expected - float(sp)) > tol:
                errs.append(_err("rarity.subpop_conversion", f"subpop {sub_ent['share']} * den {ds} = {expected:.6f} != share_pure {sp}"))
            if float(ds) < 0.99 and isinstance(se, (int, float)) and abs(float(se) - float(sub_ent["share"])) < 1e-6 and float(se) > float(sp) + 1e-4:
                errs.append(_err("rarity.unconverted_engaged", f"share_engaged={se} mirrors unconverted subpopulation rate while share_pure={sp}"))

    if strict_credentials:
        pv_for_cred = {k: v for k, v in pv.items() if k != "denominator"}
        try:
            cred._validate_prevalence_checked(pv_for_cred)
        except Exception as exc:
            errs.append(_err("rarity.cred_schema", str(exc)))

    errs.extend(_check_privileged_rarities(pv))
    errs.extend(_check_cadence_alignment(rec.get("statement", ""), notes.get("frequency")))
    errs.extend(_check_lifetime_once(rec.get("statement", ""), notes.get("frequency"), pv.get("basis", "")))

    # Reject synthetic placeholder strings in provenance
    for txt in (pv.get("basis", ""), (pv.get("source") or {}).get("name") or "", (pv.get("source") or {}).get("url") or ""):
        if isinstance(txt, str) and _SYNTHETIC_STR_RE.search(txt):
            errs.append(_err("provenance.placeholder", f"placeholder text found in provenance: {txt!r}"))

    return errs
