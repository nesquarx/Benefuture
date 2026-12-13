"""LI.139: rarity approximated from sourced anchors, never from a recalled number. Outcomes asserted: precedence, no foreign numbers, recomputation, honest confidence."""
import itertools
import json
import math
from pathlib import Path

import pytest

from lifeimage import bank_v4 as b
from lifeimage import candidate_rarity as cr
from lifeimage import event_rarity as er
from lifeimage import rarity_approx as ra
from lifeimage.governed import governed
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
BATCHES = ROOT / "data" / "batches"
GATE = governed("bank.gate.rarity")
ANCH = [{"id": "an.aaaa0001", "label": "adults who cook a meal at home", "share": 0.40},
        {"id": "an.aaaa0002", "label": "adults who bake bread at home", "share": 0.08},
        {"id": "an.aaaa0003", "label": "people who visit a museum in a year", "share": 0.20}]


def _task(variant=0, anchors=ANCH):
    item = {"id": "ev.1", "statement": "Mira baked a sourdough loaf for her family.", "domains": ["f.baking"], "anchors": anchors}
    lines = er.build_batch([item], variant=variant)
    return json.loads(lines[1])


def _ans(task, picks, verdict="approximated", **kw):
    a = {"task_id": task["task_id"], "task_type": er.TASK, "input_hash": task["input_hash"], "variant": task["variant"], "model": "haiku",
         "prompt_version": er.VERSION, "verdict": verdict, "reason": "closest class is home baking", "picks": picks}
    a.update(kw)
    return a


def _pick(aid="an.aaaa0002", rel="subset", f=0.5, lo=0.4, hi=0.6, reason="a loaf is one kind of baking"):
    return {"anchor": aid, "relation": rel, "factor": f, "low": lo, "high": hi, "reason": reason}


# ---- anchors -----------------------------------------------------------------------------------------------------
def test_the_anchor_pool_holds_every_sourced_rate_with_provenance_and_shows_runners_only_id_label_share():
    pool = ra.build_pool()
    assert len({a["id"] for a in pool}) == len(pool) >= 204
    kinds = {a["origin"] for a in pool}
    assert {"bank", "candidate"} <= kinds
    for a in pool:
        assert a["id"].startswith("an.") and a["label"] and 0 < a["share_pure"] <= 1 and a["population"] and a["provenance"]
        assert set(ra.runner_view(a)) == {"id", "label", "share"}
    assert ra.build_pool() == pool  # deterministic


def test_nearest_anchors_are_deterministic_6_to_10_and_rank_domain_overlap_before_text():
    pool = ra.build_pool()
    a = next(x for x in pool if x["domains"])
    near = ra.nearest("Someone did something unrelated to a topic", a["domains"][:2], pool, k=8)
    assert len(near) == 8 and near == ra.nearest("Someone did something unrelated to a topic", a["domains"][:2], pool, k=8)
    ov = [len(set(x["domains"]) & set(a["domains"][:2])) / len(set(x["domains"]) | set(a["domains"][:2])) for x in near]
    assert ov == sorted(ov, reverse=True) and ov[0] > 0


def test_held_out_pool_drops_the_events_own_anchor_and_anything_sharing_its_table_cell():
    pool = ra.build_pool()
    t = pool[0]
    twin = dict(pool[1], source_name=t["source_name"], id="an.twin0001")  # same cell
    same_share = dict(pool[2], share_pure=t["share_pure"], id="an.twin0002")
    rest = ra.held_out_pool(pool + [twin, same_share], t)
    ids = {x["id"] for x in rest}
    assert t["id"] not in ids and "an.twin0001" not in ids and "an.twin0002" not in ids
    assert all(x["source_name"] != t["source_name"] and x["share_pure"] != t["share_pure"] for x in rest)


# ---- answers -----------------------------------------------------------------------------------------------------
def test_a_valid_answer_passes_and_variants_show_the_same_anchors_in_another_order():
    t0, t1 = _task(0), _task(1)
    assert t0["input_hash"] == t1["input_hash"] and {a["id"] for a in t0["input"]["anchors"]} == {a["id"] for a in t1["input"]["anchors"]}
    assert t0["input"]["anchors"] != t1["input"]["anchors"] or len(ANCH) < 3
    er.validate_answer(_ans(t0, [_pick()]), t0)
    er.validate_answer(_ans(t0, None, verdict="no_basis", reason="no anchor resembles it"), t0)


