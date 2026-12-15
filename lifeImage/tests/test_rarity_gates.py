"""LI.141 (rarity gates by tier, all-age normalisation) and LI.142 (rarity by derivation). Red tests assert outcomes: what is held or admitted, what the all-age share is, what a derivation may not do."""
import json
import math
import sys
from pathlib import Path

import pytest

from lifeimage import candidate_rarity as cr
from lifeimage import event_rarity as er
from lifeimage import final_match as fm
from lifeimage import rarity_approx as ra
from lifeimage.governed import governed
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
LI119_GROUP_IDS = ["li119.r1.01", "li119.r1.02", "li119.r1.10", "li119.r1.11", "li119.r2.06", "li119.r2.08", "li119.r2.10", "li119.r3.01", "li119.r3.03", "li119.r3.23", "li119.r3.26"]


def _rg():
    from lifeimage import rarity_gates as rg
    return rg


def _rd():
    from lifeimage import rarity_derive as rd
    return rd


_SF1 = []


def _sf1():
    if not _SF1:
        from final_match_report import stage_report
        _SF1.append(stage_report("sf1", "source_first", fm.Builder(version=3), 3))
    return _SF1[0]


# ---- (a) sourced confidence by the source's fit ------------------------------------------------------------------
def test_sf1_events_with_an_exact_class_source_are_no_longer_held_at_the_rarity_gate():
    _, _, _, res, rep = _sf1()
    held = [c for c in res.candidates if c["field"] == "rarity.share_pure" and "below the gate bank.gate.rarity" in c["reason"]]
    # today 252 of 329 are held (the conservative fit scores 0.62-0.78); by rule only proxies and the narrow-group cases remain
    assert len(held) <= 60, len(held)
    assert rep["gate_failure_rates"]["rarity"]["failing"] <= 60


def test_fit_rule_exact_other_population_and_proxy():
    rg = _rg()
    specs = {s["table"]: s for s in __import__("lifeimage.source_first", fromlist=["x"]).load_specs()}
    assert rg.fit_category(specs["educ_uoe_enrt03"])[0] == "exact" and rg.sourced_confidence("exact") == 0.9
    assert rg.fit_category(specs["hlth_ehis_ac1e"])[0] == "other" and rg.sourced_confidence("other") == 0.8
    assert rg.fit_category(specs["educ_uoe_lang01"])[0] == "proxy" and 0.6 <= rg.sourced_confidence("proxy") <= 0.7
    assert rg.fit_category(specs["pat_ep_ntec"])[0] == "proxy"


def test_a_fit_text_that_differs_from_the_reviewed_plan_cannot_raise_the_confidence_gaming_guard():
    rg = _rg()
    from lifeimage import source_first as sf
    spec = dict(next(s for s in sf.load_specs() if s["table"] == "educ_uoe_lang01"), fit="Students enrolled in this class, an exact count of persons.")
    cat, why = rg.fit_category(spec)
    assert cat is None and "plan" in why  # unknown: the caller falls back loudly to the current score


def test_unknown_fit_falls_back_to_the_current_score_with_a_degraded_entry():
    rg = _rg()
    ev = {"id": "x.1", "statement": "s", "focus": "f", "notes": {"prevalence": {"share_engaged": 0.3, "share_pure": 0.3, "basis": "a survey", "cohort": "adulthood", "confidence": 0.74,
                                                                              "source": {"kind": "survey", "name": "n", "url": "https://x.org", "year": 2020, "region": "EU"}}}, "intended_domains": []}
    src, deg = rg.apply_source_gates(fm.source_from_event(ev))
    assert src["notes"]["prevalence"]["confidence"] == 0.74
    assert deg and deg[0]["mechanism"] == "rarity fit category"


def test_the_ingest_applies_the_rule_to_source_first_events_and_logs_the_group_rates_loudly():
    _, _, _, res, _ = _sf1()
    kinds = {d["mechanism"] for d in res.degraded}
    assert "outside-group rate" in kinds  # LI.141(c): the outside counted zero until its approximation is run


# ---- (b) approximated tier, own gate on P(within x4) ---------------------------------------------------------
def test_the_approximated_gate_is_a_governed_x4_threshold():
    assert governed("bank.gate.rarity_approx") == 0.8
    assert "x4" in __import__("lifeimage.governed", fromlist=["GOVERNED"]).GOVERNED["bank.gate.rarity_approx"]["source"]


