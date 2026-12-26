"""LI.146 Task 2 Pre-step: deterministic sentence segmentation, PERSON/ORG spans, and focus coreference.

Pure Python (zero heavy downloads required; CI-safe). Produces exact verbatim character offsets,
focus vs. other entity tagging with confidences, and pronoun-to-antecedent coreference chains
to feed into Step 1 parsing (`li146_step1_parse.py --use-prestep`).
"""
from __future__ import annotations

import re
import time
from typing import Any

_ABBREVS = frozenset({
    "dr", "mr", "mrs", "ms", "prof", "st", "jr", "sr", "vs", "etc",
    "ph.d", "u.s", "u.k", "u.n", "e.g", "i.e", "no", "vol", "fig", "inc", "ltd",
})

_ORG_KEYWORDS = frozenset({
    "university", "institute", "college", "hospital", "ministry", "department",
    "association", "committee", "foundation", "bank", "press", "council",
    "academy", "school", "corporation", "company", "agency", "party", "court",
    "church", "museum", "center", "centre", "lab", "laboratory", "organization",
    "organisation", "society", "union", "federation", "board", "commission",
    "bureau", "office", "library", "clinic", "inc", "ltd", "llc",
    "borders", "group", "team", "alliance", "collective", "network",
    "project", "coalition", "studio", "ventures", "partners",
})

_SENT_STOP_WORDS = frozenset({
    "the", "a", "an", "in", "on", "at", "by", "for", "with", "from", "to", "of",
    "and", "or", "but", "as", "is", "was", "were", "are", "be", "been", "had",
    "has", "have", "he", "she", "his", "her", "him", "they", "their", "them",
    "it", "its", "this", "that", "these", "those", "when", "where", "while",
    "after", "before", "during", "until", "since", "however", "although",
    "according", "later", "early", "first", "second", "third", "new", "also",
    "both", "many", "most", "some", "several", "other", "another",
})

_FEMALE_HINTS = frozenset({
    "marie", "ada", "maya", "rosa", "margaret", "elizabeth", "mary", "anne", "anna",
    "sarah", "jane", "ellen", "frances", "grace", "alice", "helen", "clara", "emily",
    "ruth", "susan", "patricia", "linda", "barbara", "katherine", "catherine", "julia",
    "indira", "malala", "wangari", "rosalind", "rosalynn", "toni", "savitribai",
    "mother", "daughter", "sister", "wife", "woman", "girl", "she", "her", "hers",
})
_MALE_HINTS = frozenset({
    "pierre", "albert", "isaac", "charles", "john", "james", "robert", "william",
    "david", "richard", "joseph", "thomas", "michael", "paul", "mark", "peter",
    "martin", "henry", "george", "edward", "nikola", "nelson", "alan", "warren",
    "father", "son", "brother", "husband", "man", "boy", "he", "him", "his",
})

_PRONOUN_RX = re.compile(r"\b(I|me|my|myself|he|him|his|himself|she|her|hers|herself|they|them|their|themselves|it|its|itself)\b", re.I)
_CAP_SPAN_RX = re.compile(
    r"\b(?:(?:Dr|Mr|Mrs|Ms|Prof|Sir|Lady|Lord|King|Queen|President|Senator)\.\s+)?"
    r"[A-Z][a-zA-Z'’\-]*(?:\s+(?:of|the|for|and|&|de|van|von|al|la|el)?\s*[A-Z][a-zA-Z'’\-]*)*"
)


def split_sentences(text: str) -> list[dict[str, Any]]:
    """Split `text` into verbatim sentences preserving exact `[start, end)` offsets."""
    if not text or not text.strip():
        return []
    out: list[dict[str, Any]] = []
    n = len(text)
    start = 0
    i = 0
    while i < n:
        ch = text[i]
        if ch in ".!?" and (i + 1 >= n or text[i + 1].isspace()):
            # Check for abbreviations or single-letter initials before splitting.
            left = text[start:i].rstrip()
            last_tok = left.split()[-1].lower().strip("([\"'“”") if left.split() else ""
            is_abbrev = (
                ch == "."
                and (
                    last_tok in _ABBREVS
                    or (len(last_tok) == 1 and last_tok.isalpha())
                    or re.fullmatch(r"(?:[a-z]\.)+[a-z]", last_tok) is not None
                )
            )
            if not is_abbrev:
                j = i + 1
                while j < n and text[j] in "\"')”’]":
                    j += 1
                s_start = start
                while s_start < j and text[s_start].isspace():
                    s_start += 1
                s_end = j
                while s_end > s_start and text[s_end - 1].isspace():
                    s_end -= 1
                if s_end > s_start:
                    out.append({
                        "index": len(out),
                        "start": s_start,
                        "end": s_end,
                        "text": text[s_start:s_end],
                    })
                start = j
                i = j
                continue
        i += 1
    if start < n:
        s_start = start
        while s_start < n and text[s_start].isspace():
            s_start += 1
        s_end = n
        while s_end > s_start and text[s_end - 1].isspace():
            s_end -= 1
        if s_end > s_start:
            out.append({
                "index": len(out),
                "start": s_start,
                "end": s_end,
                "text": text[s_start:s_end],
            })
    return out


