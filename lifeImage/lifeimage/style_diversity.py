"""Grammatical style diversity & anti-template auditing for generated Life Image events."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from typing import Any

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

GLOBAL_SETTINGS: tuple[str, ...] = (
    "Pune",
    "Lagos",
    "Osaka",
    "Nairobi",
    "Jakarta",
    "São Paulo",
    "Cairo",
    "Manila",
    "Dhaka",
    "Seoul",
    "Bengaluru",
    "Ho Chi Minh City",
    "Mexico City",
    "Warsaw",
    "Toronto",
    "Accra",
)


def _pick_index(task_id: str, modulus: int, salt: str = "") -> int:
    digest = hashlib.sha256(f"{task_id}:{salt}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % modulus


def style_directive_for_task(task_id: str, task_type: str) -> str:
    """Return a style & setting variation cue for generation prompts."""
    if task_type == "source_statement":
        st = GRAMMATICAL_STYLES[_pick_index(task_id, len(GRAMMATICAL_STYLES), "style")]
        city = GLOBAL_SETTINGS[_pick_index(task_id, len(GLOBAL_SETTINGS), "city")]
        return (
            f"Grammatical style requirement: use '{st['label']}' ({st['cue']}). "
            f"Avoid repeating stereotyped templates or overusing Lyon; situate in {city} if a place fits naturally."
        )
    if task_type == "domain_refine_events":
        start = _pick_index(task_id, len(GRAMMATICAL_STYLES), "dre")
        chosen = [GRAMMATICAL_STYLES[(start + i) % len(GRAMMATICAL_STYLES)]["label"] for i in range(4)]
        c1 = GLOBAL_SETTINGS[_pick_index(task_id, len(GLOBAL_SETTINGS), "c1")]
        c2 = GLOBAL_SETTINGS[(_pick_index(task_id, len(GLOBAL_SETTINGS), "c1") + 5) % len(GLOBAL_SETTINGS)]
        return (
            "Style diversity requirement: write the 4 `candidate_events` in 4 DIFFERENT grammatical voices "
            f"({'; '.join(chosen)}) with varied geographical settings (e.g. {c1}, {c2}) rather than identical 3rd-person templates."
        )
    return ""


_FIRST_PERSON = re.compile(r"^\s*(?:I|My|We|Our)\b|\b(?:I|my|me|we|our)\b")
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
