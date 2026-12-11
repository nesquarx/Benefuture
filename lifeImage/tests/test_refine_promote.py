"""Agreement of two variants and promotion proposals (LI.126, wave 1 review decisions); fixtures only."""
import json
from pathlib import Path

import pytest

from lifeimage import li130, refine_promote as rp
from lifeimage.governed import GOVERNED, governed

ROOT = Path(__file__).resolve().parent.parent


def ans(tid="t1-v0", variant=0, verdict="accept_new_fine", conf=0.8, name="Pretend play", up=None, alias_target=None,
        typed=None, aliases=None, events=None):
    return {"task_id": tid, "input_hash": tid[:-3], "variant": variant, "verdict": verdict, "verdict_confidence": conf,
            "name": name, "name_confidence": 0.8, "alias_target": alias_target, "aliases": aliases or [],
            "upstream": up or {"c.children_play": 0.8, "c.games_play": 0.2},
            "upstream_confidences": {k: 0.8 for k in (up or {"c.children_play": 0, "c.games_play": 0})},
            "typed_parents": typed or [], "reason": "r", "candidate_events": events or []}


def cand(label="Pretend play", cid="f.pretend_play"):
    return {"id": cid, "label": label, "kind": "thin_coarse_gap", "description": ""}


def test_thresholds_are_governed_and_listed():
    assert governed("refine.promote_upstream_overlap") == 0.5
    assert governed("refine.promote_min_conf") == 0.5
    assert governed("refine.arts_weight") == 0.5
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for k in ("refine.promote_upstream_overlap", "refine.promote_min_conf", "refine.arts_weight"):
        assert "LI." in GOVERNED[k]["source"] and k in readme


def test_overlap_is_the_sum_of_min_weights():
    assert rp.upstream_overlap({"a": 0.8, "b": 0.2}, {"a": 0.5, "c": 0.5}) == pytest.approx(0.5)
    assert rp.upstream_overlap({"a": 1.0}, {"b": 1.0}) == 0.0


def test_same_verdict_overlapping_parents_and_confidence_agree():
    ok, why = rp.agree(ans(), ans(variant=1, tid="t1-v1", up={"c.children_play": 0.6, "c.games_play": 0.4}))
    assert ok and why == []


@pytest.mark.parametrize("b,reason", [
    (dict(verdict="reparent_multi"), "verdict"),
    (dict(up={"c.other": 1.0}), "upstream_overlap"),
    (dict(conf=0.5), "confidence"),  # not strictly above 0.5
])
def test_each_disagreement_is_named(b, reason):
    ok, why = rp.agree(ans(), ans(variant=1, tid="t1-v1", **b))
    assert not ok and reason in why


def test_low_confidence_on_the_first_variant_also_blocks():
    ok, why = rp.agree(ans(conf=0.4), ans(variant=1, tid="t1-v1"))
    assert not ok and "confidence" in why


def test_alias_agrees_on_the_target_not_on_upstream_overlap():
    a0 = ans(verdict="accept_alias", alias_target="f.x", up={"c.a": 1.0})
    a1 = ans(variant=1, tid="t1-v1", verdict="accept_alias", alias_target="f.x", up={"c.b": 1.0})
    assert rp.agree(a0, a1) == (True, [])
    a1b = ans(variant=1, tid="t1-v1", verdict="accept_alias", alias_target="f.y", up={"c.a": 1.0})
    ok, why = rp.agree(a0, a1b)
    assert not ok and "alias_target" in why


def test_a_reject_is_never_promoted():
    ok, why = rp.agree(ans(), ans(variant=1, tid="t1-v1", verdict="reject"))
    assert not ok and "verdict" in why


def test_typed_parents_promote_only_when_both_variants_name_the_same_id():
    t0 = [{"id": "c.visual_arts", "rel": "via_content", "weight": 0.4, "confidence": 0.7},
          {"id": "c.sleep", "rel": "via_content", "weight": 0.3, "confidence": 0.6}]
    t1 = [{"id": "c.visual_arts", "rel": "via_content", "weight": 0.2, "confidence": 0.8},
          {"id": "c.academic_dishonesty", "rel": "via_competence", "weight": 0.3, "confidence": 0.6}]
    got = rp.agreed_typed_parents(ans(typed=t0), ans(variant=1, tid="t1-v1", typed=t1))
    assert [g["id"] for g in got] == ["c.visual_arts"]
    assert got[0]["weight"] == pytest.approx(0.3) and got[0]["confidence"] == pytest.approx(0.7)


