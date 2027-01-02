"""Deterministic checks for the categorical faults of the LI.122 milestone reviews (G fragments, H roles read as degrees,
D results with no outcome, B acts of another). Words only, no model: shared by the bank lint, the grow guard, the credential
attacher and the extractor. Each flags candidates; only the mechanical part of a fix is applied, the rest is queued for judgment."""
from __future__ import annotations

import re
from typing import Any

RELATIONS = ("form", "content", "outcome", "setting")

_AUX = r"am|is|are|was|were|be|been|being|has|have|had|will|would|can|could|may|might|shall|should|must|did|does|do"
_IRREGULAR = (
    r"won|held|took|made|gave|went|came|saw|ran|led|met|spoke|wrote|began|became|grew|left|sang|sat|stood|taught|thought|built|"
    r"bought|brought|sold|told|found|fought|got|kept|lost|paid|read|said|sent|set|shot|spent|swam|wore|drew|drove|flew|rode|rose|"
    r"chose|broke|fell|felt|hit|put|cut|let|bore|caught|dealt|fed|fled|laid|lay|meant|sought|slept|struck|swore|threw|undertook|"
    r"oversaw|overcame|withdrew|founded|bound|wound|dug|hung|lit|quit|shook|stole|woke|wrote|knew|hid|forgot|forbade|heard|"
    r"lent|built|shut|split|spread|bid|dove|slid|spun|sprang|stuck|stung|swept|swung|tore|understood|upheld|withheld"
)
_FINITE_RX = re.compile(rf"\b(?:{_AUX}|{_IRREGULAR}|[a-z]{{2,}}ed)\b|(?<=\w)['’](?:s|re|ve|m|d|ll)\s+[a-z]+(?:ing|ed)\b")
_AGENT_NOUN_RX = re.compile(r"(?:er|or|ist|ant|eer)s?$")


def _words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", str(text or ""))


