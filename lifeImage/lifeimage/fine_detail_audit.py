"""Fine-detail preservation auditing, auto-proposal emission, & approved reincorporation (LI.133).

Author Rulings:
  1. If an extraction loses salient fine details, it FAILS (`fine_detail_loss`). Even when
     dedicated fine domains do not yet exist in the taxonomy, missing fine details MUST enter
     as structured `proposed_domains` and queue for domain refinement (`proposal_key` + `source_event_ids`).
  2. When proposed fine domains stick (`accept_new_fine` / `accept_alias` / canonical `fine_v1`),
     existing local entries automatically reincorporate the approved fine domains into `fine_domains`
     and `reincorporated_fine_domains`, keeping clean bidirectional traces.
"""
from __future__ import annotations

import functools
import json
import os
import re
from pathlib import Path
from typing import Any

from . import bank_v4_overlay as b4o
from .render.basemap import load_fine
from .validate import norm_label

VALID_RELATIONS: tuple[str, ...] = ("form", "content", "outcome", "setting", "competence", "impacted")

_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "but", "for", "with", "from", "into", "onto", "upon",
    "over", "under", "across", "through", "during", "while", "after", "before", "since",
    "between", "among", "about", "against", "around", "near", "within", "without", "by",
    "at", "in", "on", "of", "to", "as", "out", "up", "down", "off", "back", "away",
    "along", "toward", "towards", "above", "below", "beyond", "that", "which", "who",
    "whom", "whose", "what", "when", "where", "how", "why", "than", "then", "also",
    "very", "more", "most", "much", "many", "some", "several", "various", "other",
    "another", "each", "every", "all", "both", "few", "own", "such", "same", "different",
    "particular", "certain", "specific", "local", "regional", "national", "international",
    "global", "municipal", "public", "private", "general", "common", "main", "major",
    "minor", "new", "old", "early", "late", "year-old", "years-old", "months-old",
    "consenting", "following", "observed", "attended", "ends", "meet", "recorded",
    "first", "second", "third", "six", "two", "three", "four", "five", "seven", "eight",
    "nine", "ten", "one", "area", "areas", "way", "ways", "part", "parts", "thing",
    "things", "role", "roles", "work", "works", "task", "tasks", "project", "projects",
    "effort", "efforts", "activity", "activities", "lifestyle", "depending", "based",
    "person", "people", "individual", "individuals", "entity", "group", "groups", "team",
    "teams", "staff", "members", "junior", "senior", "daily", "weekly", "monthly",
    "annual", "year", "years", "month", "months", "week", "weeks", "day", "days",
    "time", "times", "present", "current", "past", "later", "earlier", "there", "here",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december",
    "morning", "afternoon", "evening", "night", "noon", "midnight", "weekend", "weekends",
    "weekday", "weekdays", "today", "yesterday", "tomorrow", "recently", "finally",
    "eventually", "frequently", "regularly", "often", "always", "never", "almost",
    "once", "twice", "every", "nearby", "modest", "usual", "regular", "standard",
    "basic", "simple", "long-awaited", "hearty", "prestigious", "upcoming", "successful",
    "torn", "raw", "fresh", "crisp", "bright", "large", "small", "larger", "smaller",
    "quiet", "busy", "downtown", "multi-year", "original", "latest", "distinct",
    "robust", "formal", "active", "personal", "thoughtful", "official", "commercial",
    "wooded", "dry", "wet", "hot", "cold", "warm", "cool", "high", "low", "full",
    "securely", "carefully", "quietly", "slowly", "quickly", "actively", "directly",
    "safely", "cleanly", "accurately", "independently", "especially", "nearly",
    "she", "he", "they", "we", "i", "you", "her", "his", "their", "our", "my", "its",
    "hers", "theirs", "ours", "him", "them", "us", "me",
})

_FLUFF_EDGE_ADJECTIVES = frozenset({
    "hearty", "prestigious", "upcoming", "successful", "modest", "torn", "raw",
    "fresh", "crisp", "bright", "large", "small", "larger", "smaller", "quiet",
    "busy", "nearby", "downtown", "multi-year", "long-awaited", "basic", "regular",
    "standard", "original", "latest", "various", "distinct", "robust", "specific",
    "formal", "active", "personal", "thoughtful", "official", "standardized", "standardised",
    "wooded", "dry", "good", "bad", "big", "little", "nice", "great", "important",
})

