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

GLOBAL_NAMES: tuple[str, ...] = (
    "Kofi",
    "Haruka",
    "Sana",
    "Tunde",
    "Farah",
    "Tomasz",
    "Aisha",
    "Chidi",
    "Mina",
    "Rohan",
    "Yuki",
    "Nadia",
    "Darius",
    "Leila",
    "Hao",
    "Siti",
    "Bram",
    "Zainab",
    "Nikhil",
    "Soo-jin",
    "Kwame",
    "Beatriz",
    "Oskar",
    "Ananya",
    "Tariq",
    "Katarina",
    "Juma",
    "Camila",
    "Linh",
    "Ibrahim",
    "Rina",
    "Piotr",
    "Wanjiku",
    "Sora",
    "Deepak",
    "Salma",
    "Gael",
    "Thao",
    "Chinedu",
    "Mei-ling",
)


def _pick_index(task_id: str, modulus: int, salt: str = "") -> int:
    digest = hashlib.sha256(f"{task_id}:{salt}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % modulus


def style_directive_for_task(task_id: str, task_type: str) -> str:
    """Return a style & setting variation cue for generation prompts."""
    if task_type == "source_statement":
        st = GRAMMATICAL_STYLES[_pick_index(task_id, len(GRAMMATICAL_STYLES), "style")]
        city = GLOBAL_SETTINGS[_pick_index(task_id, len(GLOBAL_SETTINGS), "city")]
        name = GLOBAL_NAMES[_pick_index(task_id, len(GLOBAL_NAMES), "name")]
        return (
            f"Grammatical style requirement: use '{st['label']}' ({st['cue']}). "
            f"Avoid overused names (Amara, Elena, Liam, Priya, Mateo), avoid 'demonstrating...'/'benefited from...' clichés, "
            f"and if a person name or city fits naturally consider {name} / {city} (or 'I' for first-person)."
        )
    if task_type == "domain_refine_events":
        start = _pick_index(task_id, len(GRAMMATICAL_STYLES), "dre")
        n1 = GLOBAL_NAMES[_pick_index(task_id, len(GLOBAL_NAMES), "n1")]
        n2 = GLOBAL_NAMES[(_pick_index(task_id, len(GLOBAL_NAMES), "n1") + 11) % len(GLOBAL_NAMES)]
        c1 = GLOBAL_SETTINGS[_pick_index(task_id, len(GLOBAL_SETTINGS), "c1")]
        c2 = GLOBAL_SETTINGS[(_pick_index(task_id, len(GLOBAL_SETTINGS), "c1") + 5) % len(GLOBAL_SETTINGS)]
        roles = ("engineer", "nurse", "teacher", "technician", "planner", "auditor", "carpenter", "researcher")
        role_hint = roles[_pick_index(task_id, len(roles), "role")]
        return (
            "Style diversity requirement: write the `candidate_events` in 4 DIFFERENT grammatical voices rotating across slots: "
            "(1) First-person ('I ...' / 'My ...', setting focus='I' or 'my'); "
            f"(2) Resume / CV action bullet mentioning a role (set focus='{role_hint}' verbatim inside the sentence); "
            f"(3) Passive or institutional/civic record phrasing naming {n1} in {c1} (focus='{n1}' verbatim); "
            f"(4) Plain biographical/third-person sentence naming {n2} in {c2} (focus='{n2}' verbatim). "
            f"Style order seed: {GRAMMATICAL_STYLES[start]['label']}. "
            "Do NOT reuse Amara, Elena, Liam, Priya, or Mateo, and avoid cliché phrases like 'demonstrating...' or 'benefited from...'."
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