def _est():
    p = {"anchor": "an.aaaa0002", "relation": "subset", "factor": 0.5, "low": 0.45, "high": 0.55, "reason": "a loaf is a fraction", "variant": 0, "share": 0.08, "label": "bakers"}
    task = {"input": {"event_id": "ev.1", "anchors": [{"id": "an.aaaa0002", "share": 0.08, "label": "bakers"}]}, "variant": 0}
    ans = {"verdict": "approximated", "picks": [{k: p[k] for k in ("anchor", "relation", "factor", "low", "high", "reason")}]}
    t1 = dict(task, variant=1)
    return ra.combine([task, t1], [ans, ans])


def test_x4_claim_is_computed_and_exceeds_the_x2_claim():
    r = _est()
    assert r["confidence_x4"] >= r["confidence"] and r["model_score_x4"] > r["model_score"]


def test_an_approximated_event_with_x4_claim_084_is_admitted_and_one_below_the_gate_is_held():
    row = {"id": "ev.1", "statement": "x", "focus": "Mira", "domain_proposal": {"id": "f.baking"}, "track_proposal": None}
    r = _est()
    ok = cr.approximated_row(row, dict(r, confidence=0.6, confidence_x4=0.84))
    assert cr.approx_ready(ok)  # the x2 claim of 0.6 would be held at bank.gate.rarity; the tier's own claim reaches its gate
    assert 0.6 < governed("bank.gate.rarity")
    assert not cr.approx_ready(cr.approximated_row(row, dict(r, confidence=0.9, confidence_x4=0.79)))


def test_the_final_matcher_gates_an_approximated_row_on_its_x4_claim(monkeypatch):
    import test_final_match as tfm
    monkeypatch.setattr(fm, "REQUIRE_DRAWABLE", False)
    out = {}
    for conf in (0.84, 0.79):
        r = dict(_est(), confidence_x4=conf)
        pv = ra.to_prevalence(r)
        ev = tfm.event()
        ev["notes"] = {"prevalence": pv, "note": ra.notes_line(r), "rarity_tier": "approximated", "level": 2}
        s = fm.source_from_event(ev)
        b = fm.Builder()
        t = b.task(s, tfm.blind_for(ev))
        res = fm.ingest([s], {s["id"]: tfm.answer_for(t)})
        out[conf] = bool(res.admitted)
    assert out == {0.84: True, 0.79: False}


# ---- (c) all-age normalisation ---------------------------------------------------------------------------------
def test_an_adults_only_rate_normalises_to_the_all_age_value_with_the_outside_counted_zero_loudly():
    rg = _rg()
    n = rg.normalise_all_age(rate=0.6, group_share=0.75)
    assert n["share_pure"] == pytest.approx(0.45) and n["tier"] == "sourced" and n["fallback"] is True and "outside" in n["text"]


def test_an_approximated_outside_part_under_the_share_keeps_the_row_sourced_over_it_makes_it_approximated():
    rg = _rg()
    small = rg.normalise_all_age(rate=0.6, group_share=0.75, outside_whole_share=0.05)
    assert small["share_pure"] == pytest.approx(0.5) and small["approx_share"] == pytest.approx(0.1) and small["tier"] == "sourced"
    big = rg.normalise_all_age(rate=0.6, group_share=0.75, outside_whole_share=0.15)
    assert big["approx_share"] == pytest.approx(0.25) and big["tier"] == "approximated"
    assert governed("rarity.allage.max_approx_share") == 0.2


def test_a_reasoned_zero_is_allowed_where_the_event_cannot_occur_outside_the_group_and_needs_its_reason():
    rg = _rg()
    z = rg.normalise_all_age(rate=0.3, group_share=0.8, reasoned_zero="holding a licence needs the minimum age")
    assert z["share_pure"] == pytest.approx(0.24) and z["fallback"] is False and z["tier"] == "sourced"
    with pytest.raises(ValidationError):
        rg.normalise_all_age(rate=0.3, group_share=0.8, reasoned_zero="")


def test_a_narrow_group_with_the_outside_counted_zero_cannot_claim_x2():
    rg = _rg()
    assert rg.outside_zero_confidence(0.8, group_share=0.52) == 0.8
    assert rg.outside_zero_confidence(0.8, group_share=0.43) < governed("bank.gate.rarity")  # zero outside may be more than x2 below the all-age rate


