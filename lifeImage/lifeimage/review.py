"""Review micro-tasks for LI.98, both Haiku and tiny (LI.97).

`role_review`: re-label each role of a library event type with its agency under the tightened definitions, blind to the old label; the result
revises the truth labels of the agency check. `focus`: say how a written statement refers to its perspective person ("the narrator" or the
phrase it uses), so statements written before writer v3 can be extracted with blind.v9's `focus`."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL = "haiku-subagent-low"
ROLE_TASK, ROLE_VERSION = "role_review", 1
FOCUS_TASK, FOCUS_VERSION = "focus", 1
NARRATOR = "the narrator"


def _header(task, version, prompts_dir):
    prefix = (Path(prompts_dir) / f"{task}.v{version}.md").read_text(encoding="utf-8")
    return {"kind": "header", "task_type": task, "model": MODEL, "prompt_version": version, "prefix": prefix}


def _task(tid, task, version, inp, verdicts):
    h = hashlib.sha256(json.dumps(inp, sort_keys=True).encode()).hexdigest()[:16]
    return {"kind": "task", "task_id": tid, "task_type": task, "prompt_version": version, "input_hash": h, "variant": 0, "k": 1,
            "input": inp, "allowed_verdicts": verdicts}


def role_input(et):
    """The type with every role's agency hidden."""
    return {"event": {"name": et["name"], "summary": et["summary"], "setting_hint": et.get("setting_hint"),
                      "roles": [{"role": r["role"], "who": r["who"]} for r in et["roles"]]}}


def build_role_batch(types, stage, prompts_dir=ROOT / "prompts", version=ROLE_VERSION):
    lines = [_header(ROLE_TASK, version, prompts_dir)]
    for i, et in enumerate(types):
        lines.append(_task(f"rr.{stage}.{i:04d}", ROLE_TASK, version, role_input(et), ["reviewed"]))
    return lines


def validate_role_review_answer(answer, task):
    from .library import AGENCY
    from .validate import ValidationError
    roles = [r["role"] for r in task["input"]["event"]["roles"]]
    ag = answer.get("agencies")
    if not isinstance(ag, list) or [x.get("role") if isinstance(x, dict) else None for x in ag] != roles:
        raise ValidationError(f"`agencies` lists every role of the type once, in the given order: {roles}")
    for x in ag:
        if set(x) != {"role", "agency", "reason"} or x["agency"] not in AGENCY or not isinstance(x["reason"], str) or not x["reason"].strip():
            raise ValidationError(f"each entry is {{role, agency, reason}} with agency in {list(AGENCY)} and a one-line reason")
    return answer


def build_focus_batch(rows, stage, prompts_dir=ROOT / "prompts", version=FOCUS_VERSION):
    """`rows`: written statements ({id, text, input}); the perspective role and its `who` are shown, its agency never."""
    lines = [_header(FOCUS_TASK, version, prompts_dir)]
    for i, r in enumerate(rows):
        role = next(x for x in r["input"]["event"]["roles"] if x["role"] == r["input"]["perspective"])
        inp = {"statement": {"id": r["id"], "text": r["text"]}, "perspective": {"role": role["role"], "who": role["who"]}}
        lines.append(_task(f"fx.{stage}.{i:04d}", FOCUS_TASK, version, inp, ["found", "absent"]))
    return lines


def check_focus(focus, text):
    """A focus is "the narrator" (the statement speaks in the first person, possibly with the subject left out, as in a log) or a phrase the
    statement uses word for word."""
    from .validate import ValidationError
    if not isinstance(focus, str) or not focus.strip() or "\n" in focus or len(focus.split()) > 8:
        raise ValidationError("`focus` is one short phrase")
    if focus != NARRATOR and focus.lower() not in text.lower():
        raise ValidationError(f"`focus` is {NARRATOR!r} or a phrase the statement uses word for word")


def validate_focus_answer(answer, task):
    from .validate import ValidationError
    if answer.get("verdict") == "absent":
        if "focus" in answer:
            raise ValidationError("an `absent` answer carries no focus")
        return answer
    check_focus(answer.get("focus"), task["input"]["statement"]["text"])
    return answer


# ---- agency_judge (LI.98 second reader, LI.99 definitions) ----
JUDGE_TASK, JUDGE_VERSION = "agency_judge", 3  # v3, LI.114: the same answer schema as v2 (mix and weight_basis from v2 on), with the running-a-body, solo-performance and purchase rules; v2, LI.104: the scale rule; v1 stays buildable (version=1)


def build_judge_batch(rows, focus, stage, prompts_dir=ROOT / "prompts", version=JUDGE_VERSION):
    """`rows`: statements ({id, text}); `focus`: {id: focus or None}. Blind to library labels and to every extractor answer."""
    lines = [_header(JUDGE_TASK, version, prompts_dir)]
    for i, r in enumerate(rows):
        inp = {"statement": {"id": r["id"], "text": r["text"]}, "focus": focus.get(r["id"]) or NARRATOR}
        lines.append(_task(f"aj.{stage}.{i:04d}", JUDGE_TASK, version, inp, ["judged"]))
    return lines


def validate_agency_judge_answer(answer, task):
    from .library import AGENCY
    from .validate import ValidationError
    if answer.get("agency") not in AGENCY:
        raise ValidationError(f"`agency` is one of {list(AGENCY)}")
    if task.get("prompt_version", 1) >= 2 and ("agency_mix" not in answer or "weight_basis" not in answer):
        raise ValidationError("agency_judge v2+ answers carry agency_mix and weight_basis (LI.105; one entry of weight 1 for a single relation)")
    if "agency_mix" in answer or "weight_basis" in answer:  # LI.105, judge v2: the weighted mix, whose heaviest agency is `agency`
        from .agency_mix import validate_agency_mix, validate_weight_basis
        if task.get("prompt_version", 1) < 2:
            raise ValidationError("agency_mix and weight_basis need agency_judge v2 or later")
        if "agency_mix" not in answer or "weight_basis" not in answer:
            raise ValidationError("agency_mix comes with weight_basis (and the reverse)")
        validate_weight_basis(answer["weight_basis"], "judge")
        validate_agency_mix(answer["agency_mix"], answer["agency"], "judge")
    return answer
