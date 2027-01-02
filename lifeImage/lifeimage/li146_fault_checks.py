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


# --- second round (two random samples of 50 acts): checks that also read the row's text
_DONE = ("occurred", "ongoing")
_WORD_CHAR = r"[^\W\d_]"
HONOUR_RX = re.compile(r"^f\.(?:honours_and_public_recognition|award_\w+|winning_\w+_prize|scientific_society_prize_or_medal|"
                       r"degree_honours_and_dean_s_list|research_grant_award|scholarship_or_bursary_award|"
                       r"university_teaching_excellence_award)$")
_TEACHING_RX = re.compile(r"^(?:f|c)\.(?:\w*teach\w*|\w*mentor\w*|\w*tutor\w*|\w*coach\w*|(?!strength_)\w*training\w*)$")


def _verbs(act: dict[str, Any]) -> list[str]:
    return [w.casefold() for w in _words(act.get("verb"))]


# receipt and injury labelled as the focus's own doing
_RECEIVE = {"receive", "receives", "received", "receiving"}
_WIN = {"win", "wins", "won", "winning"}
_PASSIVE_HONOURS = r"awarded|chosen|elected|nominated|hono[u]?red"
_PASSIVE_RX = re.compile(rf"\b(?:am|is|are|was|were|be|been|being|got)\s+(?:(?!to\b)\w+ly\s+|also\s+|twice\s+|then\s+)?(?:{_PASSIVE_HONOURS})\b", re.I)
_HELPERS = {"am", "is", "are", "was", "were", "be", "been", "being", "got", "has", "have", "had", "co", "also", "twice", "then"}
_OFFICER_RX = re.compile(r"^(?:the|its|their)\s+(?:[\w\-]+\s+){0,3}?(?:director|president|chair\w*|members?|board|committee)\b", re.I)
_HARM_RX = re.compile(r"\b(?:threats?|abuse|injur\w*|wounds?|beating|punishment|sentence|criticisms?|backlash|insults?|attacks?|"
                      r"fine|blow|damage|diagnosis)\b", re.I)
_ATTENTION_RX = re.compile(r"\b(?:coverage|attention|publicity|mention|scrutiny)\b", re.I)
_BODY = r"leg|arm|knee|ankle|wrist|hip|back|neck|skull|nose|rib|ribs|foot|hand|shoulder|elbow|jaw|collarbone|ligament|tendon|bone"
_INJURY_RX = re.compile(
    r"\b(?:suffer(?:ed|s|ing)?|(?:was|were|been|got)\s+(?:\w+ly\s+)?(?:injured|wounded|diagnosed)|"
    rf"(?:fractured|tore|broke)\s+(?:(?:his|her|their|my|a|an|the)\s+)(?:\w+\s+)?(?:{_BODY}))\b"
    r"|\bwithdr(?:aw|ew|awn|awing|aws)\b[^.;]*\b(?:injur\w*|illness)\b"
    r"|\bwithdr(?:aw|ew|awn|awing|aws)\s+from\b[^.;]*\b(?:open|tournament|match|championships?|final|race|games|cup|competition)\b", re.I)


def agency_of_result(act: dict[str, Any]) -> str | None:
    """"beneficiary" for a receipt or win, "affected" for an injury or forced withdrawal, where the act says "producer"."""
    if act.get("actor") != "focus" or act.get("agency") != "producer" or act.get("status") not in (*_DONE, "claimed"):
        return None
    span, verbs = str(act.get("span") or ""), _verbs(act)
    main = next((v for v in verbs if v not in _HELPERS), "")  # the deed, not a verb the words merely mention
    if _INJURY_RX.search(span) and re.match(r"(?:suffer|withdr|injur|wound|fractur|tore|torn|broke|diagnos)", main):
        return "affected"
    if main in _RECEIVE:
        if _HARM_RX.search(span):
            return "affected"
        return None if _ATTENTION_RX.search(span) else "beneficiary"
    if main in _WIN and not re.search(r"\bto\s+win\b|\b(?:win|won|wins|winning)\s+(?:over|change)\b", span, re.I):
        return "beneficiary"
    said = f"{act.get('verb') or ''} {span}"
    honoured = bool(re.fullmatch(_PASSIVE_HONOURS, main) and (_PASSIVE_RX.search(span) or _PASSIVE_RX.search(said)))
    # "was chosen to serve": the verb is what the honour was for
    honoured = honoured or bool(main and re.search(rf"(?:{_PASSIVE_RX.pattern})\s+to\s+{re.escape(main)}\b", span, re.I))
    if honoured and not _OFFICER_RX.search(span):
        return "beneficiary"
    return None