def test_the_eleven_bank_entries_over_a_subgroup_denominator_are_normalised_to_all_age():
    evs = {e["id"]: e for e in fm.load_events(fm.EVENTS)}
    changed = []
    for i in LI119_GROUP_IDS:
        s, _ = _rg().apply_source_gates(fm.source_from_event(evs[i]))
        pv = s["notes"]["prevalence"]
        assert pv["share_pure"] < pv["share_engaged"] and pv["cohort"] == "all" and fm.converted_share(pv) == pv["share_pure"], i
        assert "all-age" in " ".join(fm.notes_texts(s)), i
        changed.append(i)
    assert len(changed) == 11
    bank = {json.loads(l)["id"] for l in (ROOT / "data/library/event_types_v4_events.jsonl").read_text().splitlines()}
    others = [e for i, e in evs.items() if i not in LI119_GROUP_IDS and i in bank]
    for e in others:  # nothing else in the bank changes: no other bank entry has a subgroup denominator
        pv = _rg().apply_source_gates(fm.source_from_event(e))[0]["notes"].get("prevalence") or {}
        assert pv.get("share_pure", pv.get("share_engaged")) == (e["notes"].get("prevalence") or {}).get("share_pure", (e["notes"].get("prevalence") or {}).get("share_engaged"))


def test_the_rebuilt_bank_carries_the_all_age_value_for_the_eleven():
    rows = {json.loads(l)["id"]: json.loads(l) for l in (ROOT / "data/library/event_types_v4_events.jsonl").read_text().splitlines()}
    sb = {json.loads(l)["id"]: json.loads(l) for l in (ROOT / "data/library/li130/source_first_events.jsonl").read_text().splitlines()}
    for i in LI119_GROUP_IDS:
        assert rows[i]["rarity"]["share_pure"] < rows[i]["prevalence"]["share_engaged"], i
    assert sb


# ---- LI.142 derivation ----------------------------------------------------------------------------------------------
REG = {"an.d0000001": {"id": "an.d0000001", "label": "doctoral graduates, all branches", "share_pure": 0.0005, "provenance": {"confidence": 0.8}},
       "an.d0000002": {"id": "an.d0000002", "label": "doctoral students in the branch", "share_pure": 0.00004, "provenance": {"confidence": 0.8}},
       "an.d0000003": {"id": "an.d0000003", "label": "doctoral students, all branches", "share_pure": 0.0008, "provenance": {"confidence": 0.8}}}


def _phd(**over):
    d = {"figures": [{"id": "f1", "ref": "an.d0000001"}, {"id": "f2", "ref": "an.d0000002"}, {"id": "f3", "ref": "an.d0000003"}],
         "assumptions": [{"id": "a1", "text": "the average completion rate holds for the branch", "factor": 1.0, "low": 0.7, "high": 1.4}],
         "ops": [{"op": "div", "args": ["f2", "f3"], "out": "v1"}, {"op": "mul", "args": ["f1", "v1"], "out": "v2"}, {"op": "mul", "args": ["v2", "a1"], "out": "v3"}], "result": "v3"}
    d.update(over)
    return d


def test_a_derivation_is_evaluated_by_code_total_doctorates_times_the_branch_share_of_students():
    rd = _rd()
    r = rd.evaluate(_phd(), REG)
    assert r["share_pure"] == pytest.approx(0.0005 * 0.00004 / 0.0008)
    assert r["method"] == "derivation" and 0 < r["confidence_x4"] <= governed("rarity.approx.max_confidence")
    line = rd.notes_line(r)
    assert "the average completion rate holds for the branch" in line and "an.d0000002" in line  # composition and every assumption in the notes
    assert rd.recompute_share(line) == pytest.approx(r["share_pure"], rel=1e-5)


def test_a_runner_supplied_result_or_arithmetic_is_rejected():
    rd = _rd()
    with pytest.raises(ValidationError):
        rd.validate_derivation(dict(_phd(), share=0.01), REG)
    with pytest.raises(ValidationError):
        rd.validate_derivation(_phd(ops=[{"op": "mul", "args": ["f1", "f2"], "out": "v1", "value": 0.5}], result="v1"), REG)


