"""LI.78 generation loop: stage builders, validator, guards, stopping rule (no model is run)."""
import json

import pytest

from lifeimage import generation_loop as gl, two_pass as tp
from lifeimage.governed import governed


@pytest.fixture(scope="module")
def dry():
    return gl.dry_run()


def test_dry_run_counts_match_the_gap_report_and_respect_the_caps(dry):
    g = json.loads(gl.GAPS.read_text(encoding="utf-8"))
    f = g["fields"]
    assert dry["under_min"]["coarse"] == len(f["unreached_with_fine"]) + len(f["thin_with_fine"])   # 26 unreached + 36 thin
    assert dry["under_min"]["fine"] == g["fine"]["unreached"]
    assert dry["round1_orders"] == min(governed("loop.round_domain_cap"), dry["under_min_total"])
    assert dry["round1_batches"] == -(-dry["round1_orders"] // governed("loop.domains_per_batch"))
    assert dry["round1_batches"] <= dry["round1_batches_uncapped"] and dry["round1_cut_by_cap"] == dry["under_min_total"] - dry["round1_orders"]


def test_batches_are_deterministic_small_and_cover_each_domain_once(dry):
    uni = gl.domain_universe()
    under, _ = gl.underserved(gl.counts_from_gaps(uni))
    orders, _ = gl.generation_orders(uni, under, 1)
    b1, b2 = gl.build_gen_batches(orders, 1), gl.build_gen_batches(orders, 1)
    assert b1 == b2
    ids = [d["id"] for lines in b1.values() for d in json.loads(lines[1])["input"]["domains"]]
    assert len(ids) == len(set(ids)) == len(orders)
    assert all(len(json.loads(lines[1])["input"]["domains"]) <= governed("loop.domains_per_batch") for lines in b1.values())
    assert json.loads(next(iter(b1.values()))[0])["prefix"].startswith("# Task: gen_events")


def _batch(n_domains=2):
    orders = [{"id": f"c.d{i}", "label": f"domain {i}", "description": "", "level": "coarse", "suggested_bands": ["minutes", "years"]} for i in range(n_domains)]
    return list(gl.build_gen_batches(orders, 1, per_batch=n_domains).values())[0]


def _answer(batch, statements_for):
    task = json.loads(batch[1])
    doms = [{"id": d["id"], "statements": statements_for(d["id"])} for d in task["input"]["domains"]]
    return [json.dumps({"task_id": task["task_id"], "answer": {"verdict": "statements", "domains": doms, "reason": "varied"}})]


def _good(i):
    bands = ("minutes", "years", "hours-day", "lifetime-generations")
    texts = [("A nurse in a district clinic vaccinated forty children during one busy morning", "A farmer in Kenya replanted a terraced slope over three seasons"),
             ("A carpenter fitted a staircase for a neighbour over a long weekend", "A teacher retired after thirty years of running a village school"),
             ("A student read the final page of a novel and closed the book", "A mathematician proved a long open conjecture that stood for decades"),
             ("A driver delayed a bus by two minutes to wait for a late passenger", "A weaver taught her granddaughter every pattern her family had kept")]
    return [{"text": texts[k][i % 2], "scale_band": bands[k % 4], "span_band": bands[(k + 1) % 4]} for k in range(4)]


def test_validator_accepts_a_good_answer_and_rejects_each_failure():
    batch = _batch()
    assert gl.validate_gen_answers(batch, _answer(batch, lambda d: _good(int(d[-1])))) == []
    cases = {
        "too few": lambda d: _good(int(d[-1]))[:2],
        "private": lambda d: [dict(s, text=s["text"] + " Dr. Smith helped") for s in _good(int(d[-1]))],
        "short": lambda d: [dict(s, text="Too short") for s in _good(int(d[-1]))],
        "band": lambda d: [dict(s, scale_band="huge") for s in _good(int(d[-1]))],
        "not varied": lambda d: [dict(s, scale_band="years") for s in _good(int(d[-1]))],
    }
    for name, f in cases.items():
        assert gl.validate_gen_answers(batch, _answer(batch, f)), name
    assert gl.validate_gen_answers(batch, [])   # no answer for the task


def test_validator_rejects_near_duplicates_with_existing_statements():
    batch = _batch(1)
    sts = _good(0)
    assert gl.validate_gen_answers(batch, _answer(batch, lambda d: sts), existing=[sts[0]["text"]])


def test_rows_follow_the_catalogue_schema_and_feed_the_frozen_blind_builder():
    batch = _batch()
    rows = gl.to_rows(batch, _answer(batch, lambda d: _good(int(d[-1]))), 101)
    assert len(rows) == 8 and all(r["id"].startswith("w101-") and r["source"] == "generated" and r["seed"]["db"] == "domain" for r in rows)
    assert {r["field_hints"][0] for r in rows} == {"c.d0", "c.d1"}
    b = tp.build_blind_batches(gl.blind_items(rows), prompt_version=7)
    assert b and all(len(v) > 1 for v in b.values())
    with pytest.raises(ValueError):
        gl.to_rows(batch, _answer(batch, lambda d: _good(0)[:1]), 101)


def test_drift_agreement_and_sample():
    ids = [f"w1-{i:04d}" for i in range(500)]
    s = gl.drift_sample(ids, 100)
    assert s == gl.drift_sample(list(reversed(ids)), 100) and len(set(s)) == 100
    assert gl.agreement({"a", "b"}, {"a", "b", "c"})[1] and not gl.agreement({"a"}, {"b"})[1]
    rep = gl.drift_report({"x": {"a"}, "y": {"a"}}, {"x": {"a"}, "y": {"z"}})
    assert rep == {"sampled": 2, "agree": 1, "share": 0.5}


def _m(r, rate, share, cov, statements=1000, new=None, drift=None):
    return {"round": r, "statements": statements, "new_domains": rate * statements if new is None else new, "new_domain_rate": rate, "share_at_min": share,
            "source_coverage": cov, "drift": drift}


def test_stop_decision_converges_only_when_quiet_saturated_and_full():
    busy = [_m(1, 0.5, 0.4, {"atus": 0.2}), _m(2, 0.2, 0.7, {"atus": 0.4})]
    assert gl.stop_decision(busy) == (False, [])
    done = busy + [_m(3, 0.01, 0.96, {"atus": 0.405}), _m(4, 0.005, 0.97, {"atus": 0.408})]
    stop, why = gl.stop_decision(done)
    assert stop and why[0].startswith("converged")
    still_gaining = busy + [_m(3, 0.01, 0.96, {"atus": 0.5}), _m(4, 0.005, 0.97, {"atus": 0.6})]
    assert gl.stop_decision(still_gaining)[0] is False   # quiet in new domains but the source is still being covered
    thin = busy + [_m(3, 0.01, 0.5, {"atus": 0.405}), _m(4, 0.005, 0.6, {"atus": 0.408})]
    assert gl.stop_decision(thin)[0] is False


def test_guards_halt_on_runaway_drift_and_round_limit():
    assert gl.stop_decision([_m(1, 0.9, 0.5, {}, statements=governed("loop.round_statement_cap") + 1)])[0]
    assert "runaway" in gl.stop_decision([_m(1, 0.9, 0.5, {}, new=governed("loop.round_domain_cap") + 1)])[1][0]
    drift = {"sampled": 100, "agree": 40, "share": 0.4}
    stop, why = gl.stop_decision([_m(1, 0.1, 0.5, {}, drift=drift)])
    assert stop and "drift" in why[0]
    assert gl.stop_decision([_m(i, 0.5, 0.5, {}) for i in range(governed("loop.max_rounds"))])[0]


def test_counts_from_resolved_are_distinct_statements_through_upstream():
    uni = {"coarse": {"c.a": {}}, "fine": {"f.x": {}}, "leaf": {}}
    resolved = {("i1", 0, "e1"): {"f.x"}, ("i1", 0, "e2"): {"f.x"}, ("i2", 0, "e1"): {"c.a"}}
    c = gl.counts_from_resolved(uni, resolved, {"f.x": ["c.a"]})
    assert c["fine"] == {"f.x": 1} and c["coarse"] == {"c.a": 2}   # two events of one statement count once


def test_leaf_parent_score_floor_filters_noisy_candidates_and_respects_zero_floor(tmp_path):
    """Acceptance & counterexample (LOOP.md Dry Run): low/missing parent_score leaves drop at the governed floor; floor 0.0 retains all."""
    (tmp_path / "coarse").mkdir()
    (tmp_path / "fine").mkdir()
    (tmp_path / "refinement").mkdir()
    (tmp_path / "coarse" / "seed_v3.jsonl").write_text(
        json.dumps({"id": "c.a", "label": "A", "description": "", "links": []}) + "\n", encoding="utf-8"
    )
    (tmp_path / "fine" / "fine_v1.jsonl").write_text("", encoding="utf-8")
    cands = [
        {"source": "leaf_candidate", "label": "High Signal", "parent": "c.a", "parent_score": 0.75, "item": "i1", "items": 2},
        {"source": "leaf_candidate", "label": "Noisy Low", "parent": "c.a", "parent_score": 0.15, "item": "i1", "items": 2},
        {"source": "leaf_candidate", "label": "Missing Score", "parent": None, "item": "i1", "items": 2},
    ]
    (tmp_path / "refinement" / "candidates_v1.jsonl").write_text(
        "\n".join(json.dumps(r) for r in cands) + "\n", encoding="utf-8"
    )
    uni_default = gl.domain_universe(tmp_path)
    assert set(uni_default["leaf"]) == {"leaf:high_signal"}
    uni_all = gl.domain_universe(tmp_path, min_parent_score=0.0)
    assert set(uni_all["leaf"]) == {"leaf:high_signal", "leaf:noisy_low", "leaf:missing_score"}
    uni_strict = gl.domain_universe(tmp_path, min_parent_score=0.8)
    assert uni_strict["leaf"] == {}


def test_dry_run_reports_leaf_parent_score_floor_and_filtered_count(dry):
    floor = governed("loop.leaf_parent_score_floor")
    assert dry["leaf_parent_score_floor"] == floor
    assert dry["leaf_filtered_out"] > 0
    unfiltered = gl.domain_universe(min_parent_score=0.0)["leaf"]
    assert dry["domains"]["leaf"] + dry["leaf_filtered_out"] == len(unfiltered)


# ---- round-1 targets on mapped coverage (task LI6) ----
def test_round1_targets_v2_are_sound_and_the_committed_batches_are_their_first_cap():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    path = root / "data" / "events" / "loop_targets_v2.json"
    uni, ids = gl.load_targets(path)
    t = json.loads(path.read_text(encoding="utf-8"))
    draft = {json.loads(l)["id"] for l in (root / "data" / "fine" / "fine_v2_expanded_draft.jsonl").read_text(encoding="utf-8").splitlines()}
    assert set(ids["fine"]) <= draft                               # a pruned or merged domain is never ordered
    assert set(t["pending"]) <= set(ids["fine"]) and len(t["pending"]) == 164   # every accepted expansion domain has no wave-1 event
    for lv in gl.LEVELS:
        assert set(ids[lv]) <= set(uni[lv])
    orders, cut = gl.generation_orders(uni, ids, 1)
    assert len(orders) == 1500 and cut == sum(len(v) for v in ids.values()) - 1500
    batches = gl.build_gen_batches(orders, 1)
    d = root / "data" / "answers" / "loop_round1" / "inputs"
    assert sorted(p.name for p in d.iterdir()) == sorted(batches)
    for name, lines in batches.items():
        assert (d / name).read_text(encoding="utf-8") == "\n".join(lines) + "\n"