@pytest.mark.parametrize("bad", [
    {"picks": [_pick(aid="an.zzzz9999")]},                                        # an anchor not on the card
    {"picks": [_pick(reason="about 3% of adults do this")]},                       # a number of its own
    {"picks": [_pick(reason="see https://example.org/table")]},                    # a url
    {"picks": [_pick(reason="roughly one in ten per cent")]},                      # a statistic in words
    {"picks": [_pick(), _pick("an.aaaa0001", "sibling", 0.2, 0.1, 0.3), _pick("an.aaaa0003", "sibling", 0.2, 0.1, 0.3), _pick("an.aaaa0001", "superset", 2, 1.5, 3)]},  # more than 3
    {"picks": []},
    {"picks": [_pick(f=1.5, lo=1.2, hi=2.0)]},                                     # a subset cannot be larger than its anchor
    {"picks": [_pick(rel="superset", f=0.5, lo=0.4, hi=0.6)]},                     # a superset cannot be smaller
    {"picks": [_pick(f=0.5, lo=0.6, hi=0.4)]},                                     # band must bracket the factor
    {"picks": [_pick(f=0.5, lo=0.01, hi=0.6)]},                                    # band wider than the governed ratio
    {"picks": [_pick(), _pick()]},                                                 # the same anchor twice
    {"picks": [dict(_pick(), share=0.03)]},                                        # a rate key
    {"share_pure": 0.03},                                                          # a rate of its own
    {"url": "https://x.org"},
])
def test_an_answer_with_a_number_url_or_statistic_not_derived_from_an_anchor_is_rejected(bad):
    t = _task()
    a = _ans(t, [_pick()])
    a.update(bad)
    with pytest.raises(ValidationError):
        er.validate_answer(a, t)


def test_no_basis_carries_no_picks_and_an_approximated_answer_needs_them():
    t = _task()
    with pytest.raises(ValidationError):
        er.validate_answer(_ans(t, [_pick()], verdict="no_basis"), t)
    with pytest.raises(ValidationError):
        er.validate_answer(_ans(t, None), t)


# ---- the share, interval, confidence -----------------------------------------------------------------------------
def _est(picks_by_variant, anchors=ANCH, cal=ra.UNCALIBRATED):
    picks_by_variant = picks_by_variant * 2 if len(picks_by_variant) == 1 else picks_by_variant  # both variants must pick (rarity.approx.min_variants)
    ts = [_task(v, anchors) for v in range(len(picks_by_variant))]
    ans = [_ans(t, p) for t, p in zip(ts, picks_by_variant)]
    for t, a in zip(ts, ans):
        er.validate_answer(a, t)
    return ra.combine(ts, ans, calibration=cal)


def test_the_share_recomputes_from_the_anchors_and_factors_geometric_mean():
    r = _est([[_pick("an.aaaa0002", "subset", 0.5, 0.4, 0.6), _pick("an.aaaa0001", "sibling", 0.2, 0.1, 0.3)]])
    assert r["share_pure"] == pytest.approx(math.sqrt(0.08 * 0.5 * 0.40 * 0.2), rel=1e-5)
    r2 = _est([[_pick("an.aaaa0002", "subset", 0.5, 0.4, 0.6)], [_pick("an.aaaa0003", "sibling", 0.15, 0.1, 0.2)]])
    assert r2["share_pure"] == pytest.approx(math.sqrt(0.08 * 0.5 * 0.20 * 0.15), rel=1e-5)
    assert r2["interval"][0] < r2["share_pure"] < r2["interval"][1]


def test_the_interval_widens_with_the_bands_and_with_disagreement_between_anchors_and_variants():
    tight = _est([[_pick(f=0.5, lo=0.45, hi=0.55)], [_pick(f=0.5, lo=0.45, hi=0.55)]])
    loose = _est([[_pick(f=0.5, lo=0.2, hi=0.9)], [_pick(f=0.5, lo=0.2, hi=0.9)]])
    apart = _est([[_pick(f=0.5, lo=0.45, hi=0.55)], [_pick("an.aaaa0001", "sibling", 0.12, 0.1, 0.15)]])
    w = lambda r: math.log(r["interval"][1] / r["interval"][0])
    assert w(loose) > w(tight) and w(apart) > w(tight)