_GENERIC_VERBS = frozenset({
    "is", "was", "were", "are", "be", "been", "being", "am", "has", "have", "had",
    "do", "does", "did", "done", "doing", "make", "makes", "made", "making", "get",
    "gets", "got", "use", "uses", "used", "using", "work", "worked", "working",
    "drives", "drive", "drove", "driving", "scrolled", "scroll", "scrolling",
    "shared", "share", "sharing", "observed", "observe", "observing",
    "rehearses", "rehearse", "rehearsing", "borrows", "borrow", "borrowing",
    "attended", "attend", "attending", "participated", "participate", "participating",
    "study", "studies", "studied", "studying", "research", "researches", "researched",
    "researching", "investigate", "investigates", "investigated", "investigating",
    "analyze", "analyzes", "analyzed", "analyzing", "analyse", "analyses", "analysed",
    "lead", "leads", "led", "leading", "manage", "manages", "managed", "managing",
    "coordinate", "coordinates", "coordinated", "coordinating", "supervise", "supervises",
    "supervised", "supervising", "provide", "provides", "provided", "providing",
    "clean", "cleans", "cleaned", "cleaning", "complete", "completes", "completed",
    "completing", "pass", "passes", "passed", "passing", "earn", "earns", "earned",
    "earning", "receive", "receives", "received", "receiving", "win", "wins", "won",
    "build", "builds", "built", "building", "create", "creates", "created", "creating",
    "develop", "develops", "developed", "developing", "design", "designs", "designed",
    "teach", "teaches", "taught", "teaching", "mentor", "mentors", "mentored",
    "train", "trains", "trained", "training", "serve", "serves", "served", "serving",
    "help", "helps", "helped", "helping", "support", "supports", "supported",
    "assist", "assists", "assisted", "assisting", "perform", "performs", "performed",
    "conduct", "conducts", "conducted", "conducting", "operate", "operates", "operated",
    "maintain", "maintains", "maintained", "review", "reviews", "reviewed", "run", "runs",
    "ran", "live", "lives", "lived", "born", "raised", "grew", "grow", "spent", "spend",
    "spends", "spending", "browse", "browses", "browsed", "browsing", "log", "logs",
    "logged", "logging", "unpack", "unpacks", "unpacked", "unpacking", "visit", "visits",
    "visited", "visiting", "compare", "compares", "compared", "comparing", "check", "checks",
    "checked", "checking", "walk", "walks", "walked", "walking", "read", "reads", "reading",
    "examine", "examines", "examined", "examining", "purchase", "purchases", "purchased",
    "pay", "pays", "paid", "paying", "sort", "sorts", "sorted", "sorting", "organize",
    "organizes", "organized", "organizing", "join", "joins", "joined", "joining",
    "submit", "submits", "submitted", "submitting", "hang", "hangs", "hung", "measure",
    "measures", "measured", "affect", "affects", "affected", "affecting", "eat", "eats",
    "ate", "eaten", "hold", "holds", "held", "take", "takes", "took", "taken", "include",
    "includes", "included", "become", "becomes", "became", "remain", "remains", "wait",
    "waits", "waited", "waiting", "prepare", "prepares", "prepared", "preparing",
    "tests", "test", "tested", "inspected", "inspect", "inspects", "protect", "protects",
    "protected", "mend", "mends", "mended", "hike", "hikes", "hiked", "derives", "derive",
    "derived", "ensure", "ensures", "ensured", "track", "tracks", "tracked", "compile",
    "compiles", "compiled", "monitor", "monitors", "monitored", "identify", "identifies",
    "identified", "refine", "refines", "refined", "applied", "apply", "applies",
    "assigned", "assign", "assigns", "chairs", "chair", "chaired", "operates",
    "drops", "drop", "dropped", "submits", "publishes", "publish", "published",
    "analyzes", "laces", "lace", "laced", "sits", "sit", "sat", "met", "meet", "meets",
    "opened", "open", "opens", "describe", "describes", "described", "draft", "drafted",
    "produce", "produces", "produced", "shape", "shapes", "shaped", "explain", "explained",
    "founded", "established", "launched", "organized", "organised", "published", "wrote",
    "saw", "see", "sees", "seen", "told", "tell", "tells", "asked", "ask", "asks",
    "showed", "show", "shows", "sent", "send", "sends", "brought", "bring", "brings",
})

_DOMAIN_GERUND_NOUNS = frozenset({
    "mining", "nursing", "welding", "coding", "baking", "farming", "fishing",
    "teaching", "cleaning", "testing", "monitoring", "planning", "trading",
    "cooking", "sewing", "milling", "accounting", "banking", "engineering",
    "publishing", "broadcasting", "counseling", "counselling", "training",
    "hiking", "sailing", "cycling", "swimming", "gardening", "crafting",
    "printing", "brewing", "pipetting", "canning", "plumbing", "wiring",
    "carpentry", "roasting", "composting", "tutoring", "mentoring", "nursing",
})

_VAGUE_META_PHRASES = frozenset({
    "prices", "returns", "parents", "larger world", "dry season", "commercial district",
    "raw texture", "successful integration", "multi-year proposal", "development centre",
    "patient symptoms", "growth patterns", "welfare needs", "risk youth",
    "thoughtful comment", "trade inside jokes", "life path numbers", "upcoming clinical trial",
    "vital signs", "daily decisions", "everyday life", "local area", "local community",
})

_GENERIC_HEAD_NOUNS = frozenset({
    "needs", "patterns", "decisions", "world", "season", "comment", "comments",
    "symptoms", "returns", "prices", "integration", "centre", "center", "district",
    "texture", "proposal", "fellow", "fellows", "trip", "steps", "notes", "levels",
})

