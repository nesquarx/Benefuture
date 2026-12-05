"""`blind.v9` (LI.98): the item carries its `focus` (whose record the statement is); every participant carries an agency, exactly one is the
focus, and the focus's agency is `layers.agency`. Red first: the baseline shows v8 cannot say whose record a statement is (an answer may file
the busiest person's act, and v8 accepts participants with no agency and no focus)."""
import copy
import json
import re
from pathlib import Path

import pytest

import lifeimage.label_match as lm
import lifeimage.two_pass as tp
from lifeimage.validate import BLIND_AGENCY, ValidationError, validate_blind_answer
from test_blind_v8 import good8

ROOT = Path(__file__).resolve().parent.parent


def _prompt(v=9):
    return (ROOT / "prompts" / f"blind.v{v}.md").read_text(encoding="utf-8")


def _blocks(v=9):
    return [json.loads(b) for b in re.findall(r"```json\n(.*?)\n```", _prompt(v), re.S)]


def good9(n=1, agency="subject"):
    a = good8(n, agency)
    for e in a["events"]:
        e["relational"]["participants"] = [{"ref": "p1", "role": "birthday person", "agency": agency, "focus": True},
                                           {"ref": "p2", "role": "sister", "agency": "producer"}]
    return a


# ---- the baseline: v8 today ----
def test_baseline_v8_has_no_focus_so_the_planners_act_passes_as_the_record():
    a = good8(1, "producer")
    a["events"][0]["relational"]["participants"] = [{"ref": "p1", "role": "party planner"}]
    validate_blind_answer(a, version=8)  # nothing says whose record it is
    assert "focus" not in json.dumps(tp.blind_input({"id": "x", "text": "t"}))
    assert "`focus`" not in _prompt(8)


# ---- the validator ----
def test_v9_accepts_one_focus_matching_layers_agency():
    for ag in BLIND_AGENCY:
        validate_blind_answer(good9(2, ag), version=9)


def test_v9_rejects_missing_agency_missing_or_double_focus_and_mismatch():
    a = good9(1)
    del a["events"][0]["relational"]["participants"][1]["agency"]
    with pytest.raises(ValidationError, match="agency"):
        validate_blind_answer(a, version=9)
    a = good9(1)
    del a["events"][0]["relational"]["participants"][0]["focus"]
    with pytest.raises(ValidationError, match="focus"):
        validate_blind_answer(a, version=9)
    a = good9(1)
    a["events"][0]["relational"]["participants"][1]["focus"] = True
    with pytest.raises(ValidationError, match="focus"):
        validate_blind_answer(a, version=9)
    a = good9(1)
    a["events"][0]["relational"]["participants"][0]["agency"] = "producer"
    with pytest.raises(ValidationError, match="differs"):
        validate_blind_answer(a, version=9)
    a = good9(1)
    a["events"][0]["relational"]["participants"][1]["agency"] = "organiser"
    with pytest.raises(ValidationError, match="agency"):
        validate_blind_answer(a, version=9)
    a = good9(1)
    a["events"][0]["relational"]["participants"][0]["focus"] = "yes"
    with pytest.raises(ValidationError, match="focus"):
        validate_blind_answer(a, version=9)


def test_v8_answers_still_validate_as_v8():
    validate_blind_answer(good8(1), version=8)


def test_latest_is_9_and_the_input_carries_focus():
    assert tp.LATEST_BLIND_VERSION == 9
    assert tp.blind_input({"id": "x", "text": "t", "focus": "the narrator"}) == {"item": {"id": "x", "text": "t", "focus": "the narrator"}}
    assert tp.blind_input({"id": "x", "text": "t"}) == {"item": {"id": "x", "text": "t"}}


# ---- the prompt ----
def test_prompt_v9_examples_are_valid_and_include_a_non_producer_focus_beside_a_producer():
    blocks = _blocks()
    assert len(blocks) == len(_blocks(8)) + 1
    for b in blocks:
        validate_blind_answer({"verdict": "blind", "reason": "r", **b}, version=9)
    last = blocks[-1]["events"][0]
    ags = {p["agency"] for p in last["relational"]["participants"]}
    assert last["layers"]["agency"] == "subject" and "producer" in ags


def test_prompt_v9_teaches_focus_and_borderline_agencies():
    p = re.sub(r"\s+", " ", _prompt())
    for needle in ("## Whose record it is", "every event is filed from the focus's side", "the record is of being celebrated",
                   "a spectator, fan or audience member is a participant", "giving, hiring, advising", "a learner, trainee or examinee is a participant",
                   "Exactly one participant is the focus"):
        assert needle in p, needle


def test_prompt_v9_leaks_no_held_out_or_fresh_phrase():
    low = re.sub(r"\s+", " ", _prompt()).lower()
    for held_out in ("commuter", "commuting", "polling station", "ballot", "voting", "voter", "maize", "electoral", "turnout"):
        assert held_out not in low, held_out
    phrases = ["basketball", "html", "check-up", "tutoring", "pedagogy"]
    for d in lm.HELD_OUT_FRESH.values():
        phrases.append(d["text"])
        phrases += [x for r in ("form", "content", "outcome", "setting", "competence") for x in (d.get(r) or []) if " " in x or "-" in x]
    for t in phrases:
        assert t.lower() not in low, t