def test_a_subset_with_a_tight_band_beats_a_loose_sibling_and_spread_lowers_the_score():
    sub = _est([[_pick(f=0.5, lo=0.45, hi=0.55)]] * 2)
    sib = _est([[_pick("an.aaaa0001", "sibling", 0.3, 0.1, 0.9)]] * 2)
    apart = _est([[_pick(f=0.5, lo=0.45, hi=0.55)], [_pick("an.aaaa0001", "sibling", 0.12, 0.1, 0.15)]])
    assert sub["model_score"] > sib["model_score"] and sub["model_score"] > apart["model_score"]


def test_an_uncalibrated_mapping_never_yields_the_gate():
    cal = ra.UNCALIBRATED
    assert not cal["calibrated"]
    factors = [(0.99, 0.98, 1.0), (0.5, 0.45, 0.55), (0.2, 0.1, 0.4)]
    for (f, lo, hi), rel, aid in itertools.product(factors, ("subset", "sibling"), (a["id"] for a in ANCH)):
        r = _est([[_pick(aid, rel, f, lo, hi)]] * 2)
        assert r["confidence"] < GATE and r["calibration"] == cal["version"]
    assert max(ra.apply_calibration(s / 100, cal) for s in range(101)) < GATE


def test_calibration_needs_enough_held_out_data_and_then_uses_the_conservative_observed_coverage():
    few = ra.fit_calibration([(0.9, 1)] * 5)
    assert not few["calibrated"] and ra.apply_calibration(0.99, few) < GATE
    n = governed("rarity.approx.min_calibration_n")
    good = ra.fit_calibration([(0.9, 1)] * (n * 3))
    assert good["calibrated"] and ra.apply_calibration(0.9, good) >= GATE  # all hits over 3n cases: the lower bound clears the gate
    mixed = ra.fit_calibration([(0.9, i % 2) for i in range(n * 3)])
    assert ra.apply_calibration(0.9, mixed) < 0.6  # half the cases missed: the claim follows the coverage, not the model's own score
    mono = ra.fit_calibration([(s / 100, 1 if s > 50 else 0) for s in range(100)] * 2)
    vals = [ra.apply_calibration(s / 100, mono) for s in range(101)]
    assert vals == sorted(vals)


# ---- the notes line ----------------------------------------------------------------------------------------------
def test_the_notes_line_names_every_anchor_and_recomputes_to_the_stored_share():
    r = _est([[_pick("an.aaaa0002", "subset", 0.5, 0.4, 0.6), _pick("an.aaaa0001", "sibling", 0.2, 0.1, 0.3)], [_pick("an.aaaa0003", "sibling", 0.15, 0.1, 0.2)]])
    line = ra.notes_line(r)
    assert "\n" not in line
    for aid in ("an.aaaa0001", "an.aaaa0002", "an.aaaa0003"):
        assert aid in line
    assert "closest class is home baking" in line or "a loaf is one kind of baking" in line
    assert ra.recompute_share(line) == pytest.approx(r["share_pure"], rel=1e-5)
    assert ra.recompute_share(line.replace("x0.5", "x0.25")) != pytest.approx(r["share_pure"], rel=1e-3)  # it is the line that carries the derivation
    assert r["calibration"] in line and f"{r['confidence']:.2f}" in line


# ---- precedence and the bank tag ---------------------------------------------------------------------------------
def test_an_approximated_row_never_overrides_a_sourced_one_and_a_source_replaces_it():
    sourced = {"id": "e1", "rarity_tier": "sourced", "share_pure": 0.1}
    approx = {"id": "e1", "rarity_tier": "approximated", "share_pure": 0.9}
    assert ra.resolve(sourced, approx) is sourced and ra.resolve(approx, sourced) is sourced and ra.resolve(approx, None) is approx and ra.resolve(None, sourced) is sourced