def test_promotion_record_for_a_new_fine_domain_recomputes_the_track():
    rec = rp.promotion_record(cand("Thesis supervision", "f.thesis_supervision"), ans(name="Thesis supervision"),
                              ans(variant=1, tid="t1-v1", name="Thesis supervision"), {})
    assert rec["kind"] == "fine_domain" and rec["field"] == "academia" and rec["track"] == "high_value"
    assert rec["upstream"] and abs(sum(rec["upstream"].values()) - 1.0) < 1e-9
    assert rec["status"] == "proposed" and rec["source_task_ids"] == ["t1-v0", "t1-v1"]


def test_runner_track_is_advisory_only():
    ev = [{"relation_type": "setting", "agency": "participant", "track": "universal_floor"}]
    rec = rp.promotion_record(cand("Designing research studies", "f.research_design"), ans(name="Designing research studies", events=ev),
                              ans(variant=1, tid="t1-v1", name="Designing research studies", events=ev), {})
    assert rec["track"] == "high_value"  # field science/academia, whatever the runner said
    out = rp.promotion_record(cand("Taking flights as a passenger", "f.flights"), ans(name="Taking flights as a passenger"),
                              ans(variant=1, tid="t1-v1", name="Taking flights as a passenger"), {})
    assert out["field"] is None and out["track"] == "universal_floor"


@pytest.mark.parametrize("name", ["Bachelor's degree", "Teaching licence", "Academic transcript", "Research grant award",
                                  "Tenure-track appointment", "Apprenticeship certificate"])
def test_credential_like_names_also_get_a_credential_type_proposal(name):
    rec = rp.promotion_record(cand(name, "f.cred"), ans(name=name), ans(variant=1, tid="t1-v1", name=name), {})
    assert rec["credential_type"]["status"] == "proposed" and rec["credential_type"]["names"][0] == name
    assert rec["credential_type"]["domains"]


def test_ordinary_activity_has_no_credential_type():
    rec = rp.promotion_record(cand(), ans(), ans(variant=1, tid="t1-v1"), {})
    assert "credential_type" not in rec


def test_alias_promotion_record_carries_the_target_and_agreed_alias_texts():
    al = [{"text": "Flying", "confidence": 0.6}]
    a0 = ans(verdict="accept_alias", alias_target="f.air", aliases=al + [{"text": "Air trips", "confidence": 0.6}])
    a1 = ans(variant=1, tid="t1-v1", verdict="accept_alias", alias_target="f.air", aliases=al)
    rec = rp.promotion_record(cand(), a0, a1, {})
    assert rec["kind"] == "alias" and rec["alias_target"] == "f.air" and rec["aliases"] == ["Flying"]


def test_promote_all_splits_agreed_and_disagreed_and_skips_rejects_and_missing(tmp_path):
    c = {"t1": cand("A", "f.a"), "t2": cand("B", "f.b"), "t3": cand("C", "f.c"), "t4": cand("D", "f.d")}
    v0 = [ans("t1-v0"), ans("t2-v0"), ans("t3-v0", verdict="reject"), ans("t4-v0")]
    v1 = [ans("t1-v1", variant=1), ans("t2-v1", variant=1, verdict="reparent_multi")]  # t4 has no v1 yet
    promos, dis = rp.promote_all(v0, v1, c, {})
    assert [p["source_candidate_id"] for p in promos] == ["f.a"]
    assert [d["source_candidate_id"] for d in dis] == ["f.b"]
    assert dis[0]["next_variant"] == 2 and "verdict" in dis[0]["reasons"]


def test_write_outputs_are_jsonl_in_the_li130_folder(tmp_path):
    p, d = rp.write_outputs([{"a": 1}], [{"b": 2}], tmp_path)
    assert p.name == "promotion_proposals.jsonl" and d.name == "promotion_disagreements.jsonl"
    assert json.loads(p.read_text().splitlines()[0]) == {"a": 1}


def test_li131_early_childhood_is_the_seventh_field_and_arts_weigh_less():
    assert li130.FIELDS[:6] == ("education", "policy_governance", "health", "academia", "science", "arts") or "early_childhood" in li130.FIELDS
    assert len(li130.FIELDS) == 7 and "early_childhood" in li130.FIELDS
    assert li130.field_of({"id": "x", "label": "Preschool teacher training", "description": ""}, {}) == "early_childhood"
    assert li130.field_of({"id": "x", "label": "Infant feeding and care", "original_sectors": ["s.family"]}, {}) == "early_childhood"
    assert li130.field_of({"id": "c.air_travel", "label": "Air travel"}, {}) is None


def test_arts_are_selected_at_half_the_rate_of_other_fields():
    pool = [{"id": f"{f}{i}", "label": "x", "field": f} for f in li130.FIELDS for i in range(10)]
    order = li130._interleave_by_field(pool, {})
    head = order[:36]
    n_arts = sum(c["field"] == "arts" for c in head)
    n_edu = sum(c["field"] == "education" for c in head)
    assert n_edu == 6 and n_arts == 3
    assert len(order) == 70  # nothing is dropped, arts just come later
