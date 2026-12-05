"""`blind.v8` (LI.92-94): v7 plus `layers.agency` (producer, participant, subject, beneficiary), the common-sense who-did-what rule (the person whose
birthday is celebrated did not produce a party; a learner on a course gains no outcome in teaching), and chains that reach fields of skill or impact,
with classifying labels marked "instance of". Red first: the baseline shows v7 cannot tell the celebrant from the planner (an answer carries no agency
and v7 accepts it); the v8 tests are red until v8 exists."""
import json
import re
from pathlib import Path

import pytest

import lifeimage.label_match as lm
import lifeimage.two_pass as tp
from lifeimage.validate import BLIND_AGENCY, ValidationError, validate_blind_answer
from test_blind_v7 import good7

ROOT = Path(__file__).resolve().parent.parent


def _prompt(v=8):
    return (ROOT / "prompts" / f"blind.v{v}.md").read_text(encoding="utf-8")


def _blocks(v=8):
    return [json.loads(b) for b in re.findall(r"```json\n(.*?)\n```", _prompt(v), re.S)]


def good8(n=1, agency="producer"):
    a = good7(n)
    for e in a["events"]:
        e["layers"] = {"agency": agency, **e["layers"]}
    return a


# ---- the baseline: v7 today ----
def test_baseline_v7_carries_no_agency_so_celebrant_and_planner_look_alike():
    validate_blind_answer(good7(1), version=7)  # no agency at all, accepted
    assert "agency" not in _prompt(7) and all("agency" not in e["layers"] for b in _blocks(7) for e in b["events"])


# ---- the validator ----
def test_v8_accepts_every_agency_and_rejects_a_missing_or_unknown_one():
    for ag in BLIND_AGENCY:
        validate_blind_answer(good8(2, ag), version=8)
    with pytest.raises(ValidationError, match="agency"):
        validate_blind_answer(good7(1), version=8)
    with pytest.raises(ValidationError, match="agency"):
        validate_blind_answer(good8(1, "celebrant"), version=8)


def test_v7_answers_still_validate_as_v7():
    validate_blind_answer(good7(1), version=7)


def test_latest_blind_version_is_at_least_8():
    assert tp.LATEST_BLIND_VERSION >= 8


# ---- the prompt ----
def test_prompt_v8_examples_are_valid_v8_answers_and_tag_producers_and_participants():
    blocks = _blocks()
    assert len(blocks) == len(_blocks(7)) == 10
    for b in blocks:
        validate_blind_answer({"verdict": "blind", "reason": "r", **b}, version=8)
    ags = {e["layers"]["agency"] for b in blocks for e in b["events"]}
    assert {"producer", "participant"} <= ags


def test_prompt_v8_teaches_the_common_sense_rules():
    p = re.sub(r"\s+", " ", _prompt())
    for needle in ("## Agency of each event: who did what", "did not produce a birthday party", "never a gain in teaching",
                   "Only a `producer` has an outcome for others", "meaningful skill or produce meaningful impact", "instance of",
                   "A condition or occasion is content or setting, never the form of what someone does"):
        assert needle in p, needle


def test_prompt_v8_leaks_no_held_out_or_fresh_phrase():
    low = re.sub(r"\s+", " ", _prompt()).lower()
    for held_out in ("commuter", "commuting", "polling station", "ballot", "voting", "voter", "maize", "electoral", "turnout"):
        assert held_out not in low, held_out
    phrases = ["basketball", "html", "check-up", "tutoring", "pedagogy"]
    for d in lm.HELD_OUT_FRESH.values():
        phrases.append(d["text"])
        phrases += [x for r in ("form", "content", "outcome", "setting", "competence") for x in (d.get(r) or []) if " " in x or "-" in x]
    for t in phrases:
        assert t.lower() not in low, t