def test_the_bank_row_carries_rarity_tier_and_an_approximated_tier_needs_an_approximation_source():
    r = _est([[_pick(f=0.5, lo=0.45, hi=0.55)]] * 2)
    pv = ra.to_prevalence(r)
    assert pv["source"]["kind"] == "approximation" and pv["source"]["name"] is None and pv["source"]["url"] is None
    from lifeimage import library as lb
    lb.validate_prevalence_v3({k: pv[k] for k in lb.PREVALENCE_V3_KEYS})
    rec = {"rarity_tier": "approximated", "prevalence": pv}
    b.validate_rarity_tier(rec)
    with pytest.raises(ValidationError):
        b.validate_rarity_tier({"rarity_tier": "sourced", "prevalence": pv})
    with pytest.raises(ValidationError):
        b.validate_rarity_tier({"rarity_tier": "approximated", "prevalence": dict(pv, source={"kind": "survey", "name": "x", "url": "https://x.org", "year": 2020, "region": "EU"})})
    with pytest.raises(ValidationError):
        b.validate_rarity_tier({"rarity_tier": "guessed", "prevalence": pv})
    for e in (json.loads(l) for l in (ROOT / "data/library/event_types_v4_events.jsonl").read_text().splitlines()):
        b.validate_rarity_tier(e)  # the existing 196 rows are sourced (tier absent reads as sourced)


def test_an_approximated_candidate_joins_a_stage_only_when_its_confidence_passes_the_gate_and_carries_the_tag():
    r = _est([[_pick(f=0.5, lo=0.45, hi=0.55)]] * 2)
    row = {"id": "ev.1", "statement": "x", "focus": "Mira", "domain_proposal": {"id": "f.baking"}, "track_proposal": None}
    low = cr.approximated_row(row, r)
    assert not cr.approx_ready(low)  # uncalibrated: below the gate
    high = cr.approximated_row(row, dict(r, confidence_x4=0.85))
    assert cr.approx_ready(high)
    ev = er.to_event(high)
    assert ev["notes"]["rarity_tier"] == "approximated" and ev["notes"]["prevalence"]["share_pure"] == r["share_pure"] and ev["notes"]["note"] == ra.notes_line(dict(r, confidence_x4=0.85))


# ---- calibration back-test ---------------------------------------------------------------------------------------
def test_the_pilot_selection_is_deterministic_has_ten_held_out_events_with_truth_kept_out_of_the_batches():
    items, truth = ra.pilot_items(10)
    assert len(items) == 10 == len(truth) and items == ra.pilot_items(10)[0]
    pool = ra.build_pool()
    for it in items:
        t = next(a for a in pool if a["id"] == truth[it["id"]]["anchor"])
        assert t["id"] not in {a["id"] for a in it["anchors"]} and 6 <= len(it["anchors"]) <= 10
        assert all(a["share"] != t["share_pure"] for a in it["anchors"])
        assert set(it) == {"id", "statement", "domains", "anchors"}


def test_the_calibration_report_gives_coverage_against_the_claimed_confidence():
    recs = [{"id": f"e{i}", "point": 0.1, "truth": t, "score": s, "claimed": c} for i, (t, s, c) in enumerate([(0.1, 0.9, 0.5), (0.15, 0.8, 0.5), (0.5, 0.7, 0.4), (0.03, 0.6, 0.4)])]
    rep = ra.coverage_report(recs)
    assert rep["n"] == 4 and rep["within_x2"] == 2 and rep["coverage"] == 0.5 and rep["mean_claimed"] == pytest.approx(0.45)
    assert rep["gap"] == pytest.approx(0.05) and all("hit" in r for r in rep["rows"])


# ---- batches -----------------------------------------------------------------------------------------------------
def _jl(p):
    return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]


def test_the_v1_kind_is_gone_and_the_v2_batches_exist_with_both_variants():
    assert not list(BATCHES.glob("candidate_event_rarity.v1*")) and not (ROOT / "prompts/candidate_event_rarity.v1.md").exists()
    assert (ROOT / "prompts/candidate_event_rarity.v2.md").exists()
    for v in ("pilot10", "pilot10v1"):
        lines = _jl(BATCHES / f"candidate_event_rarity.v2.{v}.jsonl")
        assert lines[0]["task_type"] == er.TASK and lines[0]["prompt_version"] == 2 and len(lines) == 11
    man = json.loads((BATCHES / "candidate_rarity_v2.manifest.json").read_text())
    assert man["cand7"]["held"] is True and man["pilot"]["held"] is False and man["cand7"]["n"] == 95
    parts = [f for f in man["cand7"]["batches"]]
    assert len(parts) == 8
    ids0 = set()
    for f in parts:
        ls = _jl(BATCHES / f)
        assert len(ls) - 1 <= 25
        for t in ls[1:]:
            assert set(t["input"]) == {"event_id", "statement", "domains", "anchors"} and 6 <= len(t["input"]["anchors"]) <= 10
            assert all(set(a) == {"id", "label", "share"} for a in t["input"]["anchors"])
            assert t["variant"] == (1 if "v1" in f else 0)
            ids0.add(t["input"]["event_id"])
    assert len(ids0) == 95


