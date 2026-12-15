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


def test_unsourced_age_leaves_young_and_old_actor_at_the_pure_radius():
    e = _etype()
    young, old = _r(e, 13), _r(e, 45)
    assert young["radius"] == old["radius"] == D.library_event_radius(e)["radius"]  # pure default is the type cohort radius
    assert young["privileged_radius"] == old["privileged_radius"] == young["radius"]  # no sourced age rate: no age factor (LI.117)
    assert young["privilege"]["basis"] == "type_cohort" and "age:13" in young["privilege"]["unsourced"]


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








def test_from_birth_type_unmoved_by_age_and_logs_no_age_profile():
    e = _etype(age_range=[0, 100], life_stages=["infancy", "adulthood"],
               prevalence={"share_engaged": 0.5, "cohort": "all", "confidence": 0.5, "basis": "t", "source": SRC})
    log = []
    a, b = _r(e, 3, log=log), _r(e, 70, log=log)
    assert a["privileged_radius"] == b["privileged_radius"] == a["radius"]
    assert not [x for x in log if x["mechanism"] == "library_event_radius.actor_age_profile"]


def test_sourced_hetus_type_has_survey_age_shape_and_no_degradation():
    import json
    rows = {json.loads(l)["task_id"]: json.loads(l) for l in open(D.__file__.replace("lifeimage/depth.py", "data/library/event_types_v3.jsonl"))}
    e, log = rows["et.s01.0008"], []  # preparing a family meal: HETUS rate 0.29 (15-19) against 0.67 (45-64)
    young, mid = _r(e, 17, log=log), _r(e, 55, log=log)
    assert young["privileged_radius"] > mid["privileged_radius"]
    assert not [x for x in log if x["mechanism"] == "library_event_radius.actor_age_profile"]
    cap = D.prevalence_radius(young["stage"], e["prevalence"]["share_engaged"] / governed("rarity.privilege.max_rarity_factor_up"))
    assert young["privileged_radius"] <= cap + 1e-9





def test_composite_carries_privileged_depth_when_actor_stated_pure_stays_default():
    e = _etype()
    base = D.composite_event_depth(library_entry=e)
    res = D.composite_event_depth(library_entry=e, actor={"age": 13})
    assert res["depth"] == base["depth"] and "privileged_depth" not in base
    assert res["privileged_depth"] == res["depth"]  # unsourced age: no factor


def test_unsourced_age_is_recorded_loudly_as_no_age_factor():
    e, log = _etype(), []
    _r(e, 13, log=log)
    rec = [x for x in log if x["mechanism"] == "library_event_radius.actor_age_profile"]
    assert len(rec) == 1 and rec[0]["step"] == e["task_id"] and rec[0]["substitute"] == "no age factor" and rec[0]["reason"]


def _programming(share_exp, share_cohort=None):
    e = _etype(task_id="et.test.programming")
    e["prevalence"]["share_by_prior_experience"] = {"source": "test survey", "points": share_exp}
    if share_cohort:
        e["prevalence"]["share_by_birth_cohort"] = {"source": "test census", "points": share_cohort}
    return e


def test_first_acquisition_at_45_is_at_least_as_rare_as_13_with_eight_years_of_practice():
    e = _programming([[0, 0.02], [8, 0.5]], [[1950, 0.05], [2013, 0.6]])
    old = _r(e, 45, {"prior_experience_years": 0, "birth_year": 1981})
    young = _r(e, 13, {"prior_experience_years": 8, "birth_year": 2013})
    assert old["radius"] == young["radius"]
    assert old["privileged_radius"] >= young["privileged_radius"]
    assert old["privileged_radius"] > old["radius"] >= young["privileged_radius"]  # rarer than pure; the practised teen is not
    assert old["privilege"]["basis"] == "actor"


def test_sourced_experience_rate_is_capped_and_unsourced_experience_is_listed():
    e = _programming([[0, 0.0001], [8, 0.5]])
    cap = D.prevalence_radius("adult", 0.2 / governed("rarity.privilege.max_rarity_factor_up"))
    assert _r(e, 45, {"prior_experience_years": 0})["privileged_radius"] <= cap + 1e-9
    plain = _r(_etype(), 45, {"prior_experience_years": 0})
    assert plain["privileged_radius"] == plain["radius"] and "prior_experience_years:0" in plain["privilege"]["unsourced"]