_NON_FOCUS_REL_CLAUSE_RX = re.compile(
    r"\b(?:for|to|with|by|from|under|of|at)\s+(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}|(?:an?|the)\s+(?:[A-Za-z-]+\s+){0,2}[A-Za-z-]+)\s*,?\s*who\b[^.!?]*"
)
_AGE_PHRASE_RX = re.compile(
    r"\b(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[-\s]+(?:one|two|three|four|five|six|seven|eight|nine))?|"
    r"(?:ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"one|two|three|four|five|six|seven|eight|nine)|\d+)[-\s]+(?:years?|months?)[-\s]+old\b",
    re.I,
)
_LEADING_PERSON_VERB_RX = re.compile(
    r"^\s*(?:\d+[-\s]+year[-\s]+old\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?(?=\s+(?:[a-z]{3,}(?:ed|s|es|ing)|was|were|has|had|is|are)\b)"
)
_YEAR_OR_NUM_RX = re.compile(r"^\d+$|^(?:19|20)\d{2}s?$")
_SALIENT_SUFFIX_RX = re.compile(
    r"(?:ology|iology|graphy|nomy|iatry|istics|craft|ware|culture|biosis|tomy|scopy|therapy|metry|phobia|kinesis|mancy|logy|cide|phile|ics|making|breeding|keeping)$",
    re.I,
)
_GENERIC_SINGLE_WORDS = frozenset({
    "document", "documents", "application", "applications", "finding", "findings",
    "patient", "patients", "attend", "attends", "attending", "attended", "ensure",
    "ensuring", "compliance", "report", "reports", "study", "studies", "research",
    "project", "projects", "system", "systems", "process", "processes", "program",
    "programs", "programme", "programmes", "data", "work", "works", "service",
    "services", "activity", "activities", "event", "events", "session", "sessions",
    "client", "clients", "customer", "customers", "student", "students", "people",
    "person", "record", "records", "file", "files", "form", "forms", "plan",
    "plans", "policy", "policies", "standard", "standards", "evidence", "analysis",
    "review", "reviews", "training", "support", "treatment", "care", "management",
    "practice", "practices", "design", "development", "operations", "equipment",
    "tools", "materials", "products", "goods", "items", "issues", "cases",
    "results", "details", "notes", "information", "knowledge", "skills",
    "experience", "history", "culture", "language", "tradition", "traditions",
    "opportunity", "opportunities", "statement", "statements", "department",
    "center", "centre", "facility", "community", "society", "country",
})
_LEADING_ACTION_VERBS = frozenset({
    "ensure", "ensures", "ensured", "ensuring", "verify", "verifies", "verified",
    "verifying", "conduct", "conducts", "conducted", "conducting", "compile",
    "compiles", "compiled", "compiling", "manage", "manages", "managed",
    "managing", "provide", "provides", "provided", "providing", "develop",
    "develops", "developed", "developing", "improve", "improves", "improved",
    "improving", "support", "supports", "supported", "supporting", "coordinate",
    "coordinates", "coordinated", "coordinating", "analyze", "analyzes",
    "analyzed", "analyzing", "analyse", "analyses", "analysed", "analysing",
    "review", "reviews", "reviewed", "reviewing", "check", "checks", "checked",
    "checking", "obtain", "obtains", "obtained", "obtaining", "prepare",
    "prepares", "prepared", "preparing", "submit", "submits", "submitted",
    "submitting", "complete", "completes", "completed", "completing", "attend",
    "attends", "attended", "attending", "perform", "performs", "performed",
    "performing", "create", "creates", "created", "creating", "build", "builds",
    "built", "building", "maintain", "maintains", "maintained", "maintaining",
    "follow", "follows", "followed", "following", "apply", "applies", "applied",
    "applying", "use", "uses", "used", "using", "help", "helps", "helped",
    "helping", "assist", "assists", "assisted", "assisting", "make", "makes",
    "made", "making", "take", "takes", "took", "taken", "taking", "give",
    "gives", "gave", "given", "giving", "find", "finds", "found", "finding",
    "keep", "keeps", "kept", "keeping", "work", "works", "worked", "working",
    "study", "studies", "studied", "studying", "learn", "learns", "learned",
    "learning", "teach", "teaches", "taught", "teaching", "read", "reads",
    "reading", "write", "writes", "wrote", "written", "writing", "receive",
    "receives", "received", "receiving", "deliver", "delivers", "delivered",
})
_TRUNCATED_CITY_FRAGMENTS = frozenset({"chi minh city"})
_TWO_LETTER_SKIP = frozenset({
    "mr", "ms", "dr", "st", "no", "vs", "to", "in", "on", "at", "by", "of",
    "as", "or", "an", "if", "so", "up", "it", "he", "we", "me", "my", "us",
    "am", "is", "be", "do", "go", "oh", "ah", "ok", "pm", "id",
})
_LY_NON_ADVERBS = frozenset({"family", "supply", "assembly", "italy", "sicily", "early", "holy", "lily", "ally", "belly", "folly", "jelly", "rally"})
_PREPOSITION_TAIL = frozenset({"along", "toward", "towards", "across", "into", "onto", "upon", "through", "under", "above", "below", "near", "around", "before", "after", "following"})


@functools.lru_cache(maxsize=1)
def _known_person_names() -> frozenset[str]:
    names = {
        "tariq", "rachel", "omar", "elena", "viktor", "lucas", "marcus", "sarah",
        "amina", "clara", "nora", "kenji", "arjun", "meena", "henrik", "camila",
        "soren", "mateo", "amara", "priya", "liam", "sofia", "elias", "maya",
    }
    try:
        from . import global_names as gn

        db = gn.load_name_db()
        for blk in (db.get("regions") or {}).values():
            for g in (blk.get("given") or []):
                nm = str(g.get("name") or "").strip().lower()
                if nm and len(nm) >= 3:
                    names.add(nm)
    except Exception:
        pass
    return frozenset(names)


def _strip_focus_tokens(focus: str) -> set[str]:
    toks = {t.lower() for t in re.findall(r"[A-Za-z][A-Za-z'-]{1,}", focus or "")}
    return toks - _STOPWORDS


def _is_adverb_ly(tok: str) -> bool:
    tl = tok.lower()
    return len(tl) >= 5 and tl.endswith("ly") and tl not in _LY_NON_ADVERBS


def _looks_like_verb_edge(tok: str, *, is_head: bool) -> bool:
    tl = tok.lower()
    if tl in _GENERIC_VERBS:
        return True
    if tl in _DOMAIN_GERUND_NOUNS:
        return False
    if tl.endswith("ing") and len(tl) >= 5:
        return True
    if not is_head and tl in _PREPOSITION_TAIL:
        return True
    if tl.endswith("ed") and len(tl) >= 5 and tl not in {"bed", "red", "fed", "shed", "sled", "seed", "deed", "need", "speed", "breed", "feed", "weed", "steed", "creed"}:
        # Allow well-known attributive adjectives only inside head modifiers, not dangling tails or heads
        return True
    return False


