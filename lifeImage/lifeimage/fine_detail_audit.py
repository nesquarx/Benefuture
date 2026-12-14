"""Fine-detail preservation auditing & automatic domain proposal emission (LI.133).

Author Ruling:
  If an extraction loses fine details, it fails. Even when dedicated fine domains
  do not yet exist in the bank, missing fine details MUST be emitted as structured
  `proposed_domains` under valid parent domains and queued for refinement.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .validate import norm_label

VALID_RELATIONS: tuple[str, ...] = ("form", "content", "outcome", "setting", "competence", "impacted")

_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "but", "for", "with", "from", "into", "onto", "upon",
    "over", "under", "across", "through", "during", "while", "after", "before", "since",
    "between", "among", "about", "against", "around", "near", "within", "without", "by",
    "at", "in", "on", "of", "to", "as", "out", "up", "down", "off", "back", "away", "that", "which", "who", "whom", "whose", "what",
    "when", "where", "how", "why", "than", "then", "also", "very", "more", "most", "much",
    "many", "some", "several", "various", "other", "another", "each", "every", "all",
    "both", "few", "own", "such", "same", "different", "particular", "certain", "specific",
    "local", "regional", "national", "international", "global", "municipal", "public",
    "private", "general", "common", "main", "major", "minor", "new", "old", "early", "late",
    "year-old", "years-old", "months-old", "consenting", "following", "observed", "attended",
    "ends", "meet", "recorded",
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
    "nearby", "modest", "usual", "regular", "standard", "basic", "simple", "long-awaited",
    "securely", "carefully", "quietly", "slowly", "quickly", "actively", "directly",
    "safely", "cleanly", "accurately", "independently", "especially", "nearly",
    "she", "he", "they", "we", "i", "you", "her", "his", "their", "our", "my", "its",
    "hers", "theirs", "ours", "him", "them", "us", "me",
})

_GENERIC_VERBS = frozenset({
    "is", "was", "were", "are", "be", "been", "being", "am", "has", "have", "had",
    "do", "does", "did", "done", "doing", "make", "makes", "made", "making", "get",
    "gets", "got", "use", "uses", "used", "using", "work", "worked", "working",
    "drives", "drive", "drove", "scrolled", "scroll", "scrolling", "shared", "share", "sharing",
    "observed", "observe", "observing", "rehearses", "rehearse", "borrows", "borrow", "attended", "attend",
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
    "founded", "established", "launched", "organized", "organised", "published", "wrote",
})

_NON_FOCUS_REL_CLAUSE_RX = re.compile(
    r"\b(?:for|to|with|by|from|under|of|at)\s+(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}|(?:an?|the)\s+(?:[A-Za-z-]+\s+){0,2}[A-Za-z-]+)\s*,?\s*who\b[^.!?]*"
)
_LEADING_PERSON_VERB_RX = re.compile(
    r"^\s*(?:\d+[-\s]+year[-\s]+old\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?(?=\s+(?:[a-z]{3,}(?:ed|s|es|ing)|was|were|has|had|is|are)\b)"
)

_YEAR_OR_NUM_RX = re.compile(r"^\d+$|^(?:19|20)\d{2}s?$")
_SALIENT_SUFFIX_RX = re.compile(
    r"(?:ology|iology|graphy|nomy|iatry|istics|craft|ware|ship|ment|tion|sion|culture|biosis|tomy|scopy|therapy|metry|phobia|kinesis|mancy|logy|cide|phile|ics|ware|work|making|writing|breeding|keeping)$",
    re.I,
)


def _strip_focus_tokens(focus: str) -> set[str]:
    toks = {t.lower() for t in re.findall(r"[A-Za-z][A-Za-z'-]{1,}", focus or "")}
    return toks - _STOPWORDS


_LY_NON_ADVERBS = frozenset({"family", "supply", "assembly", "italy", "sicily", "early", "holy", "lily", "ally", "belly", "folly", "jelly", "rally"})


def extract_salient_fine_details(statement: str, *, focus: str = "") -> list[str]:
    """Extract salient domain-bearing fine noun phrases and technical terms from `statement`."""
    stmt = _NON_FOCUS_REL_CLAUSE_RX.sub("", str(statement or "").strip())
    stmt = _LEADING_PERSON_VERB_RX.sub("", stmt).strip()
    if not stmt:
        return []
    focus_toks = _strip_focus_tokens(focus)

    # Split into punctuation/conjunction-bounded chunks so compounds don't bridge clauses
    chunks = re.split(r"[,.;:!?()\[\]/—–]+|\b(?:and|or|which|that|who|while|where|when|because|depending|across|for|with|from|into|of|in|on|at|to|by|after|before)\b", stmt, flags=re.I)

    phrases: list[str] = []
    seen_norm: set[str] = set()

    for ch in chunks:
        raw_words = re.findall(r"[A-Za-z][A-Za-z'-]{1,}", ch)
        if not raw_words:
            continue
        run: list[str] = []

        def _is_adverb_ly(tok: str) -> bool:
            tl = tok.lower()
            return len(tl) >= 5 and tl.endswith("ly") and tl not in _LY_NON_ADVERBS

        def _flush_run() -> None:
            if not run:
                return
            # Trim leading/trailing generic adjectives, adverbs, or dangling gerunds
            trimmed = list(run)
            while trimmed and (trimmed[0].lower() in _STOPWORDS or _is_adverb_ly(trimmed[0])):
                trimmed.pop(0)
            while trimmed and (trimmed[-1].lower() in _STOPWORDS or _is_adverb_ly(trimmed[-1]) or trimmed[-1].lower().endswith("ing") and len(trimmed) >= 2 and trimmed[0].lower() in {"saturday", "sunday", "monday", "tuesday", "wednesday", "thursday", "friday"}):
                trimmed.pop()
            if not trimmed:
                run.clear()
                return
            if len(trimmed) >= 2:
                cand = " ".join(trimmed[:4]).lower()
                nc = norm_label(cand)
                if nc and nc not in seen_norm and len(cand) >= 6:
                    seen_norm.add(nc)
                    phrases.append(cand)
            else:
                w = trimmed[0]
                wl = w.lower()
                # Keep single salient nouns/technical terms or plural specialty nouns (e.g. pedicures, pigeons, blueprints)
                if len(wl) >= 6 and not _is_adverb_ly(wl) and (
                    _SALIENT_SUFFIX_RX.search(wl)
                    or (wl.endswith(("s", "es")) and not wl.endswith("ss"))
                    or "-" in wl
                ):
                    nc = norm_label(wl)
                    if nc and nc not in seen_norm:
                        seen_norm.add(nc)
                        phrases.append(wl)
            run.clear()

        for w in raw_words:
            # Handle possessives like "restaurant's" -> "restaurant"
            base = re.sub(r"'s$", "", w)
            bl = base.lower()
            if (
                not bl
                or len(bl) < 3
                or _YEAR_OR_NUM_RX.match(bl)
                or bl in _STOPWORDS
                or bl in _GENERIC_VERBS
                or bl in focus_toks
            ):
                _flush_run()
            else:
                run.append(base)
        _flush_run()

    return phrases[:10]


def _alias_text(a: Any) -> str:
    return str(a.get("text") if isinstance(a, dict) else a or "").strip()


def _detail_covered_by_texts(detail: str, vocab_tokens: set[str], vocab_norms: list[str]) -> bool:
    nd = norm_label(detail)
    if not nd:
        return True
    for vn in vocab_norms:
        if nd == vn or (len(nd) >= 6 and nd in vn) or (len(vn) >= 6 and vn in nd):
            return True
    dtoks = {t for t in nd.split() if len(t) >= 4}
    if not dtoks:
        return True
    matched = sum(
        1
        for dt in dtoks
        if dt in vocab_tokens
        or any((len(vt) >= 5 and (vt.startswith(dt[:5]) or dt.startswith(vt[:5]))) for vt in vocab_tokens)
    )
    return matched >= len(dtoks)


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
            "parent_id": pid,
            "chain": [str(x) for x in (fs.get("chain") or [lbl, pid]) if str(x).strip()],
            "rel": rel,
            "confidence": round(conf_fs, 4),
            "source": "compositional_finer_specialization",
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
                key = (norm_label(phrase), parent_id)
                if key not in seen_prop:
                    seen_prop.add(key)
                    parent_lbl = str(cards_by_id[parent_id].get("label") or parent_id)
                    proposed_domains.append({
                        "label": phrase,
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
    """Append newly proposed fine domains to `queue_path` (deduped by `(norm_label, parent_id)`)."""
    qp = Path(queue_path)
    qp.parent.mkdir(parents=True, exist_ok=True)
    seen: set[tuple[str, str]] = set()
    if qp.exists():
        for line in qp.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            seen.add((norm_label(str(row.get("label") or "")), str(row.get("parent_id") or "")))

    added_rows: list[dict[str, Any]] = []
    for rec in records:
        if rec.get("band") == "abstain" or rec.get("mappable") is False:
            continue
        for pd in rec.get("proposed_domains") or []:
            lbl = str(pd.get("label") or "").strip()
            pid = str(pd.get("parent_id") or "")
            key = (norm_label(lbl), pid)
            if not key[0] or not pid or key in seen:
                continue
            seen.add(key)
            added_rows.append({
                "label": lbl,
                "parent_id": pid,
                "chain": pd.get("chain") or [lbl, pid],
                "rel": pd.get("rel") or "content",
                "confidence": pd.get("confidence") or 0.72,
                "source": pd.get("source") or "auto_fine_detail_proposal",
                "status": "proposed",
                "source_event_id": rec.get("id"),
                "source_statement": rec.get("statement"),
            })
    if not added_rows:
        return 0
    with qp.open("a", encoding="utf-8") as f:
        for r in added_rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return len(added_rows)
