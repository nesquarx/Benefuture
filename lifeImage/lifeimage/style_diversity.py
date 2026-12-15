"""Grammatical style diversity & anti-template auditing for generated Life Image events."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from typing import Any

from . import global_names as gn

GRAMMATICAL_STYLES: tuple[dict[str, str], ...] = (
    {
        "id": "first_person_diary",
        "label": "First-person diary note",
        "cue": "Write in first-person ('I ...' / 'My ...') as a personal diary or log entry from the actor's own voice.",
    },
    {
        "id": "third_person_biography",
        "label": "Third-person biographical clause",
        "cue": "Write as a plain biographical sentence naming the person naturally without template filler.",
    },
    {
        "id": "resume_cv_bullet",
        "label": "Resume / CV action statement",
        "cue": "Write in crisp curriculum-vitae style (past-tense concrete accomplishment or role milestone for a named person).",
    },
    {
        "id": "news_press_report",
        "label": "Local news / field dispatch",
        "cue": "Write like a brief factual local news or community dispatch sentence naming a person and place.",
    },
    {
        "id": "casual_message",
        "label": "Conversational message",
        "cue": "Write like an everyday message or text update to a friend or relative describing what happened.",
    },
    {
        "id": "institutional_record",
        "label": "Administrative / civic registry prose",
        "cue": "Write in clean factual civic or clinical record phrasing with natural human detail and zero statistical jargon.",
    },
    {
        "id": "prospectus_profile",
        "label": "Cohort / alumni prospectus vignette",
        "cue": "Write like an educational or fellowship prospectus profile sentence describing one individual's real action.",
    },
)


def _load_global_pools() -> tuple[tuple[str, ...], tuple[str, ...]]:
    db = gn.load_name_db()
    names: list[str] = []
    cities: list[str] = []
    for block in (db.get("regions") or {}).values():
        names.extend(str(g["name"]) for g in (block.get("given") or []))
        cities.extend(str(c) for c in (block.get("cities") or []))
    return tuple(names), tuple(cities)


GLOBAL_NAMES, GLOBAL_SETTINGS = _load_global_pools()


def _pick_index(task_id: str, modulus: int, salt: str = "") -> int:
    digest = hashlib.sha256(f"{task_id}:{salt}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % modulus


def style_directive_for_task(task_id: str, task_type: str) -> str:
    """Return a style & setting variation cue using the full global name & city database."""
    banned = ", ".join(sorted((
        "Amara", "Elena", "Liam", "Priya", "Mateo", "Kenji", "Ravi", "David",
        "Elias", "Vance", "Aris", "Thorne",
    )))
    if task_type == "source_statement":
        st = GRAMMATICAL_STYLES[_pick_index(task_id, len(GRAMMATICAL_STYLES), "style")]
        p = gn.pick_deterministic(task_id, salt="source_person")
        return (
            f"Grammatical style requirement: use '{st['label']}' ({st['cue']}). "
            f"Write ONE single-sentence concrete event for ONE individual human actor (never an organization, committee, or static document description). "
            f"Avoid overused names ({banned}), never copy statistical taxonomy labels/codes (ISCED, COFOG, OECD, 'short-cycle general programme', 'post-secondary non-tertiary'), "
            f"avoid 'demonstrating...'/'benefited from...'/'was observed working'/'to solve a complex problem' clichés, "
            f"and if a person name or city fits naturally consider {p['full_name']} / {p['city']} (or 'I' for first-person)."
        )
    if task_type == "domain_refine_events":
        start = _pick_index(task_id, len(GRAMMATICAL_STYLES), "dre")
        p1 = gn.pick_deterministic(task_id, salt="dre_slot3")
        p2 = gn.pick_deterministic(task_id, salt="dre_slot4")
        if p2["given"] == p1["given"]:
            p2 = gn.pick_deterministic(task_id + ":alt", salt="dre_slot4_b")
        return (
            "Style diversity requirement: write the `candidate_events` in 4 DIFFERENT grammatical voices rotating across slots: "
            "(1) First-person ('I ...' / 'My ...', setting focus='I' or 'my'); "
            "(2) Complete grammatical sentence starting with 'A <lowercase role> ...' or 'The <lowercase role> ...' "
            "(e.g. 'A mechanical engineer ...', 'The ethnographer ...' — NEVER capitalize the role noun like 'A Mechanical engineer' or 'The Ethnographer', "
            "and NEVER write a bare article-less headline like 'Curator arranged...' or a colon prefix like 'Printmaker: Squeegeed...'), "
            "naming a realistic practitioner/role belonging strictly to this domain (copy that exact lowercase role noun verbatim into focus); "
            f"(3) Passive or institutional/civic record phrasing naming {p1['full_name']} in {p1['city']} (focus='{p1['given']}' verbatim); "
            f"(4) Plain biographical/third-person sentence naming {p2['full_name']} in {p2['city']} (focus='{p2['given']}' verbatim). "
            f"Every actor MUST be an individual human (NEVER an organization, board, committee, or static job-description summary). "
            f"Use AT MOST ONE geographic city or region per sentence (if the domain context mentions a city, replace it with the slot's city instead of placing a person 'in CityA ... in CityB'). "
            f"Never quote ISCED/COFOG/OECD taxonomy labels or codes verbatim (write natural everyday language), match role & geography plausibly to the domain, "
            f"style order seed: {GRAMMATICAL_STYLES[start]['label']}. "
            f"Do NOT reuse {banned}, and avoid cliché phrases like 'demonstrating...', 'benefited from...', 'was observed working', or 'to solve a complex problem'."
        )
    return ""


_FIRST_PERSON = re.compile(r"^\s*(?:I|My|We|Our)\b|\b(?:I|my|me)\b")
_RESUME_VERB = re.compile(
    r"\b(?:led|managed|coordinated|completed|developed|designed|published|founded|taught|supervised|built|graduated|earned|filed)\b",
    re.I,
)
_PASSIVE_IMPERSONAL = re.compile(r"\b(?:was|were|been)\s+[a-z]+ed\b", re.I)
_RECORD_MARKER = re.compile(r"\b(?:registered|certified|enrolled|admitted|licensed|inspected|audited|diagnosed)\b", re.I)


def classify_style(statement: str) -> str:
    """Classify a generated statement into coarse grammatical voice buckets."""
    s = (statement or "").strip()
    if not s:
        return "empty"
    if _FIRST_PERSON.search(s):
        return "first_person"
    if _RECORD_MARKER.search(s):
        return "formal_record"
    if _PASSIVE_IMPERSONAL.search(s):
        return "passive_or_impersonal"
    if _RESUME_VERB.search(s) and len(s.split()) <= 26:
        return "resume_or_accomplishment"
    return "third_person_narrative"


def audit_style_diversity(statements: list[str]) -> dict[str, Any]:
    """Compute grammatical style counts and opening-phrase repetition metrics."""
    clean = [s.strip() for s in statements if isinstance(s, str) and s.strip()]
    if not clean:
        return {"total": 0, "style_counts": {}, "unique_styles": 0, "dominant_style_share": 0.0, "repeated_openings": 0}
    styles = Counter(classify_style(s) for s in clean)
    openings = Counter(" ".join(s.lower().split()[:2]) for s in clean)
    repeated = sum(c - 1 for c in openings.values() if c > 1)
    top_share = max(styles.values()) / len(clean)
    return {
        "total": len(clean),
        "style_counts": dict(sorted(styles.items())),
        "unique_styles": len(styles),
        "dominant_style_share": round(top_share, 4),
        "repeated_openings": repeated,
    }