# ---- the calibration tool, end to end on synthetic answers, and the bank row ---------------------------------------
def test_the_calibration_tool_reports_coverage_and_refuses_to_calibrate_on_a_pilot_this_small(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("rarity_calibration", ROOT / "tools" / "rarity_calibration.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    items, truth = ra.pilot_items(10)
    files = []
    for v in (0, 1):
        lines = er.build_batch(items, variant=v)
        bp = tmp_path / f"b{v}.jsonl"
        bp.write_text("\n".join(lines) + "\n")
        ap = tmp_path / f"b{v}.answers.jsonl"
        out = []
        for l in lines[1:]:
            t = json.loads(l)
            first = t["input"]["anchors"][0]["id"] if v == 0 else sorted(a["id"] for a in t["input"]["anchors"])[0]
            out.append(json.dumps(_ans(t, [_pick(first, "sibling", 1.0, 0.5, 2.0, "a comparable class of the same kind")])))
        ap.write_text("\n".join(out) + "\n")
        files.append((bp, ap))
    rep = tool.report([f[0] for f in files], [f[1] for f in files], truth, fit=True, out=tmp_path / "cal.json")
    assert rep["n"] + len(rep["abstained"]) == 10 and 0 <= rep["coverage"] <= 1 and rep["mean_claimed"] < GATE
    assert rep["calibration"]["written"] is None and not (tmp_path / "cal.json").exists() and "stays" in rep["calibration"]["note"]


def test_the_final_match_carries_the_tier_and_the_notes_line_into_the_bank_row_and_the_gate_still_decides():
    from lifeimage import final_match as fm
    r = _est([[_pick(f=0.5, lo=0.45, hi=0.55)]] * 2)
    row = cr.approximated_row({"id": "ev.1", "statement": "Mira baked a sourdough loaf for her family.", "focus": "Mira", "domain_proposal": {"id": "f.baking"}, "track_proposal": None}, dict(r, confidence_x4=0.85))
    src = fm.source_from_event(er.to_event(row))
    assert fm.notes_texts(src)[0] == ra.notes_line(dict(r, confidence_x4=0.85))
    assert fm.denominator_check(src) == ("ok", "")
    rec = b.validate_rarity_tier({"rarity_tier": "approximated", "prevalence": row["rarity_notes"]["prevalence"]})
    assert rec == "approximated"


_B = []


def _builder():
    from lifeimage import final_match as fm
    if not _B:
        _B.append(fm.Builder())  # the shortlist index is slow to load: once per module
    return _B[0]


@pytest.mark.parametrize("conf,admitted", [(0.85, True), (0.6, False)])
def test_an_approximated_event_is_admitted_with_its_tier_and_notes_line_only_at_the_gate(monkeypatch, conf, admitted):
    from lifeimage import final_match as fm
    import test_final_match as tfm
    monkeypatch.setattr(fm, "REQUIRE_DRAWABLE", False)
    r = _est([[_pick(f=0.5, lo=0.45, hi=0.55)]] * 2)
    r = dict(r, confidence_x4=conf)
    pv = ra.to_prevalence(r)
    ev = tfm.event()
    ev["notes"] = {"prevalence": pv, "note": ra.notes_line(r), "rarity_tier": "approximated", "level": 2}
    s = fm.source_from_event(ev)
    t = _builder().task(s, tfm.blind_for(ev))
    res = fm.ingest([s], {s["id"]: tfm.answer_for(t)})
    if admitted:
        rec = res.admitted[0]
        assert rec["rarity_tier"] == "approximated" and rec["rarity"]["share_pure"] == r["share_pure"] and rec["provenance"]["sources"][0]["kind"] == "approximation"
        line = ra.notes_line(r)
        assert rec["provenance"]["notes"].startswith(line) and ra.recompute_share(rec["provenance"]["notes"]) == pytest.approx(rec["rarity"]["share_pure"], rel=1e-5)
        fm.validate_record(rec)
    else:
        assert not res.admitted and any("bank.gate.rarity" in c["reason"] for c in res.candidates)


# ---- the 30-event back-test, bias, tolerances ---------------------------------------------------------------------
def test_the_backtest_selection_is_30_bank_events_disjoint_from_the_pilot_one_per_source_and_spread_over_shares():
    items, truth = ra.backtest_items(30)
    _, pilot_truth = ra.pilot_items(10)
    assert len(items) == 30 == len(truth) and items == ra.backtest_items(30)[0]
    assert not set(truth) & set(pilot_truth) and not {t["anchor"] for t in truth.values()} & {t["anchor"] for t in pilot_truth.values()}
    assert len({t["source"] for t in truth.values()}) >= 28  # one per source where possible
    shares = sorted(t["share"] for t in truth.values())
    assert shares[0] < 0.01 and shares[-1] > 0.3  # spread over the share range
    pool = ra.build_pool()
    for it in items:
        t = next(a for a in pool if a["id"] == truth[it["id"]]["anchor"])
        assert t["origin"] == "bank" and t["id"] not in {a["id"] for a in it["anchors"]} and 6 <= len(it["anchors"]) <= 10
        assert all(a["share"] != t["share_pure"] for a in it["anchors"])
        assert not any(x["source_name"] == t["source_name"] for x in pool if x["id"] in {a["id"] for a in it["anchors"]})


def test_the_backtest_batches_are_two_parts_of_15_per_variant_and_truth_free():
    man = json.loads((BATCHES / "candidate_rarity_v2.manifest.json").read_text())
    bt = man["bt30"]
    assert bt["n"] == 30 and bt["held"] is False and len(bt["batches"]) == 4 and (ROOT / bt["truth"]).exists()
    truth = json.loads((ROOT / bt["truth"]).read_text())
    seen = set()
    for f in bt["batches"]:
        ls = _jl(BATCHES / f)
        assert len(ls) - 1 == 15  # answers may exist once the back-test has run; the cards stay truth-free
        assert not any("truth" in json.dumps(t["input"]) or "share_true" in json.dumps(t["input"]) for t in ls[1:])
        for t in ls[1:]:  # an event's own anchor is never on its own card (it may serve another event)
            assert truth[t["input"]["event_id"]]["anchor"] not in {a["id"] for a in t["input"]["anchors"]}
        assert all(t["variant"] == (1 if "bt30v1" in f else 0) for t in ls[1:])
        seen |= {t["input"]["event_id"] for t in ls[1:]}
    assert seen == set(truth)


def _recs(ratios):
    return [{"id": f"e{i}", "point": r, "truth": 1.0, "score": 0.7, "claimed": 0.5} for i, r in enumerate(ratios)]


def test_the_report_gives_signed_bias_and_coverage_at_x2_x3_x4_with_wilson_intervals():
    rep = ra.coverage_report(_recs([0.3, 0.4, 0.45, 0.6, 1.0, 1.5, 2.5, 0.2]))
    assert rep["median_signed_log2_error"] < 0 and rep["median_abs_log2_error"] > 0  # underestimates: a negative bias
    cov = rep["coverage_by_tolerance"]
    assert set(cov) == {"2", "3", "4"} and cov["2"]["hits"] == 3 and cov["3"]["hits"] == 6 and cov["4"]["hits"] == 7
    for c in cov.values():
        assert c["lower"] <= c["coverage"] <= c["upper"] and 0 <= c["lower"] and c["upper"] <= 1
    assert cov["2"]["coverage"] <= cov["3"]["coverage"] <= cov["4"]["coverage"]


def test_fit_calibration_can_fit_the_claim_for_a_stated_tolerance_without_touching_any_gate():
    n = governed("rarity.approx.min_calibration_n")
    ratio_pairs = [(0.8, 3.0)] * (n * 3)  # always off by 3x: a miss at x2, a hit at x4
    at2 = ra.fit_calibration(ratio_pairs, tolerance=2)
    at4 = ra.fit_calibration(ratio_pairs, tolerance=4)
    assert at2["tolerance"] == 2 and at4["tolerance"] == 4
    assert ra.apply_calibration(0.8, at2) < 0.2 and ra.apply_calibration(0.8, at4) >= GATE
    assert ra.fit_calibration([(0.9, 1)] * (n * 3))["tolerance"] == 2  # the default and the (score, hit) form are unchanged
    assert governed("bank.gate.rarity") == 0.8
