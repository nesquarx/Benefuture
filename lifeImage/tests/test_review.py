"""LI.98 review tasks and writer v3. Acceptance: the role review hides the old agency and accepts one valid entry per role in order; the focus task
accepts `the narrator` or a phrase the statement uses, and `absent` without a focus; writer v3 answers carry such a focus; every prompt example
validates. Counterexamples: a role missing, reordered or with an unknown agency; a focus the statement never uses; a v3 statement without focus.
Baseline: a v2 statement says nothing of whose record it is (w02: the extractor filed the busiest person's act)."""
import json
import re
from pathlib import Path

import pytest

from lifeimage import review as rv
from lifeimage import writer as wr
from lifeimage.validate import ValidationError, validate_answers

ROOT = Path(__file__).resolve().parent.parent
ET = {"name": "a school prize-giving", "summary": "s", "setting_hint": "school hall",
      "roles": [{"role": "prize winner", "agency": "producer", "who": "a pupil"}, {"role": "head teacher", "agency": "producer", "who": "presents"}]}


def _ex(name):
    return [json.loads(b) for b in re.findall(r"```json\n(.*?)\n```", (ROOT / "prompts" / name).read_text(encoding="utf-8"), re.S)]


def test_baseline_v2_statement_carries_no_focus():
    task = {"prompt_version": 2, "input": {"event": {"name": "x"}}}
    wr.validate_statement_answer({"verdict": "written", "statement": "Her sister threw Ayo a party."}, task)  # whose record? unknown


def test_role_batch_hides_agency_and_validates_answers():
    lines = rv.build_role_batch([ET], "t")
    assert "agency" not in json.dumps(lines[1]["input"])
    t = lines[1]
    good = {"task_id": t["task_id"], "task_type": t["task_type"], "input_hash": t["input_hash"], "variant": 0, "model": rv.MODEL,
            "prompt_version": 1, "verdict": "reviewed", "reason": "r",
            "agencies": [{"role": "prize winner", "agency": "subject", "reason": "honoured"}, {"role": "head teacher", "agency": "producer", "reason": "runs it"}]}
    assert validate_answers([json.dumps(l) for l in lines], [json.dumps(good)]) == []
    for bad in (good["agencies"][:1], good["agencies"][::-1], [dict(good["agencies"][0], agency="winner"), good["agencies"][1]],
                [dict(good["agencies"][0], extra=1), good["agencies"][1]]):
        with pytest.raises(ValidationError):
            rv.validate_role_review_answer(dict(good, agencies=bad), lines[1])


def test_focus_task_and_check():
    row = {"id": "s1", "text": "Kwame sat the paper on Monday.", "input": {"perspective": "examinee", "event": {"roles": [{"role": "examinee", "agency": "participant", "who": "w"}]}}}
    lines = rv.build_focus_batch([row], "t")
    assert "agency" not in json.dumps(lines[1]["input"]) and lines[1]["allowed_verdicts"] == ["found", "absent"]
    t = lines[1]
    rv.validate_focus_answer({"verdict": "found", "focus": "Kwame"}, t)
    rv.validate_focus_answer({"verdict": "found", "focus": "the narrator"}, t)
    rv.validate_focus_answer({"verdict": "absent"}, t)
    for bad in ({"verdict": "found", "focus": "Ama"}, {"verdict": "found"}, {"verdict": "absent", "focus": "Kwame"}):
        with pytest.raises(ValidationError):
            rv.validate_focus_answer(bad, t)


def test_prompt_examples_validate():
    lines = rv.build_role_batch([{"name": "a school prize-giving", "summary": "s", "roles": [{"role": "prize winner", "who": "w"}, {"role": "head teacher", "who": "w"},
                                                                                             {"role": "parent in the audience", "who": "w"}]}], "t")
    rv.validate_role_review_answer(_ex("role_review.v1.md")[0], lines[1])
    texts = ["Washed Amara in the tub at six and dressed her in the green sleepsuit.",
             "Mr Osei's tomatoes were judged best in show; his granddaughter Efua carried the basket to the table."]
    for ex, text in zip(_ex("focus.v1.md"), texts):
        rv.validate_focus_answer(ex, {"input": {"statement": {"text": text}}})


def test_writer_v3_requires_focus():
    ex = _ex("statement.v3.md")[0]
    task = {"prompt_version": 3, "input": {"event": {"name": "repairing a bicycle puncture"}}}
    wr.validate_statement_answer(ex, task)
    assert wr.VERSION == 3 and "grammatical subject" in (ROOT / "prompts" / "statement.v3.md").read_text(encoding="utf-8")
    for bad in ({k: v for k, v in ex.items() if k != "focus"}, dict(ex, focus="Ayo")):
        with pytest.raises(ValidationError, match="focus"):
            wr.validate_statement_answer(bad, task)
    with pytest.raises(ValidationError, match="focus"):
        wr.validate_statement_answer(ex, {"prompt_version": 2, "input": task["input"]})


def test_agency_judge_v2_states_the_scale_rule_and_builds():
    """LI.104: v2 reads agency at the scale of the event the statement records; v1 stays buildable."""
    rows = [{"id": "s1", "text": "Kwame sat the paper."}]
    lines = rv.build_judge_batch(rows, {"s1": "Kwame"}, "t", version=2)
    assert lines[0]["prompt_version"] == 2 and "scale of the event the statement records" in re.sub(r"\s+", " ", lines[0]["prefix"])
    assert rv.build_judge_batch(rows, {"s1": "Kwame"}, "t", version=1)[0]["prompt_version"] == 1
    rv.validate_agency_judge_answer(_ex("agency_judge.v2.md")[0], lines[1])


def test_agency_judge_is_blind_and_validates():
    lines = rv.build_judge_batch([{"id": "s1", "text": "Kwame sat the paper."}, {"id": "s2", "text": "Ran the class."}], {"s1": "Kwame"}, "t", version=1)
    assert lines[1]["input"] == {"statement": {"id": "s1", "text": "Kwame sat the paper."}, "focus": "Kwame"} and lines[2]["input"]["focus"] == "the narrator"
    rv.validate_agency_judge_answer(_ex("agency_judge.v1.md")[0], lines[1])
    with pytest.raises(ValidationError):
        rv.validate_agency_judge_answer({"verdict": "judged", "agency": "maker"}, lines[1])
    assert "Anything made counts" in (ROOT / "prompts" / "agency_judge.v1.md").read_text(encoding="utf-8")


def test_judge_v2_mix_answer_passes_the_answer_schema():
    """LI.105: the answer schema must admit the judge's agency_mix and weight_basis, or runners drop them (pilot and probe, 2026-12-06)."""
    import json
    from lifeimage import review as rv
    from lifeimage.validate import validate_answers
    lines = rv.build_judge_batch([{"id": "s1", "text": "Ines wrote the guidance code for the lander."}], {"s1": "Ines"}, "t", version=2)
    t = lines[1]
    a = {"task_id": t["task_id"], "task_type": t["task_type"], "input_hash": t["input_hash"], "variant": 0, "model": lines[0]["model"],
         "prompt_version": 2, "verdict": "judged", "reason": "r", "agency": "producer", "weight_basis": "production_share",
         "agency_mix": [{"agency": "producer", "weight": 0.6, "scope": "the code"}, {"agency": "participant", "weight": 0.4, "scope": "the landing"}]}
    assert validate_answers([json.dumps(x) for x in lines], [json.dumps(a)]) == []