def extract_salient_fine_details(statement: str, *, focus: str = "") -> list[str]:
    """Extract clean, non-verb, domain-bearing fine noun phrases and technical terms from `statement`."""
    stmt = _NON_FOCUS_REL_CLAUSE_RX.sub("", str(statement or "").strip())
    stmt = _AGE_PHRASE_RX.sub("", stmt)
    stmt = _LEADING_PERSON_VERB_RX.sub("", stmt).strip()
    if not stmt:
        return []
    focus_toks = _strip_focus_tokens(focus)
    known_names = _known_person_names()

    chunks = re.split(
        r"[,.;:!?()\[\]/—–]+|\b(?:and|or|which|that|who|while|where|when|because|depending|across|for|with|from|into|of|in|on|at|to|by|after|before)\b",
        stmt,
        flags=re.I,
    )

    phrases: list[str] = []
    seen_norm: set[str] = set()

    for ch in chunks:
        raw_words = re.findall(r"[A-Za-z][A-Za-z'-]{1,}", ch)
        if not raw_words:
            continue
        run: list[str] = []

        def _flush_run() -> None:
            if not run:
                return
            trimmed = list(run)
            while trimmed and (
                trimmed[0].lower() in (_STOPWORDS | _FLUFF_EDGE_ADJECTIVES)
                or _is_adverb_ly(trimmed[0])
                or _looks_like_verb_edge(trimmed[0], is_head=True)
            ):
                trimmed.pop(0)
            while trimmed and (
                trimmed[-1].lower() in (_STOPWORDS | _FLUFF_EDGE_ADJECTIVES)
                or _is_adverb_ly(trimmed[-1])
                or _looks_like_verb_edge(trimmed[-1], is_head=False)
            ):
                trimmed.pop()
            if not trimmed:
                run.clear()
                return
            if trimmed[0].lower() in _LEADING_ACTION_VERBS:
                while trimmed and (
                    trimmed[0].lower() in (_LEADING_ACTION_VERBS | _STOPWORDS | _FLUFF_EDGE_ADJECTIVES)
                    or _is_adverb_ly(trimmed[0])
                    or _looks_like_verb_edge(trimmed[0], is_head=True)
                ):
                    trimmed.pop(0)
            if not trimmed:
                run.clear()
                return

            if len(trimmed) >= 2:
                cand = " ".join(trimmed[:4]).lower()
                nc = norm_label(cand)
                head_w = trimmed[:4][-1].lower()
                if (
                    nc
                    and nc not in seen_norm
                    and nc not in _VAGUE_META_PHRASES
                    and nc not in _TRUNCATED_CITY_FRAGMENTS
                    and trimmed[0].lower() not in _LEADING_ACTION_VERBS
                    and head_w not in _GENERIC_HEAD_NOUNS
                    and len(cand) >= 6
                ):
                    seen_norm.add(nc)
                    phrases.append(cand)
            else:
                wl = trimmed[0].lower()
                if (
                    len(wl) >= 6
                    and wl not in _VAGUE_META_PHRASES
                    and wl not in _GENERIC_HEAD_NOUNS
                    and wl not in _GENERIC_SINGLE_WORDS
                    and wl not in _LEADING_ACTION_VERBS
                    and not _is_adverb_ly(wl)
                    and not _looks_like_verb_edge(wl, is_head=True)
                    and (_SALIENT_SUFFIX_RX.search(wl) or "-" in wl)
                ):
                    nc = norm_label(wl)
                    if nc and nc not in seen_norm:
                        seen_norm.add(nc)
                        phrases.append(wl)
            run.clear()

        for idx_w, w in enumerate(raw_words):
            base = re.sub(r"'s$", "", w)
            bl = base.lower()
            is_short_cap_proper = (
                len(bl) == 2
                and len(base) >= 2
                and base[0].isupper()
                and bl not in _TWO_LETTER_SKIP
            )
            next_is_cap = (
                idx_w + 1 < len(raw_words)
                and bool(raw_words[idx_w + 1])
                and raw_words[idx_w + 1][0].isupper()
            )
            in_cap_place_span = bool(run) and run[-1][0].isupper() and bool(base) and base[0].isupper() and next_is_cap
            is_person_stop = (bl in focus_toks) or (bl in known_names and not in_cap_place_span)
            if (
                not bl
                or (len(bl) < 3 and not is_short_cap_proper)
                or _YEAR_OR_NUM_RX.match(bl)
                or bl in _STOPWORDS
                or bl in _GENERIC_VERBS
                or is_person_stop
            ):
                _flush_run()
            else:
                run.append(base)
        _flush_run()

    return phrases[:10]


def is_refinable_fine_proposal(label: str) -> bool:
    """Return True if `label` is a specific, domain-bearing fine concept fit for DRE/reincorporation."""
    nl = norm_label(str(label or ""))
    if not nl or len(nl) < 5:
        return False
    if nl in _VAGUE_META_PHRASES or nl in _GENERIC_SINGLE_WORDS or nl in _TRUNCATED_CITY_FRAGMENTS:
        return False
    toks = nl.split()
    if not toks:
        return False
    if toks[0] in _LEADING_ACTION_VERBS or toks[0] in _STOPWORDS or toks[0] in _FLUFF_EDGE_ADJECTIVES:
        return False
    if len(toks) == 1:
        w = toks[0]
        if w in _GENERIC_SINGLE_WORDS or w in _GENERIC_HEAD_NOUNS or w in _GENERIC_VERBS:
            return False
        return len(w) >= 6 and (bool(_SALIENT_SUFFIX_RX.search(w)) or "-" in str(label or ""))
    if toks[-1] in _GENERIC_HEAD_NOUNS or toks[-1] in _GENERIC_VERBS:
        return False
    return True


def _proposal_label_matches_domain(
    label: str,
    domain_name: str,
    *,
    aliases: list[Any] | None = None,
) -> bool:
    """Verify `label` genuinely names/specializes `domain_name` (preventing false word collisions)."""
    if not is_refinable_fine_proposal(label):
        return False
    nl = norm_label(label)
    alias_norms = {norm_label(_alias_text(a)) for a in (aliases or []) if _alias_text(a)}
    if nl in alias_norms or nl == norm_label(domain_name):
        return True
    lbl_toks = [t for t in nl.split() if len(t) >= 4 and t not in _STOPWORDS and t not in _GENERIC_SINGLE_WORDS]
    dom_text = " ".join([domain_name, *(_alias_text(a) for a in (aliases or []))])
    dom_toks = {t for t in norm_label(dom_text).split() if len(t) >= 4 and t not in _STOPWORDS}
    if not lbl_toks or not dom_toks:
        return False
    for lt in lbl_toks:
        for dt in dom_toks:
            if lt == dt or (len(lt) >= 5 and len(dt) >= 5 and lt[:5] == dt[:5]):
                return True
    return False


def _alias_text(a: Any) -> str:
    return str(a.get("text") if isinstance(a, dict) else a or "").strip()


