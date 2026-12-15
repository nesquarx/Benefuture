"""CPU-first multi-event statement decomposition & separate causal/privilege context (LI.133 / c82fb409).

Splits multi-event biographical/CV prose into clean atomic event clauses when clauses span
distinct domains, time windows, agencies, or causal/prerequisite steps, while keeping
tightly coupled single episodes intact. Inter-event links and privilege/adversity shifts
are stored separately (`related_events` + `context_modifiers`) so `pure_depth` / `pure_rarity`
on each atomic record remain unpolluted.
"""
from __future__ import annotations

import json
import re
from typing import Any

VALID_EVENT_RELATIONS: tuple[str, ...] = (
    "causal_trigger",
    "enabler_prerequisite",
    "privilege_context",
    "adversity_context",
    "temporal_prior",
    "concurrent",
    "part_of",
)

_PRIVILEGE_CUES = re.compile(
    r"\b(?:wealthy|affluent|physician|physicians|diplomat|academic|professor|legacy|elite|"
    r"private school|trust fund|endowed|prominent|privileged|scholarship|inheritance)\b",
    re.I,
)
_ADVERSITY_CUES = re.compile(
    r"\b(?:poverty|poor|war|refugee|orphan|orphaned|slum|displaced|displacement|famine|"
    r"downturn|layoff|laid off|losing|lost\s+(?:his|her|their|my)|accident|injury|illness|"
    r"night shift|night shifts|single-parent|rural fishing village|hardship|discrimination|drought)\b",
    re.I,
)
_CAUSAL_CUES = re.compile(
    r"\b(?:losing|lost|layoff|laid off|accident|injury|grant|award|scholarship|discovered|"
    r"diagnosis|diagnosed|pandemic|flood|bankruptcy|promotion|promoted)\b",
    re.I,
)
_PRONOUN_SUBJ = re.compile(r"^\s*(?:she|he|they|I|we|[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b")
_GERUND_TO_PAST: dict[str, str] = {
    "having": "",
    "losing": "lost",
    "working": "worked",
    "retiring": "retired",
    "growing": "grew",
    "living": "lived",
    "caring": "cared",
    "completing": "completed",
    "graduating": "graduated",
    "attending": "attended",
    "earning": "earned",
    "winning": "won",
    "teaching": "taught",
    "moving": "moved",
    "losing": "lost",
}

_BG_OPENER_RX = re.compile(
    r"^\s*(?:(Born into|Raised in|Growing up in)\s+([^,]+)),\s+(.+?)\s*$",
    re.I,
)
_DESPITE_OPENER_RX = re.compile(
    r"^\s*(?:Despite)\s+([^,]+),\s+(.+?)\s*$",
    re.I,
)
_SUBORD_OPENER_RX = re.compile(
    r"^\s*(After|Before|Having|Because|While)\s+([^,]+),\s+(.+?)\s*$",
    re.I,
)
_INLINE_CAUSAL_RX = re.compile(
    r"^\s*(.+?)(?:,\s*which\s+(?:led to|enabled|caused|allowed)|;\s*consequently,|\s+because\s+|\s+so that\s+)\s*(.+?)\s*$",
    re.I,
)
_INLINE_WHILE_RX = re.compile(
    r"^\s*(.+?)\s+(?:while)\s+((?:working|studying|caring|serving|raising|attending|living|managing|teaching)\b.+?)\s*$",
    re.I,
)
_AND_CLAUSE_RX = re.compile(
    r"^\s*(.+?\b(?:[a-z]{3,}ed|was|were|had|led|built|made|wrote|won|taught)\b[^,;]+?)\s+and\s+(?:(then|later)\s+)?(.+?)\s*$",
    re.I,
)


def _infer_subject(main_clause: str, focus: str) -> str:
    m = _PRONOUN_SUBJ.match(main_clause.strip())
    if m:
        tok = m.group(0).strip()
        low = tok.lower()
        if low in ("after", "before", "despite", "while", "because", "having", "born", "raised", "growing", "every", "each", "once", "during", "since"):
            return focus or "the person"
        return tok
    return focus or "the person"