# outcome words that are not the text's own
_TOKEN_RX = re.compile(r"[\w'’]+(?:\.[\w'’]+)*\.?")
_GENERIC = {"a", "an", "the", "of", "in", "on", "at", "to", "for", "and", "or", "as", "by", "with", "from", "his", "her", "their",
            "my", "was", "were", "is", "be", "been", "became", "become", "received", "receive", "got", "gained", "completed",
            "made", "named", "set", "won", "win", "winning", "graduated", "held", "elected", "awarded", "earned", "obtained", "trained", "appointed", "nominated", "inducted", "achieved", "he", "she", "they", "him", "them", "its", "that", "this"}


def verbatim_outcome(outcome: str, span: str, text: str) -> str:
    """The longest run of the span's own words that the outcome words repeat and that carries the result: at least half of
    their content words, among them the first; "" if none does."""
    want = [m.group(0).casefold().rstrip(".") for m in _TOKEN_RX.finditer(outcome)]
    have = list(_TOKEN_RX.finditer(span))
    low = [m.group(0).casefold().rstrip(".") for m in have]
    wanted = [k for k, w in enumerate(want) if w not in _GENERIC]
    best: tuple[int, int, int] = (0, 0, 0)  # content words, length, -start
    found = ""
    for i in range(len(low)):
        for j in range(len(want)):
            n = 0
            while i + n < len(low) and j + n < len(want) and low[i + n] == want[j + n]:
                n += 1
            content = sum(w not in _GENERIC for w in low[i:i + n])
            if not content or not j <= wanted[0] < j + n or 2 * content < len(wanted) or (content, n, -i) <= best:
                continue
            end = i + n
            while low[end - 1] in _GENERIC:
                end -= 1
            piece = span[have[i].start():have[end - 1].end()].rstrip(".")
            if piece.count("(") > piece.count(")") and span.startswith(piece + ")"):
                piece += ")"
            if piece in text:
                best, found = (content, n, -i), piece
    return found


def is_outcome_text_not_in_text(act: dict[str, Any], text: str) -> bool:
    said = str(act.get("outcome_text") or "")
    return bool(said and text) and said not in text


def top_level_nodes(act: dict[str, Any]) -> list[str]:
    return [d for d in _placed(act) if d.startswith("s.")]


def graph_parents(graph: dict[str, Any]) -> dict[str, set[str]]:
    parents: dict[str, set[str]] = {}
    for e in graph.get("edges") or []:
        if e.get("rel") == "upstream":
            parents.setdefault(str(e["source"]), set()).add(str(e["target"]))
    return parents


def remove_top_level(act: dict[str, Any], parents: dict[str, set[str]] | None = None) -> int:
    """Removes an `s.` node where a finer placement stands for it: another domain in its slot, or a descendant anywhere."""
    rels = act.get("relations") or {}
    fine = [d for d in _placed(act) if not d.startswith("s.")]

    def under(d: str, top: str) -> bool:
        seen, todo = set(), [d]
        while todo:
            for p in (parents or {}).get(todo.pop(), ()):
                if p == top:
                    return True
                if p not in seen:
                    seen.add(p)
                    todo.append(p)
        return False

    removed = 0
    for slot in RELATIONS:
        here = rels.get(slot) or []
        keep = [d for d in here if not d.startswith("s.")
                or not (any(not x.startswith("s.") for x in here) or any(under(f, d) for f in fine))]
        if len(keep) < len(here):
            removed += len(here) - len(keep)
            rels[slot] = keep
    return removed


def _sentence(span: str, text: str) -> tuple[str, str]:
    """(the sentence's words before the span, the rest of the sentence from the span on); empty when not found."""
    at = text.find(span) if span else -1
    if at < 0:
        return "", ""
    start = max((m.end() for m in re.finditer(r"[.!?][\"”’']?\s+|\n", text[:at])), default=0)
    stop = re.search(r"[.!?](?=[\"”’']?(?:\s|$))|\n", text[at + len(span.rstrip(".?!\"”’' ")):])
    end = at + len(span.rstrip(".?!\"”’' ")) + (stop.end() if stop else len(text))
    return text[start:at], text[at:end]