def _stem(word: str) -> str:
    w = word.casefold()
    for suffix in ("ing", "ed", "es", "s", "e"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            return w[: -len(suffix)]
    return w


def _verb_head(act: dict[str, Any]) -> str:
    words = _words(act.get("verb"))
    return words[0].casefold() if words else ""


def _is_form_of(token: str, head: str) -> bool:
    """The token is the named verb or a verbal noun of it, not an agent noun made from it ("performer" for "performed")."""
    t = token.casefold()
    if not head:
        return False
    if t == head:
        return True
    stem = _stem(head)
    return len(stem) >= 3 and t.startswith(stem) and len(t) - len(stem) <= 4 and not _AGENT_NOUN_RX.search(t[len(stem) - 1:])


def _placed(act: dict[str, Any], slots: tuple[str, ...] = RELATIONS) -> list[str]:
    rels = act.get("relations") or {}
    return [d for s in slots for d in (rels.get(s) or [])]


# --- G: fragments and vacuous acts
_ADJUNCT_RX = re.compile(r"^\W*(?:as a result of|because of|due to|owing to|thanks to|in recognition of)\b", re.I)
# "continues up the rising trajectory": a motion or continuation verb leading nowhere but up or forward
_VAGUE_RX = re.compile(r"\b(?:continu\w*|ris\w*|rose|progress\w*|advanc\w*|climb\w*|proceed\w*|mov\w*|go(?:es|ing)?|went)\s+"
                       r"(?:up|upward|upwards|forward|along|higher|ahead)\b", re.I)


def is_fragment(act: dict[str, Any]) -> bool:
    """Words that state no deed: a causal adjunct, a bare noun phrase, or a vague motion with no object."""
    span = str(act.get("span") or "").strip()
    if not span:
        return False
    low = span.casefold()
    head = _verb_head(act)
    words = _words(span)
    if _ADJUNCT_RX.search(span):
        return not _FINITE_RX.search(low)
    if len(words) <= 3 and not re.search(r"\d", span) and not _FINITE_RX.search(low) \
            and not any(_is_form_of(w, head) or w.casefold().endswith("ing") for w in words):
        # a noun phrase only: every word is a name or noun and none is the verb the act claims
        return bool(words) and bool(_AGENT_NOUN_RX.search(words[-1].casefold()) or re.match(r"(?i)^(?:a|an|the)\b", span))
    m = _VAGUE_RX.search(span)  # only when the motion word is the act's own verb ("deducted going forward" is not)
    return bool(m) and _is_form_of(m.group(0).split()[0], head) and not _placed(act, ("content", "outcome"))


# --- H: a role is not a completed degree
_ROLE_RX = re.compile(r"\b(?:fellow|student|candidate|researcher|program(?:me)? director|lecturer)\b", re.I)
_DEGREE = r"(?:ph\.?\s?d|d\.?phil|doctorate|doctoral degree|master'?s(?: degree)?|m\.?\s?sc|m\.a\.|mba|m\.?\s?phil|bachelor'?s?(?: degree)?|b\.?\s?sc|b\.a\.|diploma|degree)"
_COMPLETION_RX = re.compile(
    r"\b(?:earn(?:ed|s|ing)?|receiv(?:ed|es|ing)|award(?:ed)?|hold(?:s|er)?|holding|graduat(?:ed|es|ing|ion)|complet(?:ed|es|ing|ion)"
    r"|conferr(?:ed|ing)|obtain(?:ed|s|ing)?|gain(?:ed|ing)|defended)\b"
    rf"|\b(?:has|have|had|with)\s+(?:a|an|his|her|their)\s+{_DEGREE}", re.I
)
# a degree line ("PhD in Nursing, York, 2015"): the degree, not followed by a role word, a subject, one year and no date range
_DEGREE_LINE_RX = re.compile(
    rf"^\W*(?:[-•]\s*)?(?:education:\s*)?{_DEGREE}(?!\s+(?:fellow|student|candidate|researcher|program))\s*(?:in\b|[,(])"
    r"(?![^\n]*(?:19|20)\d\d\s*[–—-]\s*(?:(?:19|20)\d\d|present))[^\n]*\b(?:19|20)\d\d\b", re.I
)


def role_without_completion(text: str) -> bool:
    """The words name a role (study or a post) and state no completion, so they confer no degree."""
    t = str(text or "")
    return bool(_ROLE_RX.search(t)) and not _COMPLETION_RX.search(t) and not _DEGREE_LINE_RX.search(t)


def is_role_as_credential(act: dict[str, Any]) -> bool:
    cred = act.get("credential")
    return (isinstance(cred, dict) and cred.get("migrated_from") == "words"
            and str(cred.get("record") or "").startswith("cred.isced.")
            and role_without_completion(str(act.get("span") or "")))


def remove_role_degree(act: dict[str, Any], text: str) -> None:
    """Removes a degree read from a role, with what rested on it: the "strong" (conferred) outcome where no outcome domain is
    placed, and outcome words that are not the text's own."""
    del act["credential"]
    if not (act.get("relations") or {}).get("outcome") and act.get("outcome_strength") == "strong":
        act["outcome_strength"] = None
    if str(act.get("outcome_text") or "") not in text:
        act["outcome_text"] = ""


# --- D: a result with no outcome
_RESULT_RX = re.compile(
    r"(?<!to )(?<!to be )\b(?:won|wins?|winning|defeated|lost|finished\s+(?:first|second|1st|2nd)|flopped|awarded|elected)\b"
    r"|\breceived\s+the\s+(?:[\w'’.-]+\s+){0,6}?(?:prize|medal)\b", re.I
)
_QUOTED_RX = re.compile(r"\"[^\"]*\"|“[^”]*”|â€œ.*?â€\x9d?")  # a title or nickname states no result
_STRONG_VERBS = {"won", "win", "wins", "awarded", "elected"}


def is_result_without_outcome(act: dict[str, Any]) -> bool:
    return (act.get("actor") == "focus" and act.get("status") in ("occurred", "claimed")
            and bool(_RESULT_RX.search(_QUOTED_RX.sub(" ", str(act.get("span") or ""))))
            and not (act.get("relations") or {}).get("outcome") and not act.get("outcome_strength"))


def fix_result_strength(act: dict[str, Any]) -> bool:
    """Only the strength, and only where the act's own verb fixes it (won, awarded, elected): the domain is judgment."""
    head = _verb_head(act)
    if not is_result_without_outcome(act) or head not in _STRONG_VERBS or str(act.get("outcome_text") or "").strip():
        return False
    if head in ("awarded", "elected") and act.get("agency") == "producer":
        return False  # the focus conferred it on another
    act["outcome_strength"] = "strong"
    return True


# --- B: another's act ascribed to the focus
# recurring events and observances only: an institution named for or by the focus is often its own, and a naming is its honour
_EVENT_NOUNS = r"festival|lecture|lectures|memorial|day|celebration|symposium|conference|tournament|trophy|exhibition"
_NAMING_RX = re.compile(r"\b(?:named|renamed|dedicated)\b|\bin (?:his|her|their) hono", re.I)
_LEAD_CLAUSE_RX = re.compile(
    r"^(?:(?:in|on|at|after|before|during|however|later|then|also|by|as|from|with|following|since|until|when|while|although|"
    r"though|for|to|meanwhile|subsequently|eventually|finally|thus|consequently|together|despite|upon|having)\b[^,]*,\s*)+", re.I
)
_VERB = rf"(?:{_IRREGULAR}|[a-z]{{2,}}ed|says)"
_KIN_RX = re.compile(r"^(?:[Hh]is|[Hh]er|[Tt]heir|[Mm]y)\s+(?:[a-z-]+\s+){0,2}?(?:father|mother|wife|husband|brother|sister|son|"
                     r"daughter|uncle|aunt|grandfather|grandmother|teacher|mentor|friend|partner|colleague|successor|predecessor),?"
                     rf"(?:\s+[A-Z][\w'’.\-]*,?){{0,3}}\s+(?:was|is|had|has|would|{_VERB})\b")
_SUBJECT_VERB_RX = re.compile(rf"^(?P<subject>(?:[A-Z][\w'’.\-]*\s+){{1,4}}?)(?:(?:later|then|also|reportedly)\s+)?{_VERB}\b")
# capitalised words that open a sentence or a CV line without naming a person
_NOT_A_NAME = {"he", "she", "they", "his", "her", "their", "i", "we", "it", "its", "my", "the", "a", "an", "this", "these",
               "that", "held", "worked", "served", "member", "senior", "research", "education", "experience", "one", "who",
               "which", "there", "however", "also", "later", "then", "professor", "dr", "mr", "mrs", "ms", "sir", "when", "while",
               "after", "before", "in", "on", "at", "by", "as", "from", "with", "for", "to", "and", "but", "currently",
               "previously", "founder", "director", "president", "chairman", "editor", "author", "manager", "lecturer", "fellow",
               "officer", "consultant", "assistant", "associate", "head", "chief", "award", "awards", "having", "once", "now", "other",
               "actively"}


def _name_tokens(name: str) -> set[str]:
    return {t.casefold().removesuffix("'s").removesuffix("’s") for t in _words(name) if len(t) > 1 or t == "I"}


def is_act_of_another(act: dict[str, Any], focus: str) -> bool:
    """The words' subject is someone else: a named person or body, a relative, or an event named after the focus."""
    if act.get("actor") != "focus":
        return False
    names = _name_tokens(focus) - {"i", "unnamed", "subject", "the", "of", "and"}
    if not names and str(focus).strip() != "I":
        return False
    span = _LEAD_CLAUSE_RX.sub("", str(act.get("span") or "").strip().lstrip("\"'“‘-•* "))
    # an honour or deed done to the focus ("Time named him ...") is the focus's own act of receiving or undergoing it
    if act.get("agency") in ("beneficiary", "affected", "subject") and (
            _name_tokens(span) & names or re.search(r"\b(?:him|her|them|me)\b", span)):
        return False
    m = _SUBJECT_VERB_RX.match(span)
    if m:
        subject = _words(m.group("subject"))
        low = {re.split(r"['’]", w.casefold())[0] for w in subject}
        if subject and not low & names and not low & _NOT_A_NAME and not any(w.casefold().endswith(("ed", "ing")) for w in subject):
            return True
    if _KIN_RX.match(span) and not re.search(r"['’]s\b", str(focus)):
        return True
    if names and not _NAMING_RX.search(span):
        alt = "|".join(sorted(map(re.escape, names)))
        if re.match(rf"^(?:[Tt]he\s+)?(?:(?:first|second|third|annual|\d+(?:st|nd|rd|th))\s+)*(?:[A-Z][\w'’.\-]*\s+){{0,2}}(?i:{alt})(?:['’]s)?\s+"
                    rf"(?:[A-Z][\w'’\-]*\s+){{0,2}}(?i:{_EVENT_NOUNS})\b", span):
            return True
    return False


def flags(act: dict[str, Any], focus: str) -> list[str]:
    """The fault categories the words of one act show."""
    found = []
    if is_fragment(act):
        found.append("fragment_act")
    if is_role_as_credential(act):
        found.append("role_as_credential")
    if is_result_without_outcome(act):
        found.append("result_without_outcome")
    if is_act_of_another(act, focus):
        found.append("act_of_another")
    return found


def normalise_acts(acts: list[dict[str, Any]], focus: str, text: str = "") -> list[dict[str, Any]]:
    """The mechanical part of each fix, as the extractor applies it: a fragment with no relation is dropped (never a row's
    last act), a role's degree is removed, a result's strength is set where the verb fixes it; what needs judgment is marked."""
    out: list[dict[str, Any]] = []
    for i, act in enumerate(acts):
        if is_fragment(act) and not _placed(act) and (out or i + 1 < len(acts)):
            continue
        if is_role_as_credential(act):
            remove_role_degree(act, text)
        judged = [c for c in flags(act, focus) if c in ("fragment_act", "result_without_outcome", "act_of_another")]
        fix_result_strength(act)
        if judged:
            act["needs_review"] = True
        if "act_of_another" in judged:
            act["confidence"] = min(float(act.get("confidence") or 0.5), 0.5)
        out.append(act)
    return out