def _normalize_clause(raw_clause: str, subject: str, *, lead_kw: str = "") -> str:
    c = raw_clause.strip().rstrip(".!?;,")
    kw = lead_kw.lower().strip()
    if kw == "born into":
        return f"{subject.capitalize() if subject.lower() in ('she', 'he', 'they', 'we') else subject} was born into {c}."
    if kw == "raised in":
        return f"{subject.capitalize() if subject.lower() in ('she', 'he', 'they', 'we') else subject} was raised in {c}."
    if kw == "growing up in":
        return f"{subject.capitalize() if subject.lower() in ('she', 'he', 'they', 'we') else subject} grew up in {c}."
    if kw == "having":
        words = c.split()
        if words and (words[0].lower().endswith("ed") or words[0].lower() in ("retired", "graduated", "completed", "earned", "moved", "won", "lost")):
            c = f"{subject} {c[0].lower() + c[1:] if len(c) > 1 else c}"
        else:
            c = f"{subject} had {c[0].lower() + c[1:] if len(c) > 1 else c}"
    else:
        words = c.split()
        if words:
            w0 = words[0].lower()
            if w0 in _GERUND_TO_PAST and _GERUND_TO_PAST[w0]:
                rest = " ".join(words[1:])
                c = f"{subject} {_GERUND_TO_PAST[w0]} {rest}".strip()
            elif not _PRONOUN_SUBJ.match(c) or words[0].lower() in ("working", "studying", "caring", "serving", "attending", "losing"):
                if w0.endswith("ing"):
                    c = f"{subject} was {c[0].lower() + c[1:]}"
                else:
                    c = f"{subject} {c[0].lower() + c[1:]}"
    c = c.strip()
    if c and c[0].islower():
        c = c[0].upper() + c[1:]
    if not c.endswith((".", "!", "?")):
        c += "."
    return c


def _single_result(statement: str, focus: str, *, confidence: float = 0.88, needs_llm: bool = False) -> dict[str, Any]:
    return {
        "is_multi_event": False,
        "confidence": round(min(0.985, max(0.015, float(confidence))), 4),
        "method": "cpu_single",
        "needs_llm": needs_llm,
        "atomic_events": [{"index": 0, "statement": statement.strip(), "focus": focus or "the person"}],
        "links": [],
    }


def _align_focus_casing(stmt: str, focus: str) -> str:
    f = (focus or "the person").strip()
    if f in stmt:
        return f
    if f.capitalize() in stmt:
        return f.capitalize()
    return f


def _build_split(
    c0_stmt: str,
    c1_stmt: str,
    focus: str,
    *,
    source_idx: int,
    target_idx: int,
    relation: str,
    cue_span: str,
    confidence: float,
    needs_llm: bool = False,
) -> dict[str, Any]:
    rel = relation if relation in VALID_EVENT_RELATIONS else "temporal_prior"
    c0 = c0_stmt.strip()
    c1 = c1_stmt.strip()
    if c0 and c0[0].islower():
        c0 = c0[0].upper() + c0[1:]
    if c1 and c1[0].islower():
        c1 = c1[0].upper() + c1[1:]
    if not c0.endswith((".", "!", "?")):
        c0 += "."
    if not c1.endswith((".", "!", "?")):
        c1 += "."
    return {
        "is_multi_event": True,
        "confidence": round(min(0.985, max(0.015, float(confidence))), 4),
        "method": "cpu_rule",
        "needs_llm": needs_llm,
        "atomic_events": [
            {"index": 0, "statement": c0, "focus": _align_focus_casing(c0, focus)},
            {"index": 1, "statement": c1, "focus": _align_focus_casing(c1, focus)},
        ],
        "links": [
            {
                "source_idx": source_idx,
                "target_idx": target_idx,
                "relation": rel,
                "confidence": round(min(0.985, max(0.015, float(confidence))), 4),
                "cue_span": cue_span,
            }
        ],
    }