_ASKS = r"what|how|why|when|where|who|which|do|does|did|are|is|can|could|will|would|have|has"


def is_question_span(act: dict[str, Any], text: str = "") -> bool:
    """A question or a form's prompt, which states nothing anyone did."""
    span = str(act.get("span") or "").strip().strip("\"“”'‘’*-• ")
    before, rest = _sentence(str(act.get("span") or ""), text)
    sentence = (before + rest).strip().lstrip("\"“‘*-• ") or span
    asks = re.match(rf"(?i)(?:{_ASKS})\b", sentence)
    if span.endswith("?"):
        return bool(asks or re.match(rf"(?i)(?:{_ASKS})\b", span))
    if asks and sentence.rstrip("\"”’' ").endswith("?") and re.search(r"(?i)\byou(?:r)?\b", sentence):
        return True
    return bool(re.match(r"(?i)(?:please\s+)?(?:describe|explain|list|outline|provide|tell us|indicate|specify)\b.*\byour\b", span))


_OPINION = r"thinks?|thought|believe[sd]?|believing|feels?|felt|considers?|considered"
_OPINION_CLAUSE_RX = re.compile(
    rf"(?<!was )(?<!is )(?<!are )(?<!were )(?<!been )\b(?:{_OPINION})\b(?!\s+to be\b)\s+(?:that\b|(?:it|this|these|there|we|they|he|she)\b|"
    r"(?:[\w'’\-]+\s+){0,6}?(?:is|are|was|were|should|would|will|must|can|could|ought|to be)\b)", re.I)


def is_opinion_act(act: dict[str, Any]) -> bool:
    head = _verb_head(act)
    return (act.get("actor") == "focus" and bool(re.fullmatch(_OPINION, head))
            and bool(_OPINION_CLAUSE_RX.search(str(act.get("span") or ""))))


_ASKED = r"asked|asking|invited|inviting|urged|urging|encouraged|encouraging"
_ASKED_RX = re.compile(rf"\b(?:{_ASKED})\b(?:\s+[\w'’.\-]+){{0,10}}?\s+to\s*$", re.I)


def is_invitation(act: dict[str, Any], text: str = "") -> bool:
    """The act's words are what someone was asked to do, and the text does not say it was done."""
    head = _verb_head(act)
    span = str(act.get("span") or "").strip()
    if not head or re.fullmatch(_ASKED, head):
        return False
    before, _ = _sentence(span, text)
    inside = re.search(rf"\b(?:{_ASKED})\b(?:\s+[\w'’.\-]+){{0,10}}?\s+to\s+{re.escape(head)}", span, re.I)
    lead = _ASKED_RX.search(before + ("to " if re.match(r"(?i)to\s", span) else ""))
    if not lead and not inside:
        return False
    stem = _stem(head)
    said = text.replace(span, " ")
    return not re.search(rf"(?i)\baccepted\s+(?:the|this|his|her|their)\s+(?:invitation|offer|request)\b|\b(?:did so|obliged|complied)\b"
                         rf"|\bagreed to\s+{re.escape(stem)}|\b{re.escape(stem)}ed\b", said)


_LEARNED_RX = re.compile(r"\b(?:was|were|been|being|is|are)\s+(?:\w+ly\s+)?(?:trained|taught|mentored|tutored|coached|schooled|"
                         r"instructed)\b(?:\s+[\w'’\-]+){0,6}?\s+by\b", re.I)


def is_passive_learner(act: dict[str, Any]) -> bool:
    """"was taught by X" placed as the focus teaching or training."""
    rels = act.get("relations") or {}
    return (act.get("actor") == "focus" and bool(_LEARNED_RX.search(str(act.get("span") or "")))
            and any(_TEACHING_RX.match(d) for d in rels.get("form") or []))


_ACCUSED_RX = re.compile(r"\b(?:accus(?:ed|es|ing)\b(?:\s+[\w'’\-]+){0,4}?\s+of|alleg(?:ed|es|ing)\s+(?:that|to)\b|"
                         r"alleging\b)[^,;:]*$", re.I)