def _focus_tokens(focus: str) -> tuple[str, set[str]]:
    f_clean = (focus or "").strip()
    toks = {t.lower() for t in re.findall(r"[A-Za-z]+", f_clean) if len(t) >= 3}
    return f_clean.lower(), toks


def extract_person_org_spans(text: str, focus: str) -> list[dict[str, Any]]:
    """Detect focus person, other named PERSONs, and ORGs with confidence scores."""
    f_low, f_toks = _focus_tokens(focus)
    sents = split_sentences(text)
    sent_starts = {s["start"] for s in sents}

    found: dict[tuple[str, str], dict[str, Any]] = {}
    for m in _CAP_SPAN_RX.finditer(text or ""):
        span = m.group(0).strip()
        if not span:
            continue
        low = span.lower()
        words = re.findall(r"[A-Za-z]+", low)
        if not words:
            continue
        # Skip single stopwords at sentence start.
        if len(words) == 1 and m.start() in sent_starts and words[0] in _SENT_STOP_WORDS:
            continue
        if len(words) == 1 and words[0] in _SENT_STOP_WORDS:
            continue
        # Classify ORG vs PERSON.
        is_org = any(w in _ORG_KEYWORDS for w in words)
        if is_org:
            etype = "ORG"
            is_focus = False
            conf = 0.88 if len(words) >= 2 else 0.72
        else:
            is_exact_focus = bool(f_low) and (low == f_low or f_low in low)
            is_partial_focus = bool(f_toks) and len(words) == 1 and words[0] in f_toks
            is_focus = is_exact_focus or is_partial_focus
            if is_exact_focus:
                etype = "PERSON"
                conf = 0.96
            elif is_partial_focus:
                etype = "PERSON"
                conf = 0.86
            elif len(words) >= 2:
                etype = "PERSON"
                conf = 0.78
            else:
                # Skip lone capitalized words that aren't the focus (often cities/months/nouns).
                continue

        key = (span, etype)
        if key not in found or conf > found[key]["confidence"]:
            found[key] = {
                "text": span,
                "type": etype,
                "is_focus": is_focus,
                "start": m.start(),
                "end": m.end(),
                "confidence": round(conf, 4),
            }
    return sorted(found.values(), key=lambda e: e["start"])


def _infer_gender(name: str, context_text: str = "") -> str | None:
    toks = [t.lower() for t in re.findall(r"[A-Za-z]+", name)]
    if any(t in _FEMALE_HINTS for t in toks):
        return "F"
    if any(t in _MALE_HINTS for t in toks):
        return "M"
    # Optional fallback cue if context text contains an explicit pronoun right after the name.
    ctx_low = context_text.lower()
    if re.search(r"\b(her|she)\b", ctx_low) and not re.search(r"\b(he|his|him)\b", ctx_low):
        return "F"
    if re.search(r"\b(he|his|him)\b", ctx_low) and not re.search(r"\b(her|she)\b", ctx_low):
        return "M"
    return None