def test_every_figure_must_exist_in_the_registry_and_an_unsourced_one_is_refused():
    rd = _rd()
    bad = _phd(figures=[{"id": "f1", "ref": "an.zzzzzzzz"}, {"id": "f2", "ref": "an.d0000002"}, {"id": "f3", "ref": "an.d0000003"}])
    with pytest.raises(ValidationError):
        rd.validate_derivation(bad, REG)


def test_a_long_chain_is_refused_gaming_guard():
    rd = _rd()
    ops = [{"op": "mul", "args": ["f1", "a1"], "out": "v0"}] + [{"op": "mul", "args": [f"v{i}", "a1"], "out": f"v{i + 1}"} for i in range(governed("rarity.derive.max_ops") + 1)]
    with pytest.raises(ValidationError):
        rd.validate_derivation(_phd(ops=ops, result=ops[-1]["out"]), REG)


def test_an_assumption_that_silently_inflates_is_bounded_and_every_assumption_is_shown():
    rd = _rd()
    big = _phd(assumptions=[{"id": "a1", "text": "the branch completes far faster", "factor": 8.0, "low": 6.0, "high": 10.0}])
    with pytest.raises(ValidationError):
        rd.validate_derivation(big, REG)
    two = _phd(assumptions=[{"id": "a1", "text": "completion holds", "factor": 2.0, "low": 1.5, "high": 2.5}, {"id": "a2", "text": "the branch is as large", "factor": 2.0, "low": 1.5, "high": 2.5}],
               ops=[{"op": "mul", "args": ["f1", "a1"], "out": "v1"}, {"op": "mul", "args": ["v1", "a2"], "out": "v2"}], result="v2")
    with pytest.raises(ValidationError):
        rd.validate_derivation(two, REG)  # the product of the assumption factors is bounded
    unused = _phd(assumptions=[{"id": "a1", "text": "completion holds", "factor": 1.0, "low": 0.8, "high": 1.2}, {"id": "a9", "text": "a hidden one", "factor": 1.0, "low": 0.8, "high": 1.2}])
    with pytest.raises(ValidationError):
        rd.validate_derivation(unused, REG)  # an assumption not used in the chain would hide in the notes only


def test_more_assumptions_and_wider_bands_lower_the_claim():
    rd = _rd()
    tight = rd.evaluate(_phd(assumptions=[{"id": "a1", "text": "completion holds", "factor": 1.0, "low": 0.9, "high": 1.1}]), REG)
    wide = rd.evaluate(_phd(assumptions=[{"id": "a1", "text": "completion holds", "factor": 1.0, "low": 0.5, "high": 2.0}]), REG)
    assert tight["model_score_x4"] > wide["model_score_x4"]


def test_precedence_direct_source_over_derivation_over_similarity():
    s = {"id": "e", "rarity_tier": "sourced", "share_pure": 0.1}
    d = {"id": "e", "rarity_tier": "approximated", "method": "derivation", "share_pure": 0.2, "confidence": 0.7}
    a = {"id": "e", "rarity_tier": "approximated", "method": "similarity", "share_pure": 0.3, "confidence": 0.95}
    assert ra.resolve(s, d) is s and ra.resolve(d, a) is d and ra.resolve(a, d) is d and ra.resolve(a, s) is s


def test_the_v3_runner_prompt_lets_a_runner_propose_a_derivation_and_code_checks_it():
    assert (ROOT / "prompts/candidate_event_rarity.v3.md").exists()
    text = (ROOT / "prompts/candidate_event_rarity.v3.md").read_text()
    assert "derived" in text and "assumption" in text
    item = {"id": "ev.1", "statement": "A doctoral graduate in the branch.", "domains": ["f.baking"], "anchors": [{"id": k, "label": v["label"], "share": v["share_pure"]} for k, v in REG.items()]}
    lines = er.build_batch([item], prompt_version=3)
    task = json.loads(lines[1])
    ans = {"task_id": task["task_id"], "task_type": er.TASK, "input_hash": task["input_hash"], "variant": 0, "model": "haiku", "prompt_version": 3, "verdict": "derived",
           "reason": "graduates follow students in the branch", "picks": None, "derivation": _phd()}
    er.validate_answer(ans, task)
    bad = dict(ans, derivation=_phd(figures=[{"id": "f1", "ref": "an.nowhere1"}, {"id": "f2", "ref": "an.d0000002"}, {"id": "f3", "ref": "an.d0000003"}]))
    with pytest.raises(ValidationError):
        er.validate_answer(bad, task)
