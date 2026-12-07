"""Radius follows the stated statement actor (LI.110-LI.115): outcome tests; the rarity rule itself is tested with credentials."""
import copy

import pytest

from lifeimage import depth as D
from lifeimage.governed import governed

SRC = {"kind": "estimate", "name": None, "url": None, "year": None, "region": None}


def _etype(**kw):
    e = {"task_id": "et.test.law_school", "life_stages": ["adulthood"], "age_range": [22, 30],
         "frequency": {"per": "year", "typical": 1},
         "prevalence": {"share_engaged": 0.2, "cohort": "adulthood", "confidence": 0.5, "basis": "t", "source": SRC}}
    e.update(kw)
    return e


def _r(entry, age=None, ctx=None, log=None):
    actor = {} if age is None else {"age": age}
    if ctx:
        actor["context"] = ctx
    return D.library_event_radius(entry, actor=actor, log=log)


def test_same_type_stated_young_and_old_actor_differ_in_privileged_radius_only():
    e = _etype()
    young, old = _r(e, 13), _r(e, 45)
    assert young["radius"] == old["radius"] == D.library_event_radius(e)["radius"]  # pure default is the type cohort radius
    assert young["privileged_radius"] > old["privileged_radius"]  # advanced for the age is rarer
    assert young["privilege"]["basis"] == "actor"
    # bounded by the cap: p falls at most by max_rarity_factor_up
    capped = D.prevalence_radius("adult", 0.2 / governed("rarity.privilege.max_rarity_factor_up"))
    assert young["radius"] <= young["privileged_radius"] <= capped + 1e-9
    assert old["privileged_radius"] <= old["radius"]  # older than typical: never rarer


def test_unstated_age_falls_back_to_type_cohort_loudly():
    e, log = _etype(), []
    res = _r(e, None, log=log)
    assert res["privileged_radius"] == res["radius"]
    rec = [x for x in log if x["mechanism"] == "library_event_radius.actor_age"]
    assert len(rec) == 1 and rec[0]["substitute"] == "type cohort radius" and rec[0]["reason"]


def test_no_actor_leaves_result_unchanged_and_silent():
    log = []
    res = D.library_event_radius(_etype(), log=log)
    assert "privileged_radius" not in res and not log


def test_from_birth_act_stays_at_the_anchors_whatever_the_stated_age():
    e = _etype(age_range=[0, 100], life_stages=["infancy", "adulthood"],
               prevalence={"share_engaged": 0.97, "cohort": "all", "confidence": 0.5, "basis": "t", "source": SRC})
    for age in (1, 13, 45, 80):
        res = _r(e, age)
        assert res["privileged_radius"] == res["radius"] <= governed("radius.anchor.child")
    baby = _etype(age_range=[0, 2], life_stages=["infancy"],
                  prevalence={"share_engaged": 0.99, "cohort": "infancy", "confidence": 0.5, "basis": "t", "source": SRC})
    res = _r(baby, 1)
    assert res["privileged_radius"] == res["radius"] <= governed("radius.anchor.baby") + 0.01


def test_stated_context_moves_only_the_privileged_radius_within_caps():
    e = _etype()
    e["prevalence"]["context_rates"] = {"challenges": {"low-vision": {"share": 0.0005, "source": "test source", "confidence": 0.4}}}
    plain = _r(e, 26)
    ctx = _r(e, 26, {"challenges": "low-vision"})
    assert ctx["radius"] == plain["radius"]
    assert ctx["privileged_radius"] > plain["privileged_radius"]
    cap = D.prevalence_radius("adult", 0.2 / governed("rarity.privilege.max_rarity_factor_up"))
    assert ctx["privileged_radius"] <= cap + 1e-9 and ctx["privilege"]["capped_up"]
    # a context value with no sourced rate is never inferred: skipped and listed
    unk = _r(e, 26, {"demographics": "unlisted-group"})
    assert unk["privileged_radius"] == plain["privileged_radius"] and "demographics:unlisted-group" in unk["privilege"]["unsourced"]


def test_type_without_prevalence_baseline_degrades_loudly():
    e, log = copy.deepcopy(_etype()), []
    del e["prevalence"]
    res = _r(e, 13, log=log)
    assert res["privileged_radius"] is None and any(x["mechanism"] == "library_event_radius.actor_prevalence" for x in log)