# after "said that" and "criticised X for", an "and" starts a clause of the focus's own
_SAID_RX = re.compile(r"\b(?:critici[sz](?:ed|es|ing)\b(?:\s+[\w'’\-]+){0,4}?\s+for|said that)\b(?:(?!\band\b)[^,;:])*$", re.I)
_REPORTING = re.compile(r"(?:accus|alleg|critici|said|says|say$|stat|claim|report|deni|told|describ)")


def is_allegation(act: dict[str, Any], text: str = "") -> bool:
    """The words sit inside what someone alleged, criticised or said, so they are a claim."""
    head = _verb_head(act)
    if not head or _REPORTING.match(head):
        return False
    span = str(act.get("span") or "")
    before, _ = _sentence(span, text)
    return bool(_ACCUSED_RX.search(before) or _SAID_RX.search(before)
                or re.search(rf"\ballegedly\s+(?:\w+\s+)?{re.escape(head)}", span, re.I))


def _is_honour_act(act: dict[str, Any]) -> bool:
    return any(HONOUR_RX.match(d) for d in _placed(act)) or bool(
        re.search(r"\b(?:award(?:ed)?|prize|medal|hono[u]?r\w*|trophy|named after|nominat\w+)\b", str(act.get("span") or ""), re.I))


def is_empty_focus_act(act: dict[str, Any]) -> bool:
    return (act.get("actor") == "focus" and not _placed(act) and not isinstance(act.get("credential"), dict)
            and not _is_honour_act(act))


def is_outcome_slot_missing(act: dict[str, Any]) -> bool:
    """A result is stated and neither an outcome domain nor a credential (the outcome of study) holds it."""
    if act.get("actor") != "focus" or act.get("status") not in (*_DONE, "claimed"):
        return False
    if (act.get("relations") or {}).get("outcome") or isinstance(act.get("credential"), dict):
        return False
    return bool(str(act.get("outcome_text") or "").strip()) or bool(
        _RESULT_RX.search(_QUOTED_RX.sub(" ", str(act.get("span") or ""))))


def _receives(act: dict[str, Any]) -> bool:
    return act.get("actor") == "focus" and (
        act.get("agency") in ("beneficiary", "subject") or agency_of_result(act) == "beneficiary"
        or bool(set(_verbs(act)) & (_RECEIVE | _WIN)) or bool(_PASSIVE_RX.search(f"{act.get('verb')} {act.get('span')}")))


def is_honour_in_form(act: dict[str, Any]) -> bool:
    return _receives(act) and any(HONOUR_RX.match(d) for d in (act.get("relations") or {}).get("form") or [])


def move_honour(act: dict[str, Any]) -> bool:
    if not is_honour_in_form(act):
        return False
    rels = act["relations"]
    honours = [d for d in rels["form"] if HONOUR_RX.match(d)]
    rels["form"] = [d for d in rels["form"] if d not in honours]
    rels["outcome"] = list(dict.fromkeys([*(rels.get("outcome") or []), *honours]))
    return True


def is_topic_on_honour(act: dict[str, Any]) -> bool:
    """A pure honour (no deed as form) that also paints a skill or topic."""
    rels = act.get("relations") or {}
    if not _receives(act) or any(not HONOUR_RX.match(d) for d in rels.get("form") or []):
        return False
    return (any(HONOUR_RX.match(d) for d in [*(rels.get("outcome") or []), *(rels.get("form") or [])])
            and any(not HONOUR_RX.match(d) for d in rels.get("content") or []))


def set_credential_strength(act: dict[str, Any]) -> bool:
    """A credential gained is the act's outcome, obtained or conferred: strong."""
    if not (isinstance(act.get("credential"), dict) and act.get("actor") == "focus" and act.get("status") == "occurred"
            and act.get("agency") == "beneficiary" and not act.get("outcome_strength")):
        return False
    act["outcome_strength"] = "strong"
    return True


