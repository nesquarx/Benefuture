"""LI.124 bank write: the lead's review of the first `final_match_ingest --stage stage1 --version 2 --write` found four defects. Outcome tests on the synthetic stage-1 v2 fixture
(`tests/fixtures/final_match_v2_stage1/`), run red first: no ids on admitted entries, a whole level lost for one failing domain, angle and colour False for a one-level entry, and
runners mangling copied notes values."""
import pytest

from lifeimage import bank_v4 as b
from lifeimage import final_match as fm
from lifeimage.validate import ValidationError
from test_final_match import GATES, _stage1_v2_fixture, answer_for, blind_for, builder, builder2, depth_event, event, pick, undrawable_ok, v2_answer  # noqa: F401


def _ingest():
    events, d = _stage1_v2_fixture()
    srcs, mains, checks = fm.load_stage("stage1", out_dir=d, events=events, version=2)
    return srcs, mains, checks, fm.ingest(srcs, mains, checks)


def test_admitted_entries_carry_the_events_id_and_a_stable_bank_id():
    """Red baseline: the 3 admitted stage-1 v2 entries had no `id` (None), so nothing could name them."""
    srcs, mains, checks, res = _ingest()
    assert res.admitted
    ids = {s["id"] for s in srcs}
    assert all(e.get("id") in ids for e in res.admitted), [e.get("id") for e in res.admitted]
    bank_ids = [e.get("bank_id") for e in res.admitted]
    assert all(isinstance(x, str) and x for x in bank_ids) and len(set(bank_ids)) == len(bank_ids)
    assert [e["bank_id"] for e in fm.ingest(srcs, mains, checks).admitted] == bank_ids  # stable across re-ingest
    for e in res.admitted:
        fm.validate_record(e)


def test_failing_domains_leave_alone_the_rest_stays_with_unassigned_weight():
    """Red baseline: one domain failing confirmation or the gate dropped its whole level (the charger lost all its fine domains, the newborn its coarse ones)."""
    srcs, mains, checks, res = _ingest()
    by = {e["id"]: e for e in res.admitted}
    charger = by["li119.r1.01"]
    fine = {d["id"]: d["weight"] for d in charger["domains"] if d["id"].startswith("f.")}
    assert fine == {"f.online_shopping": 0.7}, fine  # the original weight, never renormalised to 1
    assert charger["unassigned_weight"]["fine"] == pytest.approx(0.3) and "coarse" not in charger["unassigned_weight"]
    for e in res.admitted:
        un = e.get("unassigned_weight", {})
        for lv in ("coarse", "fine"):
            ds = [d for d in e["domains"] if d["id"].startswith("f.") == (lv == "fine")]
            assert sum(d["weight"] for d in ds) + un.get(lv, 0) == pytest.approx(1)
    assert any(c["id"] == "li119.r1.01" and c["field"] == "domains.fine" for c in res.candidates)  # the dropped domain is a candidate with its reason
    assert not any("not renormalised" in c["reason"] for c in res.candidates)