def decompose_statement_cpu(statement: str, *, focus: str = "the person") -> dict[str, Any]:
    """Deterministic CPU-first splitter for multi-event biographical/CV prose."""
    s = " ".join(str(statement or "").split()).strip()
    if not s:
        return _single_result("", focus, confidence=0.9)

    # 1. Privilege / adversity origin openers: "Born into ...", "Raised in ...", "Growing up in ..."
    m = _BG_OPENER_RX.match(s)
    if m:
        kw, bg_body, main = m.group(1), m.group(2), m.group(3)
        subj = _infer_subject(main, focus)
        if _PRIVILEGE_CUES.search(bg_body):
            rel, conf = "privilege_context", 0.90
        elif _ADVERSITY_CUES.search(bg_body):
            rel, conf = "adversity_context", 0.90
        else:
            rel, conf = "temporal_prior", 0.84
        return _build_split(
            _normalize_clause(bg_body, subj, lead_kw=kw),
            main,
            focus,
            source_idx=0,
            target_idx=1,
            relation=rel,
            cue_span=f"{kw} {bg_body}",
            confidence=conf,
        )

    # 2. Adversity opener: "Despite <X>, <main>"
    m = _DESPITE_OPENER_RX.match(s)
    if m and len(m.group(1).split()) >= 2:
        adv_body, main = m.group(1), m.group(2)
        subj = _infer_subject(main, focus)
        return _build_split(
            _normalize_clause(adv_body, subj),
            main,
            focus,
            source_idx=0,
            target_idx=1,
            relation="adversity_context",
            cue_span=f"Despite {adv_body}",
            confidence=0.88,
        )

    # 3. Temporal / causal subordinators: After / Before / Having / Because / While
    m = _SUBORD_OPENER_RX.match(s)
    if m and len(m.group(2).split()) >= 2 and len(m.group(3).split()) >= 3:
        kw, sub_body, main = m.group(1), m.group(2), m.group(3)
        kw_low = kw.lower()
        subj = _infer_subject(main, focus)
        c0 = _normalize_clause(sub_body, subj, lead_kw=kw_low)
        if kw_low == "because":
            rel, src, dst, conf = "causal_trigger", 0, 1, 0.90
        elif kw_low == "before":
            rel, src, dst, conf = "temporal_prior", 1, 0, 0.86
        elif kw_low == "while":
            rel = "adversity_context" if _ADVERSITY_CUES.search(sub_body) else "concurrent"
            src, dst, conf = 0, 1, 0.84
        else:  # After / Having
            if _CAUSAL_CUES.search(sub_body):
                rel, conf = "causal_trigger", 0.88
            else:
                rel, conf = "temporal_prior", 0.85
            src, dst = 0, 1
        return _build_split(c0, main, focus, source_idx=src, target_idx=dst, relation=rel, cue_span=f"{kw} {sub_body}", confidence=conf)

    # 4. Inline causal / enabler connectors
    m = _INLINE_CAUSAL_RX.match(s)
    if m and len(m.group(1).split()) >= 4 and len(m.group(2).split()) >= 3:
        c1, c2 = m.group(1), m.group(2)
        subj = _infer_subject(c1, focus)
        low_full = s.lower()
        if " because " in low_full:
            return _build_split(c1, _normalize_clause(c2, subj), focus, source_idx=1, target_idx=0, relation="causal_trigger", cue_span="because", confidence=0.87)
        if "allowed" in low_full or "enabled" in low_full or "so that" in low_full:
            return _build_split(c1, _normalize_clause(c2, subj), focus, source_idx=0, target_idx=1, relation="enabler_prerequisite", cue_span="which enabled", confidence=0.85)
        return _build_split(c1, _normalize_clause(c2, subj), focus, source_idx=0, target_idx=1, relation="causal_trigger", cue_span="causal clause", confidence=0.85)

    # 5. Inline "while <gerund...>" (e.g., passed exam while working full time)
    m = _INLINE_WHILE_RX.match(s)
    if m and len(m.group(1).split()) >= 4 and len(m.group(2).split()) >= 3:
        c1, c2 = m.group(1), m.group(2)
        subj = _infer_subject(c1, focus)
        rel = "adversity_context" if _ADVERSITY_CUES.search(c2) or "full time" in c2.lower() or "full-time" in c2.lower() else "concurrent"
        return _build_split(c1, _normalize_clause(c2, subj), focus, source_idx=1, target_idx=0, relation=rel, cue_span=f"while {c2}", confidence=0.83)

    # 6. Ambiguous coordinated clauses joined by " and " -> low-confidence CPU candidate (escalates to LLM if enabled)
    m = _AND_CLAUSE_RX.match(s)
    if m:
        c1, conj, c2 = m.group(1), m.group(2), m.group(3)
        if len(c1.split()) >= 5 and len(c2.split()) >= 5 and (_PRONOUN_SUBJ.match(c2) or conj):
            subj = _infer_subject(c1, focus)
            return _build_split(
                c1,
                _normalize_clause(c2, subj),
                focus,
                source_idx=0,
                target_idx=1,
                relation="temporal_prior" if conj else "concurrent",
                cue_span=f"and {conj}".strip(),
                confidence=0.62,
                needs_llm=True,
            )

    return _single_result(s, focus, confidence=0.90)


