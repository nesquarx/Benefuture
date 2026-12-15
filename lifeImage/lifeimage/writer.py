"""Statement writer (LI.92, LI.96-97): turns an event type from the library, one role's perspective, fillers drawn from its placeholders, a persona
and a voice into one plain statement, written by a Haiku runner. Statements are then extracted blind (blind.v8); the perspective's agency is kept
apart as the check of the extractor's `layers.agency` (the common-sense bar made measurable)."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASK = "statement"
VERSION = 3  # v3 (LI.98): the perspective person is the speaker or the grammatical subject, and the answer names them in `focus`; v2: the perspective person's own act unmistakable (w01: a terse log hid who cooked)
MODEL = "haiku-subagent-low"
VOICES = ("diary", "message", "report", "life_story", "log")
REGIONS = ("South Asia", "East Asia", "Southeast Asia", "Sub-Saharan Africa", "North Africa and West Asia", "Europe", "North America",
           "Latin America", "Oceania", "Central Asia")
MAX_WORDS = 60


def _r(seed, *parts):
    return int(hashlib.sha256(":".join(map(str, (seed,) + parts)).encode()).hexdigest()[:12], 16)


def compose(et, role, seed):
    """The task input for type `et` from the perspective of `role` (a role name of the type), deterministic in `seed`."""
    r = next(x for x in et["roles"] if x["role"] == role)
    fillers = {p["slot"]: p["examples"][_r(seed, et["name"], p["slot"]) % len(p["examples"])] for p in et["placeholders"]}
    lo, hi = et["age_range"]
    regions = list(REGIONS) if et["regions"] == "global" else et["regions"]
    persona = {"age": lo + _r(seed, et["name"], "age") % (hi - lo + 1), "region": regions[_r(seed, et["name"], "region") % len(regions)]}
    event = {k: et[k] for k in ("name", "summary", "roles", "setting_hint")}
    event["roles"] = [{k: x[k] for k in ("role", "agency", "who")} for x in et["roles"]]  # v3 role keys only: a v4 bank's mix, basis and notes never reach the writer (LI.120)
    return {"event": event, "perspective": role, "fillers": fillers, "persona": persona,
            "voice": VOICES[_r(seed, et["name"], role, "voice") % len(VOICES)]}, r["agency"]


def build_batch(pairs, stage, prompts_dir=ROOT / "prompts", version=VERSION):
    """`pairs`: [(task_input, agency)] -> (batch lines, {task_id: agency}); the agency is never shown to the writer."""
    prefix = (Path(prompts_dir) / f"{TASK}.v{version}.md").read_text(encoding="utf-8")
    lines = [{"kind": "header", "task_type": TASK, "model": MODEL, "prompt_version": version, "prefix": prefix}]
    truth = {}
    for i, (inp, ag) in enumerate(pairs):
        tid = f"st.{stage}.{i:04d}"
        h = hashlib.sha256(json.dumps(inp, sort_keys=True).encode()).hexdigest()[:16]
        lines.append({"kind": "task", "task_id": tid, "task_type": TASK, "prompt_version": version, "input_hash": h, "variant": 0, "k": 1,
                      "input": inp, "allowed_verdicts": ["written"]})
        truth[tid] = ag
    return lines, truth


def validate_statement_answer(answer, task):
    from .validate import ValidationError
    s = answer.get("statement")
    if not isinstance(s, str) or not s.strip() or "\n" in s:
        raise ValidationError("`statement` is one non-empty line")
    if len(s.split()) > MAX_WORDS:
        raise ValidationError(f"statement has {len(s.split())} words, at most {MAX_WORDS}")
    if re.search(r"\b[csf]\.[a-z][a-z0-9_]+\b", s):
        raise ValidationError("statement names a domain id")
    if task["input"]["event"]["name"].lower() in s.lower():
        raise ValidationError("statement copies the event type's name word for word")
    if task.get("prompt_version", 1) >= 3:
        from .review import check_focus
        check_focus(answer.get("focus"), s)
    elif "focus" in answer:
        raise ValidationError("`focus` belongs to statement v3 onward")
    return answer