@pytest.mark.usefixtures("undrawable_ok")
def test_a_level_is_absent_only_when_no_domain_in_it_survives(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    co, fi = pick(t, "coarse", 2), pick(t, "fine", 2)
    a = answer_for(t, domains=[{"id": co[0], "channel": "doing", "weight": 0.6, "reason": "x", "confidence": 0.9}, {"id": co[1], "channel": "doing", "weight": 0.4, "reason": "y", "confidence": 0.3},
                               {"id": fi[0], "channel": "knowing", "weight": 0.5, "reason": "z", "confidence": 0.3}, {"id": fi[1], "channel": "knowing", "weight": 0.5, "reason": "w", "confidence": 0.3}])
    rec = fm.ingest([s], {s["id"]: a}).admitted[0]
    assert [d["id"] for d in rec["domains"]] == [co[0]] and rec["domains"][0]["weight"] == 0.6
    assert rec["unassigned_weight"]["coarse"] == pytest.approx(0.4) and rec["unassigned_weight"]["fine"] == pytest.approx(1)
    fm.validate_record(rec)


def test_angle_and_colour_need_one_domain_at_either_level_and_say_which_placed_it():
    """Red baseline: coarse-only and fine-only entries reported angle and colour False."""
    def d(i):
        return {"id": i, "channel": "doing", "weight": 1, "reason": "x"}
    for e, level in (({"domains": [d("c.retail_shopping")]}, "coarse"), ({"domains": [d("f.online_shopping")]}, "fine"), ({"domains": [d("c.retail_shopping"), d("f.online_shopping")]}, "fine")):
        m = b.map_ready(e)
        assert m["angle"] and m["colour"], level
        assert b.map_placed_by(e) == level
    assert b.map_ready({"domains": []})["angle"] is False and b.map_placed_by({"domains": []}) is None


def test_stage1_v2_admitted_entries_are_drawable_and_at_least_two_complete():
    """Predicted: the 3 first-write entries admitted, at least 2 map-complete. Every admitted entry reports angle, colour and radius, and depth wherever its notes carry sourced frequency and duration at the depth gate."""
    srcs, mains, checks, res = _ingest()
    notes = {s["id"]: s["notes"] for s in srcs}
    assert {"li119.r1.01", "li119.r1.02"} <= {e["id"] for e in res.admitted}  # keeping partial levels may admit more (r1.10)
    assert "li119.r1.09" not in {e["id"] for e in res.admitted}  # its role is below the relations gate: no relations, no bank entry
    assert any(c["id"] == "li119.r1.09" and c["reason"] == "relations: no role with an agency mix" for c in res.candidates)
    for e in res.admitted:
        m = b.map_ready(e)
        assert m["angle"] and m["colour"] and m["radius"], (e["id"], m)
        n = notes[e["id"]]
        sourced = all(isinstance(n.get(k), dict) and n[k].get("confidence", 0) >= GATES["depth"] for k in ("frequency", "duration")) and bool(n.get("duration_basis")) and bool(n["frequency"].get("basis"))
        assert m["depth"] is sourced, (e["id"], m)
    assert b.map_ready_counts(res.admitted)["complete"] >= 2
    rep = fm.report(srcs, mains, checks, res, base_counts=b.map_ready_counts([]))
    assert {x["id"] for x in rep["admitted_entries"]} == {e["id"] for e in res.admitted} and all("placed_by" in x and "map_ready" in x for x in rep["admitted_entries"])


def _named(a):
    """The answer as the v2 prompt now asks: the runner names the notes fields that apply (paths), never copies values."""
    out = dict(a)
    out["rarity"] = [f["from"] for f in a["rarity"].values()]
    for k in ("frequency", "duration"):
        if k in a:
            out[k] = k
    return out


def test_named_notes_fields_are_copied_with_value_and_confidence_by_ingest(builder2):
    """Red baseline: runners mangled copied values (typical_age {value, source} written as a bare number; frequency and duration dropped)."""
    ev = depth_event()
    s = fm.source_from_event(ev)
    t = builder2.task(s, blind_for(ev))
    a = v2_answer(t)
    a["rarity"] = ["prevalence.share_pure", "typical_age"]
    a["frequency"], a["duration"] = "frequency", "duration"
    fm.validate_final_match_answer(a, t)
    out, rej = fm.adopt_notes_confidence(s, a)
    assert not rej
    assert out["rarity"]["typical_age"] == {"from": "typical_age", "value": {"value": 40.0, "source": "synthetic survey by age"}, "confidence": 0.8}
    assert out["rarity"]["share_pure"]["value"] == 0.6 and out["frequency"]["value"] == {"per": "month", "typical": 2} and out["duration"]["value"] == {"value": 20, "unit": "minute"}
    rec = fm.ingest([s], {s["id"]: a}).admitted[0]
    assert rec["rarity"]["typical_age"] == {"value": 40.0, "source": "synthetic survey by age"} and rec["frequency"] == {"per": "month", "typical": 2} and rec["duration"] == {"value": 20, "unit": "minute"}
    with pytest.raises(ValidationError, match="notes"):
        fm.validate_final_match_answer(dict(a, rarity=["prevalence.nope"]), t)
    with pytest.raises(ValidationError, match="frequency"):
        fm.validate_final_match_answer(dict(a, frequency="duration"), t)


def test_name_form_equals_value_form_on_the_fixture_and_copy_errors_are_genuine():
    srcs, mains, checks, res = _ingest()
    res2 = fm.ingest(srcs, {k: _named(v) for k, v in mains.items()}, {k: _named(v) for k, v in checks.items()})
    assert [e["task_id"] for e in res2.admitted] == [e["task_id"] for e in res.admitted]
    assert [e["rarity"] for e in res2.admitted] == [e["rarity"] for e in res.admitted]
    assert not [x for x in res2.degraded if x["mechanism"] == "notes figure copy"]
    for x in res.degraded:
        if x["mechanism"] == "notes figure copy":
            assert "differs" in x["reason"] or "must equal" in x["reason"], x


def test_depth_comes_from_the_notes_when_they_source_it_even_if_the_runner_says_nothing(builder2):
    """Frequency and duration are single figures of the event's notes: with a named basis and a confidence at the gate they apply whether or not the runner mentions them (stage 1 runners dropped them)."""
    ev = depth_event()
    s = fm.source_from_event(ev)
    t = builder2.task(s, blind_for(ev))
    rec = fm.ingest([s], {s["id"]: v2_answer(t)}).admitted[0]
    assert rec["frequency"] == {"per": "month", "typical": 2} and rec["duration"] == {"value": 20, "unit": "minute"}