def decompose_statement_llm(statement: str, *, focus: str, backend: Any) -> dict[str, Any] | None:
    """Shortlist/decomposition escalation via local Qwen3.6 (or mock backend) when CPU confidence is low."""
    if backend is None:
        return None
    sys_msg = (
        "Split multi-event statements ONLY when clauses span distinct life domains, time spans, agencies, or causal/prerequisite steps. "
        "Keep tightly coupled single episodes as 1 event. Return strict JSON:\n"
        '{"is_multi_event": bool, "confidence": 0.85, "atomic_events": [{"index": 0, "statement": "...", "focus": "..."}], '
        '"links": [{"source_idx": 0, "target_idx": 1, "relation": "causal_trigger|enabler_prerequisite|privilege_context|adversity_context|temporal_prior|concurrent|part_of", "confidence": 0.85, "cue_span": "..."}]}'
    )
    usr_msg = json.dumps({"statement": statement, "focus": focus}, ensure_ascii=False)
    try:
        from tools.local_runner import extract_json_object

        raw, _ = backend.generate_json(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}],
            temp=0.0,
            max_tokens=480,
            seed=42,
        )
        parsed = extract_json_object(raw)
        evs = parsed.get("atomic_events") or []
        if not isinstance(evs, list) or not evs:
            return None
        clean_evs = []
        for idx, ev in enumerate(evs):
            if not isinstance(ev, dict) or not str(ev.get("statement") or "").strip():
                return None
            clean_evs.append({
                "index": idx,
                "statement": str(ev["statement"]).strip(),
                "focus": str(ev.get("focus") or focus or "the person").strip(),
            })
        clean_links = []
        for lnk in parsed.get("links") or []:
            if not isinstance(lnk, dict):
                continue
            rel = lnk.get("relation")
            si, ti = lnk.get("source_idx"), lnk.get("target_idx")
            if rel in VALID_EVENT_RELATIONS and isinstance(si, int) and isinstance(ti, int) and 0 <= si < len(clean_evs) and 0 <= ti < len(clean_evs) and si != ti:
                clean_links.append({
                    "source_idx": si,
                    "target_idx": ti,
                    "relation": rel,
                    "confidence": round(min(0.985, max(0.015, float(lnk.get("confidence") or 0.82))), 4),
                    "cue_span": str(lnk.get("cue_span") or ""),
                })
        return {
            "is_multi_event": bool(parsed.get("is_multi_event")) and len(clean_evs) > 1,
            "confidence": round(min(0.985, max(0.015, float(parsed.get("confidence") or 0.84))), 4),
            "method": "llm_fallback",
            "needs_llm": False,
            "atomic_events": clean_evs,
            "links": clean_links if len(clean_evs) > 1 else [],
        }
    except Exception:
        return None


def decompose_statement(
    statement: str,
    *,
    focus: str = "the person",
    backend: Any = None,
    use_llm: bool = False,
    confidence_threshold: float = 0.75,
) -> dict[str, Any]:
    """CPU-first decomposition; escalates to local LLM only when CPU confidence < threshold."""
    cpu_res = decompose_statement_cpu(statement, focus=focus)
    if use_llm and backend is not None and (cpu_res["confidence"] < confidence_threshold or cpu_res.get("needs_llm")):
        llm_res = decompose_statement_llm(statement, focus=focus, backend=backend)
        if llm_res is not None:
            return llm_res
    return cpu_res


def compute_context_modifiers(atomic_records: list[dict[str, Any]], links: list[dict[str, Any]]) -> None:
    """Attach resolved `related_events` & separate `context_modifiers` without mutating `depth` (`pure_depth`)."""
    if not atomic_records or not links:
        return
    id_by_idx = {i: rec["id"] for i, rec in enumerate(atomic_records)}
    for lnk in links:
        si = lnk.get("source_idx")
        ti = lnk.get("target_idx")
        if si not in id_by_idx or ti not in id_by_idx:
            continue
        src_id = id_by_idx[si]
        dst_id = id_by_idx[ti]
        rel = lnk["relation"]
        conf = round(min(0.985, max(0.015, float(lnk.get("confidence") or 0.84))), 4)
        cue = lnk.get("cue_span") or ""

        atomic_records[si].setdefault("related_events", []).append({
            "target_id": dst_id,
            "relation": rel,
            "direction": "outgoing",
            "confidence": conf,
            "cue_span": cue,
        })
        atomic_records[ti].setdefault("related_events", []).append({
            "target_id": src_id,
            "relation": rel,
            "direction": "incoming",
            "confidence": conf,
            "cue_span": cue,
        })

        dst_rec = atomic_records[ti]
        pure_depth = float(dst_rec.get("depth") or 0.5)
        cm = dst_rec.setdefault("context_modifiers", {
            "pure_depth": round(pure_depth, 4),
            "privilege_shift": 0.0,
            "adversity_shift": 0.0,
            "causal_antecedents": [],
            "contextual_depth": round(pure_depth, 4),
        })
        if rel == "privilege_context":
            cm["privilege_shift"] = round(cm["privilege_shift"] - 0.08, 4)
        elif rel == "adversity_context":
            cm["adversity_shift"] = round(cm["adversity_shift"] + 0.08, 4)
        if rel in ("causal_trigger", "enabler_prerequisite", "privilege_context", "adversity_context"):
            cm["causal_antecedents"].append({"source_id": src_id, "relation": rel, "confidence": conf, "cue_span": cue})
        shifted = pure_depth + cm["privilege_shift"] + cm["adversity_shift"]
        cm["contextual_depth"] = round(min(0.95, max(0.05, shifted)), 4)