def flags(act: dict[str, Any], focus: str, text: str = "") -> list[str]:
    """The fault categories one act shows (`text`: the row's paragraph, for the checks that read around the span)."""
    checks = (
        ("fragment_act", is_fragment(act)),
        ("role_as_credential", is_role_as_credential(act)),
        ("result_without_outcome", is_result_without_outcome(act)),
        ("act_of_another", is_act_of_another(act, focus)),
        ("wrong_agency_result", agency_of_result(act) is not None),
        ("outcome_text_not_in_text", is_outcome_text_not_in_text(act, text)),
        ("top_level_node", bool(top_level_nodes(act))),
        ("question_span", is_question_span(act, text)),
        ("opinion_act", is_opinion_act(act) and act.get("status") in _DONE),
        ("invitation_not_done", act.get("status") in _DONE and is_invitation(act, text)),
        ("passive_learner", is_passive_learner(act) and act.get("agency") != "beneficiary"),
        ("allegation_occurred", act.get("status") in _DONE and is_allegation(act, text)),
        ("empty_focus_act", is_empty_focus_act(act)),
        ("outcome_slot_missing", is_outcome_slot_missing(act)),
        ("honour_misplaced", is_honour_in_form(act)),
    )
    return [name for name, hit in checks if hit]


def review(act: dict[str, Any], focus: str, text: str = "") -> list[str]:
    """What one act still needs judgment for, the same before and after the mechanical fixes."""
    checks = (
        ("fragment_act", is_fragment(act)),
        ("result_without_outcome", is_result_without_outcome(act)),
        ("act_of_another", is_act_of_another(act, focus)),
        ("top_level_node", bool(top_level_nodes(act))),
        ("question_span", is_question_span(act, text)),
        ("opinion_act", is_opinion_act(act) and bool(_placed(act))),
        ("invitation_not_done", is_invitation(act, text)),
        ("passive_learner", is_passive_learner(act)),
        ("empty_focus_act", is_empty_focus_act(act)),
        ("outcome_slot_missing", is_outcome_slot_missing(act)),
        ("honour_misplaced", is_topic_on_honour(act)),
    )
    return [name for name, hit in checks if hit]


def fix_act(act: dict[str, Any], text: str = "", parents: dict[str, set[str]] | None = None) -> dict[str, int]:
    """The mechanical fixes of one act, in place; returns what changed, by category."""
    done: dict[str, int] = {}
    if act.get("status") in _DONE:
        if is_invitation(act, text):
            act["status"], done["invitation_not_done"] = "planned", 1
        elif is_opinion_act(act):
            act["status"], done["opinion_act"] = "claimed", 1
        elif is_allegation(act, text):
            act["status"], done["allegation_occurred"] = "claimed", 1
    agency = agency_of_result(act)
    if agency:
        act["agency"], done["wrong_agency_result"] = agency, 1
    if is_passive_learner(act) and act.get("agency") != "beneficiary":
        act["agency"], done["passive_learner"] = "beneficiary", 1
    if is_role_as_credential(act):
        remove_role_degree(act, text)
        done["role_as_credential"] = 1
    removed = remove_top_level(act, parents)
    if removed:
        done["top_level_node"] = removed
    if move_honour(act):
        done["honour_misplaced"] = 1
    if is_outcome_text_not_in_text(act, text):
        old = act["outcome_text"]
        act["outcome_text"] = verbatim_outcome(old, str(act.get("span") or ""), text)
        done["outcome_text_not_in_text" if act["outcome_text"] else "outcome_text_cleared"] = 1
    if set_credential_strength(act):
        done["credential_strength_set"] = 1
    if fix_result_strength(act):
        done["result_strength_set"] = 1
    return done


def droppable(act: dict[str, Any], text: str = "") -> str | None:
    """Why the act can be dropped without judgment: words that state no deed and place nothing, or a question."""
    if is_fragment(act) and not _placed(act):
        return "fragment_act"
    return "question_span" if is_question_span(act, text) else None


def normalise_acts(acts: list[dict[str, Any]], focus: str, text: str = "",
                   parents: dict[str, set[str]] | None = None) -> list[dict[str, Any]]:
    """The mechanical part of each fix, as the extractor applies it: a fragment with no relation or a question is dropped
    (never a row's last act), the rest is fixed in place; what needs judgment is marked."""
    out: list[dict[str, Any]] = []
    for i, act in enumerate(acts):
        if droppable(act, text) and (out or i + 1 < len(acts)):
            continue
        done = fix_act(act, text, parents)
        judged = review(act, focus, text)
        if judged or "outcome_text_cleared" in done:
            act["needs_review"] = True
        if "act_of_another" in judged:
            act["confidence"] = min(float(act.get("confidence") or 0.5), 0.5)
        out.append(act)
    return out