def resolve_focus_coreference(
    sentences: list[dict[str, Any]],
    spans: list[dict[str, Any]],
    focus: str,
    *,
    entity_kind: str = "person",
) -> list[dict[str, Any]]:
    """Resolve pronouns per sentence against salient focus and recent non-focus PERSON mentions."""
    focus_name = (focus or "").strip() or "the focus person"
    is_org = str(entity_kind or "person").lower() == "organisation"
    focus_gender = None if is_org else _infer_gender(focus_name, " ".join(s["text"] for s in sentences[:2]))
    person_spans = [e for e in spans if e["type"] == "PERSON"]

    last_female: tuple[str, bool] | None = (focus_name, True) if focus_gender == "F" else None
    last_male: tuple[str, bool] | None = (focus_name, True) if focus_gender == "M" else None
    last_any: tuple[str, bool] = (focus_name, True)

    coref: list[dict[str, Any]] = []
    for sent in sentences:
        s_start, s_end, s_idx = sent["start"], sent["end"], sent["index"]
        # Update antecedents with PERSON spans appearing inside this sentence (in order).
        local_persons = [e for e in person_spans if s_start <= e["start"] < s_end]
        sent_events: list[tuple[int, str, Any]] = []
        for e in local_persons:
            sent_events.append((e["start"], "ent", e))
        for m in _PRONOUN_RX.finditer(sent["text"]):
            sent_events.append((s_start + m.start(), "pro", m.group(0)))
        sent_events.sort(key=lambda x: x[0])

        for _pos, kind, obj in sent_events:
            if kind == "ent":
                ename = str(obj["text"])
                is_f = bool(obj["is_focus"])
                eg = focus_gender if is_f else _infer_gender(ename)
                last_any = (focus_name if is_f else ename, is_f)
                if eg == "F":
                    last_female = (focus_name if is_f else ename, is_f)
                elif eg == "M":
                    last_male = (focus_name if is_f else ename, is_f)
            else:
                pron = str(obj)
                pl = pron.lower()
                if pl in ("i", "me", "my", "myself"):
                    coref.append({
                        "sentence_index": s_idx,
                        "mention": pron,
                        "resolved_to": focus_name,
                        "is_focus": True,
                        "confidence": 0.94,
                    })
                elif pl in ("she", "her", "hers", "herself"):
                    target, is_f = last_female if last_female is not None else last_any
                    conf = 0.88 if last_female is not None else 0.65
                    coref.append({
                        "sentence_index": s_idx,
                        "mention": pron,
                        "resolved_to": target,
                        "is_focus": is_f,
                        "confidence": conf,
                    })
                elif pl in ("he", "him", "his", "himself"):
                    target, is_f = last_male if last_male is not None else last_any
                    conf = 0.88 if last_male is not None else 0.65
                    coref.append({
                        "sentence_index": s_idx,
                        "mention": pron,
                        "resolved_to": target,
                        "is_focus": is_f,
                        "confidence": conf,
                    })
                elif pl in ("they", "them", "their", "themselves"):
                    coref.append({
                        "sentence_index": s_idx,
                        "mention": pron,
                        "resolved_to": focus_name if is_org else "group",
                        "is_focus": is_org,
                        "confidence": 0.72 if is_org else 0.6,
                    })
                elif pl in ("it", "its", "itself") and is_org:
                    coref.append({
                        "sentence_index": s_idx,
                        "mention": pron,
                        "resolved_to": focus_name,
                        "is_focus": True,
                        "confidence": 0.85,
                    })
    return coref


def annotate_paragraph(text: str, focus: str, *, entity_kind: str = "person") -> dict[str, Any]:
    """Run full deterministic pre-step on one paragraph."""
    t0 = time.perf_counter()
    sents = split_sentences(text or "")
    ents = extract_person_org_spans(text or "", focus or "")
    coref = resolve_focus_coreference(sents, ents, focus or "", entity_kind=entity_kind)
    return {
        "focus": focus,
        "entity_kind": entity_kind,
        "sentences": sents,
        "entities": ents,
        "coref": coref,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def format_prestep_context(ann: dict[str, Any]) -> str:
    """Format compact pre-step summary block to prepend to Step 1 user prompt."""
    lines = ["Pre-step analysis (use verbatim sentences and keep actor='other' for non-focus entities):"]
    for s in ann.get("sentences") or []:
        lines.append(f"[S{s['index']}] {s['text']}")
    ents = ann.get("entities") or []
    if ents:
        ent_strs = [
            f"{e['text']} ({e['type']}, {'FOCUS' if e['is_focus'] else 'OTHER'})"
            for e in ents[:12]
        ]
        lines.append("Entities: " + "; ".join(ent_strs))
    coref = ann.get("coref") or []
    if coref:
        cr_strs = [
            f"[S{c['sentence_index']}] {c['mention']} -> {c['resolved_to']} ({'FOCUS' if c['is_focus'] else 'OTHER'}, c={c['confidence']})"
            for c in coref[:12]
        ]
        lines.append("Coreference: " + "; ".join(cr_strs))
    return "\n".join(lines)