def _detail_covered_by_texts(detail: str, vocab_tokens: set[str], vocab_norms: list[str]) -> bool:
    nd = norm_label(detail)
    if not nd:
        return True
    for vn in vocab_norms:
        if nd == vn or (len(nd) >= 6 and nd in vn) or (len(vn) >= 6 and vn in nd):
            return True
    dtok_list = [t for t in nd.split() if len(t) >= 4]
    if not dtok_list:
        return True
    head = dtok_list[-1]
    if head not in _GENERIC_HEAD_NOUNS and (
        head in vocab_tokens
        or any(len(vt) >= 5 and (vt.startswith(head[:5]) or head.startswith(vt[:5])) for vt in vocab_tokens)
    ):
        return True
    matched = sum(
        1
        for dt in set(dtok_list)
        if dt in vocab_tokens
        or any((len(vt) >= 5 and (vt.startswith(dt[:5]) or dt.startswith(vt[:5]))) for vt in vocab_tokens)
    )
    return matched >= max(1, (len(set(dtok_list)) + 1) // 2)


def _pick_parent_for_detail(
    detail: str,
    fine_memberships: list[dict[str, Any]],
    memberships: list[dict[str, Any]],
    pred: dict[str, Any],
    cards_by_id: dict[str, dict[str, Any]],
) -> tuple[str | None, str]:
    dtoks = {t for t in norm_label(detail).split() if len(t) >= 4}
    best_id: str | None = None
    best_rel = "content"
    best_score = -1.0

    candidates: list[tuple[str, str, float]] = []
    for m in fine_memberships:
        did = str(m.get("domain") or "")
        if did in cards_by_id:
            candidates.append((did, str(m.get("rel") or "content"), float(m.get("weight") or 0.5) + 0.35))
    for did, sc in pred.get("fine") or []:
        if did in cards_by_id and float(sc) >= 0.40:
            candidates.append((str(did), "content", float(sc) + 0.20))
    for m in memberships:
        did = str(m.get("domain") or "")
        if did in cards_by_id:
            rel = str(m.get("rel") or "content")
            candidates.append((did, rel, float(m.get("weight") or 0.4) + (0.05 if rel == "content" else 0.0)))

    for did, rel, prior in candidates:
        card = cards_by_id[did]
        blob = " ".join([
            str(card.get("label") or ""),
            str(card.get("description") or ""),
            *[_alias_text(a) for a in (card.get("aliases") or [])],
        ])
        ctoks = {t for t in norm_label(blob).split() if len(t) >= 4}
        overlap = sum(
            1
            for dt in dtoks
            if dt in ctoks or any(len(ct) >= 5 and (ct.startswith(dt[:5]) or dt.startswith(ct[:5])) for ct in ctoks)
        )
        sc = prior + overlap * 0.65
        if sc > best_score:
            best_score = sc
            best_id = did
            best_rel = rel if rel in VALID_RELATIONS else "content"

    if best_id is None:
        for kd in pred.get("inferred_knowledge_domains") or []:
            did = str(kd.get("id") or "")
            if did in cards_by_id:
                best_id = did
                best_rel = "content"
                break
    return best_id, best_rel


def audit_and_propose_fine_details(
    statement: str,
    pred: dict[str, Any],
    memberships: list[dict[str, Any]],
    fine_memberships: list[dict[str, Any]],
    finer_specializations: list[dict[str, Any]],
    cards_by_id: dict[str, dict[str, Any]],
    *,
    focus: str = "",
    auto_propose: bool = True,
) -> dict[str, Any]:
    """Verify fine details are preserved via matched `f.*` domains or `proposed_domains`."""
    salient = extract_salient_fine_details(statement, focus=focus)

    matched_fine_ids: set[str] = set()
    for fm in fine_memberships or []:
        did = str(fm.get("domain") or "")
        if did in cards_by_id:
            matched_fine_ids.add(did)
    for did, sc in pred.get("fine") or []:
        if did in cards_by_id and float(sc) >= 0.42:
            matched_fine_ids.add(str(did))
    for did in pred.get("exact_hits") or []:
        if str(did).startswith("f.") and did in cards_by_id:
            matched_fine_ids.add(str(did))
    for kd in pred.get("inferred_knowledge_domains") or []:
        did = str(kd.get("id") or "")
        if did.startswith("f.") and did in cards_by_id and float(kd.get("score") or 0.0) >= 0.42:
            matched_fine_ids.add(did)

    vocab_tokens: set[str] = set()
    vocab_norms: list[str] = []
    for fid in matched_fine_ids:
        card = cards_by_id[fid]
        texts = [str(card.get("label") or ""), *[_alias_text(a) for a in (card.get("aliases") or [])]]
        for tx in texts:
            ntx = norm_label(tx)
            if ntx:
                vocab_norms.append(ntx)
                vocab_tokens.update(t for t in ntx.split() if len(t) >= 4)

    proposed_domains: list[dict[str, Any]] = []
    seen_prop: set[tuple[str, str]] = set()

    for fs in finer_specializations or []:
        if not isinstance(fs, dict):
            continue
        lbl = str(fs.get("label") or "").strip()
        pid = str(fs.get("parent_id") or "")
        rel = str(fs.get("rel") or "content")
        if not lbl or pid not in cards_by_id or rel not in VALID_RELATIONS:
            continue
        key = (norm_label(lbl), pid)
        if not key[0] or key in seen_prop:
            continue
        seen_prop.add(key)
        conf_fs = min(0.985, max(0.05, float(fs.get("confidence") or 0.82)))
        proposed_domains.append({
            "label": lbl,
            "proposal_key": key[0],
            "parent_id": pid,
            "chain": [str(x) for x in (fs.get("chain") or [lbl, pid]) if str(x).strip()],
            "rel": rel,
            "confidence": round(conf_fs, 4),
            "source": fs.get("source") or "compositional_finer_specialization",
            "status": "proposed",
        })
        ntx = norm_label(lbl)
        if ntx:
            vocab_norms.append(ntx)
            vocab_tokens.update(t for t in ntx.split() if len(t) >= 4)

    covered: list[str] = []
    uncovered: list[str] = []
    for phrase in salient:
        if _detail_covered_by_texts(phrase, vocab_tokens, vocab_norms):
            covered.append(phrase)
            continue
        if auto_propose and len(proposed_domains) < 10:
            parent_id, rel = _pick_parent_for_detail(phrase, fine_memberships, memberships, pred, cards_by_id)
            if parent_id and parent_id in cards_by_id:
                pkey = norm_label(phrase)
                key = (pkey, parent_id)
                if key not in seen_prop:
                    seen_prop.add(key)
                    parent_lbl = str(cards_by_id[parent_id].get("label") or parent_id)
                    proposed_domains.append({
                        "label": phrase,
                        "proposal_key": pkey,
                        "parent_id": parent_id,
                        "chain": [phrase, parent_lbl],
                        "rel": rel,
                        "confidence": 0.72,
                        "source": "auto_fine_detail_proposal",
                        "status": "proposed",
                    })
                covered.append(phrase)
                continue
        uncovered.append(phrase)

    return {
        "salient_details": salient,
        "covered_fine_details": covered,
        "uncovered_fine_details": uncovered,
        "proposed_domains": proposed_domains,
        "fine_detail_preserved": len(uncovered) == 0,
    }


def append_proposed_domains_queue(records: list[dict[str, Any]], queue_path: Path) -> int:
    """Append newly proposed fine domains to `queue_path` with clean `proposal_key` + `source_event_ids` traces."""
    qp = Path(queue_path)
    qp.parent.mkdir(parents=True, exist_ok=True)
    existing_rows: list[dict[str, Any]] = []
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    if qp.exists():
        for line in qp.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            pkey = str(row.get("proposal_key") or norm_label(str(row.get("label") or "")))
            row["proposal_key"] = pkey
            eids = list(row.get("source_event_ids") or ([row["source_event_id"]] if row.get("source_event_id") else []))
            row["source_event_ids"] = eids
            existing_rows.append(row)
            by_key[(pkey, str(row.get("parent_id") or ""))] = row

    added_count = 0
    updated_existing = False
    for rec in records:
        if rec.get("band") == "abstain" or rec.get("mappable") is False:
            continue
        eid = str(rec.get("id") or "")
        for pd in rec.get("proposed_domains") or []:
            lbl = str(pd.get("label") or "").strip()
            pid = str(pd.get("parent_id") or "")
            pkey = str(pd.get("proposal_key") or norm_label(lbl))
            key = (pkey, pid)
            if not pkey or not pid:
                continue
            if key in by_key:
                row = by_key[key]
                if eid and eid not in row["source_event_ids"]:
                    row["source_event_ids"].append(eid)
                    updated_existing = True
                continue
            new_row = {
                "label": lbl,
                "proposal_key": pkey,
                "parent_id": pid,
                "chain": pd.get("chain") or [lbl, pid],
                "rel": pd.get("rel") or "content",
                "confidence": pd.get("confidence") or 0.72,
                "source": pd.get("source") or "auto_fine_detail_proposal",
                "status": "proposed",
                "source_event_id": eid or None,
                "source_event_ids": [eid] if eid else [],
                "source_statement": rec.get("statement"),
            }
            existing_rows.append(new_row)
            by_key[key] = new_row
            added_count += 1

    if added_count == 0 and not updated_existing:
        return 0
    tmp = qp.with_name(qp.name + ".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in existing_rows), encoding="utf-8")
    os.replace(tmp, qp)
    return added_count


def _build_approved_fine_lookup(root: Path, loop_dir: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Return `(by_norm_text, by_cand_id)` mapping approved fine names/aliases/proposal_keys to canonical/agreed domain IDs."""
    by_norm: dict[str, dict[str, Any]] = {}
    by_cand_id: dict[str, dict[str, Any]] = {}

    def _register(entry: dict[str, Any], key_str: str | None) -> None:
        if not key_str:
            return
        if not is_refinable_fine_proposal(key_str) and len(norm_label(key_str).split()) == 1:
            return
        nk = norm_label(key_str)
        if nk and nk not in by_norm:
            by_norm[nk] = entry

    for card in load_fine(root / "data/fine/fine_v1.jsonl"):
        did = str(card.get("id") or "")
        if not did:
            continue
        info = {"domain_id": did, "label": str(card.get("label") or did), "resolution": "canonical_fine", "approved_via": "fine_v1"}
        _register(info, card.get("label"))
        for al in card.get("aliases") or []:
            _register(info, _alias_text(al))

    dp_path = loop_dir / "domain_proposals_local.jsonl"
    if dp_path.exists():
        for line in dp_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            verdict = str(row.get("verdict") or "")
            if verdict == "accept_new_fine":
                did = str(row.get("domain_id") or "")
                res_kind = "accept_new_fine"
            elif verdict in ("accept_alias", "alias_existing"):
                did = str(row.get("alias_target") or row.get("domain_id") or "")
                res_kind = "alias_existing"
            else:
                continue
            if not did:
                continue
            dname = str(row.get("name") or did)
            daliases = list(row.get("aliases") or [])
            info = {
                "domain_id": did,
                "label": dname,
                "resolution": res_kind,
                "approved_via": str(row.get("id") or "domain_proposals_local"),
            }
            _register(info, row.get("name"))
            for al in daliases:
                _register(info, _alias_text(al))
            scl = str(row.get("source_candidate_label") or "")
            if scl and _proposal_label_matches_domain(scl, dname, aliases=daliases):
                _register(info, scl)
            pkey = str(row.get("proposal_key") or "")
            if pkey and _proposal_label_matches_domain(pkey, dname, aliases=daliases):
                _register(info, pkey)
            scid = str(row.get("source_candidate_id") or "")
            if scid.startswith("ext.") and scid not in by_cand_id and scl and _proposal_label_matches_domain(scl, dname, aliases=daliases):
                by_cand_id[scid] = info

    return by_norm, by_cand_id


def _slug_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")[:64] or "item"


def _resolve_proposal_match(pd: dict[str, Any], by_norm: dict[str, dict[str, Any]], by_cand_id: dict[str, dict[str, Any]]) -> dict[str, Any] | None:
    pkey = str(pd.get("proposal_key") or norm_label(str(pd.get("label") or "")))
    if pkey and pkey in by_norm:
        return by_norm[pkey]
    ext_cid = f"ext.{_slug_key(str(pd.get('label') or ''))}"
    return by_cand_id.get(ext_cid)


def _normalize_fine_domains_list(fine_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_did: dict[str, dict[str, Any]] = {}
    for fm in fine_list:
        did = str(fm.get("domain") or "")
        if not did:
            continue
        w = max(1e-4, float(fm.get("weight") or 0.5))
        c = min(0.985, max(0.05, float(fm.get("confidence") or 0.78)))
        prev = by_did.get(did)
        if prev is None or w > prev["weight"]:
            by_did[did] = {"domain": did, "rel": fm.get("rel") or "content", "weight": w, "confidence": round(c, 4)}
    items = sorted(by_did.values(), key=lambda x: (-x["weight"], x["domain"]))
    tot = sum(x["weight"] for x in items) or 1.0
    for it in items:
        it["weight"] = round(it["weight"] / tot, 6)
    if items:
        diff = round(1.0 - sum(x["weight"] for x in items), 6)
        if abs(diff) > 0:
            items[0]["weight"] = round(items[0]["weight"] + diff, 6)
    return items


def reincorporate_approved_fine_domains(root: Path, loop_dir: Path, *, apply: bool = True) -> dict[str, Any]:
    """Reincorporate approved fine domains back into proposing events with clean bidirectional traces."""
    root = Path(root)
    loop_dir = Path(loop_dir)
    by_norm, by_cand_id = _build_approved_fine_lookup(root, loop_dir)

    stats = {
        "events_updated": 0,
        "fine_links_reincorporated": 0,
        "proposals_marked_reincorporated": 0,
        "bank_v4_overlay_count": 0,
    }
    if not by_norm and not by_cand_id:
        return stats

    reinc_by_key: dict[str, list[str]] = {}

    def _process_local_file(fname: str) -> None:
        fpath = loop_dir / fname
        if not fpath.exists():
            return
        rows = [json.loads(l) for l in fpath.read_text(encoding="utf-8").splitlines() if l.strip()]
        changed_file = False
        for ev in rows:
            pending = list(ev.get("proposed_domains") or [])
            if not pending:
                continue
            still_pending: list[dict[str, Any]] = []
            added_traces: list[dict[str, Any]] = list(ev.get("reincorporated_fine_domains") or [])
            seen_tr = {(t.get("domain_id"), t.get("proposal_key")) for t in added_traces}
            fine_list = list(ev.get("fine_domains") or [])
            ev_changed = False

            for pd in pending:
                match = _resolve_proposal_match(pd, by_norm, by_cand_id)
                if match is None:
                    still_pending.append(pd)
                    continue
                ev_changed = True
                pkey = str(pd.get("proposal_key") or norm_label(str(pd.get("label") or "")))
                did_m = match["domain_id"]
                fine_list.append({
                    "domain": did_m,
                    "rel": pd.get("rel") or "content",
                    "weight": 0.55,
                    "confidence": min(0.95, max(0.75, float(pd.get("confidence") or 0.78))),
                })
                tr_key = (did_m, pkey)
                if tr_key not in seen_tr:
                    seen_tr.add(tr_key)
                    added_traces.append({
                        "domain_id": did_m,
                        "label": match["label"],
                        "from_proposal_label": pd.get("label"),
                        "proposal_key": pkey,
                        "resolution": match["resolution"],
                        "approved_via": match["approved_via"],
                    })
                stats["fine_links_reincorporated"] += 1
                if ev.get("id"):
                    reinc_by_key.setdefault(pkey, [])
                    if ev["id"] not in reinc_by_key[pkey]:
                        reinc_by_key[pkey].append(ev["id"])

            if ev_changed:
                changed_file = True
                stats["events_updated"] += 1
                ev["fine_domains"] = _normalize_fine_domains_list(fine_list)
                ev["proposed_domains"] = still_pending
                ev["reincorporated_fine_domains"] = added_traces
                if isinstance(ev.get("fine_detail_audit"), dict):
                    ev["fine_detail_audit"]["proposed_domains"] = still_pending
                    ev["fine_detail_audit"]["fine_detail_preserved"] = len(ev["fine_detail_audit"].get("uncovered_fine_details") or []) == 0

        if apply and changed_file:
            tmp = fpath.with_name(fpath.name + ".tmp")
            tmp.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
            os.replace(tmp, fpath)

    _process_local_file("candidate_events_local.jsonl")
    _process_local_file("drafted_sf_events.jsonl")

    # Non-destructive overlay for canonical read-only bank_v4
    bank_rows = b4o.load_bank_v4_effective(root, loop_dir)
    if bank_rows:
        overlays: list[dict[str, Any]] = []
        ov_by_id = b4o.load_bank_v4_overrides(loop_dir)
        ov_changed = False

        for ev in bank_rows:
            eid = str(ev.get("id") or "").strip()
            canon_dom_ids = {
                str(d.get("id") or d.get("domain") or "")
                for d in (ev.get("domains") or [])
                if isinstance(d, dict)
            }
            existing_dom_ids = canon_dom_ids | {
                str(d.get("id") or d.get("domain") or "")
                for d in (ev.get("fine_domains") or [])
                if isinstance(d, dict)
            }
            ev_ov_changed = False
            fine_list = [dict(f) for f in (ev.get("fine_domains") or []) if isinstance(f, dict)]
            added_traces = [dict(t) for t in (ev.get("reincorporated_fine_domains") or []) if isinstance(t, dict)]
            seen_tr = {(t.get("domain_id"), t.get("proposal_key")) for t in added_traces}
            matched_keys_for_ev: set[str] = set()

            seen_ev_reinc: set[tuple[str, str]] = set()
            for lbl in extract_salient_fine_details(str(ev.get("statement") or ""), focus=str(ev.get("focus") or "")):
                pkey = norm_label(lbl)
                m = by_norm.get(pkey) or by_cand_id.get(f"ext.{_slug_key(lbl)}")
                if m is not None and m["domain_id"] != ev.get("domain_id") and m["domain_id"] not in canon_dom_ids:
                    matched_keys_for_ev.add(pkey)
                    if (m["domain_id"], pkey) not in seen_ev_reinc:
                        seen_ev_reinc.add((m["domain_id"], pkey))
                        overlays.append({
                            "event_id": ev.get("id"),
                            "domain_id": m["domain_id"],
                            "from_proposal_label": lbl,
                            "proposal_key": pkey,
                            "resolution": m["resolution"],
                            "approved_via": m["approved_via"],
                        })
                    if m["domain_id"] not in existing_dom_ids:
                        fine_list.append({
                            "domain": m["domain_id"],
                            "rel": "content",
                            "weight": 0.55,
                            "confidence": 0.80,
                        })
                        existing_dom_ids.add(m["domain_id"])
                        ev_ov_changed = True
                    tr_key = (m["domain_id"], pkey)
                    if tr_key not in seen_tr:
                        seen_tr.add(tr_key)
                        added_traces.append({
                            "domain_id": m["domain_id"],
                            "label": m["label"],
                            "from_proposal_label": lbl,
                            "proposal_key": pkey,
                            "resolution": m["resolution"],
                            "approved_via": m["approved_via"],
                        })
                        ev_ov_changed = True
                    if ev.get("id"):
                        reinc_by_key.setdefault(pkey, [])
                        if ev["id"] not in reinc_by_key[pkey]:
                            reinc_by_key[pkey].append(ev["id"])

            # Also check any pending proposed_domains already attached to this bank_v4 override row
            still_pending_b4: list[dict[str, Any]] = []
            pending_b4 = list(ev.get("proposed_domains") or [])
            for pd in pending_b4:
                m = _resolve_proposal_match(pd, by_norm, by_cand_id)
                if m is None:
                    still_pending_b4.append(pd)
                    continue
                pkey = str(pd.get("proposal_key") or norm_label(str(pd.get("label") or "")))
                matched_keys_for_ev.add(pkey)
                ev_ov_changed = True
                if (m["domain_id"], pkey) not in seen_ev_reinc and m["domain_id"] not in canon_dom_ids:
                    seen_ev_reinc.add((m["domain_id"], pkey))
                    overlays.append({
                        "event_id": ev.get("id"),
                        "domain_id": m["domain_id"],
                        "from_proposal_label": pd.get("label"),
                        "proposal_key": pkey,
                        "resolution": m["resolution"],
                        "approved_via": m["approved_via"],
                    })
                if m["domain_id"] not in existing_dom_ids:
                    fine_list.append({
                        "domain": m["domain_id"],
                        "rel": pd.get("rel") or "content",
                        "weight": 0.55,
                        "confidence": min(0.95, max(0.75, float(pd.get("confidence") or 0.78))),
                    })
                    existing_dom_ids.add(m["domain_id"])
                tr_key = (m["domain_id"], pkey)
                if tr_key not in seen_tr:
                    seen_tr.add(tr_key)
                    added_traces.append({
                        "domain_id": m["domain_id"],
                        "label": m["label"],
                        "from_proposal_label": pd.get("label"),
                        "proposal_key": pkey,
                        "resolution": m["resolution"],
                        "approved_via": m["approved_via"],
                    })
                if ev.get("id"):
                    reinc_by_key.setdefault(pkey, [])
                    if ev["id"] not in reinc_by_key[pkey]:
                        reinc_by_key[pkey].append(ev["id"])

            if apply and eid and (ev_ov_changed or (eid in ov_by_id and matched_keys_for_ev)):
                cur_ov = dict(ov_by_id.get(eid) or {"id": eid, "override_version": 1})
                if fine_list:
                    cur_ov["fine_domains"] = _normalize_fine_domains_list(fine_list)
                if added_traces:
                    cur_ov["reincorporated_fine_domains"] = added_traces
                if "proposed_domains" in cur_ov or pending_b4:
                    filtered_pending = [
                        pd for pd in (still_pending_b4 if pending_b4 else (cur_ov.get("proposed_domains") or []))
                        if str(pd.get("proposal_key") or norm_label(str(pd.get("label") or ""))) not in matched_keys_for_ev
                    ]
                    cur_ov["proposed_domains"] = filtered_pending
                if isinstance(cur_ov.get("fine_detail_audit"), dict):
                    cur_ov["fine_detail_audit"] = dict(cur_ov["fine_detail_audit"])
                    cur_ov["fine_detail_audit"]["proposed_domains"] = cur_ov.get("proposed_domains") or []
                    cur_ov["fine_detail_audit"]["fine_detail_preserved"] = (
                        len(cur_ov["fine_detail_audit"].get("uncovered_fine_details") or []) == 0
                    )
                reasons_ov = list(cur_ov.get("override_reasons") or [])
                if "fine_reincorporated" not in reasons_ov:
                    reasons_ov.append("fine_reincorporated")
                cur_ov["override_reasons"] = sorted(set(reasons_ov))
                ov_by_id[eid] = cur_ov
                ov_changed = True

        stats["bank_v4_overlay_count"] = len(overlays)
        if apply:
            ov_path = loop_dir / "bank_v4_fine_reincorporations_local.jsonl"
            tmp_ov = ov_path.with_name(ov_path.name + ".tmp")
            tmp_ov.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in overlays), encoding="utf-8")
            os.replace(tmp_ov, ov_path)
            if ov_changed:
                ordered_ov = sorted(ov_by_id.values(), key=lambda x: str(x.get("id") or ""))
                b4o.write_bank_v4_overrides(loop_dir, ordered_ov)

    # Update extracted_domain_proposals_local.jsonl statuses cleanly preserving full audit trail
    qp = loop_dir / "extracted_domain_proposals_local.jsonl"
    if qp.exists():
        q_rows = [json.loads(l) for l in qp.read_text(encoding="utf-8").splitlines() if l.strip()]
        q_changed = False
        for row in q_rows:
            pkey = str(row.get("proposal_key") or norm_label(str(row.get("label") or "")))
            row["proposal_key"] = pkey
            match = _resolve_proposal_match(row, by_norm, by_cand_id)
            if match is not None:
                stats["proposals_marked_reincorporated"] += 1
                if row.get("status") != "reincorporated" or row.get("resolved_domain_id") != match["domain_id"]:
                    q_changed = True
                row["status"] = "reincorporated"
                row["resolved_domain_id"] = match["domain_id"]
                row["resolution"] = match["resolution"]
                row["approved_via"] = match["approved_via"]
                if pkey in reinc_by_key:
                    prev_r = list(row.get("reincorporated_event_ids") or [])
                    row["reincorporated_event_ids"] = list(dict.fromkeys([*prev_r, *reinc_by_key[pkey]]))
        if apply and q_changed:
            tmp_q = qp.with_name(qp.name + ".tmp")
            tmp_q.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in q_rows), encoding="utf-8")
            os.replace(tmp_q, qp)

    return stats
