"""LI.122 final matcher probes: the only step that reads rarity research notes creates bank v4 values, admitted only at or above the floor (LI.121), and proposes domains the map may grow by.

Outcome tests, run red on the baseline (a stub that matches nothing, accepts any answer, lists every domain with the intended ones first, and promotes any single proposal): the baseline leaves the bank with 0
map-complete entries, accepts an id outside the shortlist, reveals the generator's intent by position and promotes on one say-so. The generator's `intended_domains` are the generator's intent, not gold."""
import sys
import copy
import hashlib
import json

import pytest

from lifeimage import bank_v4 as b
from lifeimage import final_match as fm
from lifeimage.governed import GOVERNED, governed
from lifeimage.validate import ValidationError

V3 = b.load(b.V3)
GATES = b.gates()
SOURCED = [e for e in V3 if e["prevalence"]["confidence"] >= GATES["rarity"]]  # the v3 entries whose rarity input already clears the rarity gate (LI.124)


@pytest.fixture
def undrawable_ok(monkeypatch):
    """For tests of rules other than drawability: their synthetic events carry no frequency or duration, so the drawable-only admission is switched off."""
    monkeypatch.setattr(fm, "REQUIRE_DRAWABLE", False)


@pytest.fixture(scope="module")
def builder():
    return fm.Builder()


@pytest.fixture(scope="module")
def world():
    events = fm.load_events()
    blind = fm.load_blind()
    return events, blind


def event(i=0, **notes_over):
    ev = {"id": f"syn.{i}", "statement": "Mina compared offers online and bought a replacement phone charger.", "focus": "Mina",
          "notes": {"prevalence": {"share_engaged": 0.6, "basis": "synthetic survey of adults who ordered online", "cohort": "adulthood", "confidence": 0.8,
                                   "source": {"kind": "survey", "name": "Synthetic online ordering survey", "url": "https://example.org/s", "year": 2020, "region": "EU-27"},
                                   "share_pure": 0.6, "typical_age": {"value": 40.0, "source": "synthetic survey by age"}},
                    "typical_age": {"value": 40.0, "source": "synthetic survey by age"}, "sources": [], "level": 2, "note": "synthetic note on online ordering"},
          "intended_domains": [{"id": "c.retail_shopping", "channel": "doing", "reason": "buying goods"}]}
    ev["notes"].update(notes_over)
    return ev


def blind_for(ev):
    return {"events": [{"id": "e1", "text": ev["statement"], "mode": "occurred",
                        "layers": {"agency": "participant", "agency_mix": [{"agency": "participant", "weight": 1, "scope": "the purchase"}], "weight_basis": "production_share",
                                   "role": "buyer", "purpose": "buying a charger", "sub_skill": "comparing offers"},
                        "blind": {"form": [{"label": "online purchase", "weight": 0.6, "gloss": "buying on a website"}, {"label": "price comparison", "weight": 0.4, "gloss": "comparing"}],
                                  "content": [{"label": "phone charger", "weight": 1.0, "gloss": "an accessory"}], "outcome": [{"label": "bought", "weight": 1.0, "gloss": "done"}],
                                  "setting": [{"label": "web shop", "weight": 1.0, "gloss": "online"}], "competence": [{"label": "comparing offers", "weight": 1.0, "gloss": "x", "basis_hint": "shown"}]},
                        "relational": {"participants": [{"ref": "p1", "role": "buyer", "agency": "participant", "focus": True}], "action": "buys a charger",
                                       "outcome": {"text": "charger bought", "counterfactual": None}, "links": []}}]}


def pick(task, level, n=1):
    return [c["id"] for c in task["input"]["shortlist"] if c["level"] == level][:n]


def answer_for(task, conf=0.8, rarity_conf=0.8, **over):
    """A valid answer to `task`: first coarse and first fine shortlist domains, the first role as a single-agency mix, share_pure from the notes."""
    inp = task["input"]
    n = inp["notes"]
    path = "prevalence.share_pure" if "share_pure" in n.get("prevalence", {}) else "prevalence.share_engaged"
    val = n["prevalence"]["share_pure"] if "share_pure" in n["prevalence"] else n["prevalence"]["share_engaged"]
    a = {"task_id": "t", "task_type": "final_match", "input_hash": "h", "variant": 0, "model": "m", "prompt_version": 1, "verdict": "matched", "reason": "synthetic",
         "domains": [{"id": pick(task, "coarse")[0], "channel": "doing", "weight": 1, "reason": "the act", "confidence": conf},
                     {"id": pick(task, "fine")[0], "channel": "knowing", "weight": 1, "reason": "the skill", "confidence": conf}],
         "roles": [{"role": inp["roles"][0], "agency_mix": [{"agency": "participant", "weight": 1, "scope": "the purchase"}], "weight_basis": "production_share"}],
         "rarity": {"share_pure": {"from": path, "value": val, "confidence": rarity_conf}}, "confidence": conf, "new_domains": []}
    a.update(over)
    return a


# ---- baseline: the bank cannot be drawn ----
def test_current_bank_has_no_map_complete_entries():
    assert b.map_ready_counts(b.load(b.V4))["complete"] == 0


# ---- the outcome: admitted entries are map-complete ----
def test_admitted_entries_are_map_complete_and_validate(builder):
    old = [e for e in V3 if e["prevalence"]["confidence"] >= 0.5][:3]
    assert old and not SOURCED  # LI.124: no v3 entry reaches the rarity gate (0.8) as it stands: the old 0.5 entries do not pass
    raised = [dict(e, prevalence=dict(e["prevalence"], confidence=0.85, source=dict(e["prevalence"]["source"], kind="survey", name="Synthetic survey", url="https://example.org/s", year=2020, region="EU-27"))) for e in old]  # the same entries once re-sourced to the gate
    srcs = [fm.source_from_entry(b.migrate_v3(e)) for e in raised]
    before = b.map_ready_counts([b.migrate_v3(e) for e in raised])["complete"]
    assert before == 0
    mains = {}
    for s in srcs:
        t = builder.task(s)
        mains[s["id"]] = fm.validate_final_match_answer(answer_for(t), t)
    stale = [fm.source_from_entry(b.migrate_v3(e)) for e in old]
    assert fm.ingest(stale, {x["id"]: mains[y["id"]] for x, y in zip(stale, srcs)}).admitted == []
    res = fm.ingest(srcs, mains)
    assert [e["task_id"] for e in res.admitted] == [s["id"] for s in srcs]
    for e in res.admitted:
        b.validate_event_type_v4(e)
        assert all(b.map_ready(e).values()) and e["provenance"]["notes"]
        assert not e["roles"][0].get("migrated") and e["roles"][0]["agency_mix"][0]["agency"] == "participant"
    assert b.map_ready_counts(res.admitted)["complete"] == len(srcs)


@pytest.mark.usefixtures("undrawable_ok")
def test_event_born_records_validate_and_report_what_they_lack(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    res = fm.ingest([s], {s["id"]: answer_for(t)})
    assert len(res.admitted) == 1
    rec = res.admitted[0]
    fm.validate_record(rec)
    m = b.map_ready(rec)
    assert m["angle"] and m["colour"] and m["radius"] and not m["depth"]  # events carry no frequency or duration: said, not guessed
    assert any(d["mechanism"].startswith("depth") for d in res.degraded)


# ---- the floor ----
@pytest.mark.usefixtures("undrawable_ok")
def test_domain_gate_075_is_a_candidate_08_is_admitted_and_old_05_entries_no_longer_pass(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    assert GATES == {"domain": 0.8, "rarity": 0.8, "relations": 0.7, "depth": 0.7}
    for conf, ok in ((0.75, False), (0.8, True), (0.5, False)):
        res = fm.ingest([s], {s["id"]: answer_for(t, conf=conf)})
        assert bool(res.admitted) is ok, conf
        if not ok:
            assert any(c["field"] == "domains.coarse" and "bank.gate.domain" in c["reason"] for c in res.candidates)
            assert any(c["field"] == "entry" and "at least one domain" in c["reason"] for c in res.candidates)
    # a rarity figure's confidence is the notes' (LI.124), the runner's stated one is ignored: notes at 0.75 are no radius input and the entry is a candidate (a stated 0.99 does not lift it);
    # a source of confidence 0.5 caps the figure (an old 0.5 entry no longer passes)
    mid = event(2)
    mid["notes"]["prevalence"]["confidence"] = 0.75
    s3 = fm.source_from_event(mid)
    t3 = builder.task(s3, blind_for(mid))
    res = fm.ingest([s3], {s3["id"]: answer_for(t3, rarity_conf=0.99)})
    assert res.admitted == [] and any("bank.gate.rarity" in c["reason"] for c in res.candidates)
    assert fm.ingest([s], {s["id"]: answer_for(t, rarity_conf=0.1)}).admitted, "a stated 0.1 does not lower the notes' 0.8"
    low = event(1)
    low["notes"]["prevalence"]["confidence"] = 0.5
    s2 = fm.source_from_event(low)
    t2 = builder.task(s2, blind_for(low))
    res2 = fm.ingest([s2], {s2["id"]: answer_for(t2, conf=0.95, rarity_conf=0.95)})
    assert res2.admitted == [] and any("share_pure" in c["reason"] for c in res2.candidates)
    assert fm.ingest([s2], {s2["id"]: answer_for(t2, conf=0.95, rarity_conf=0.95)}, floor=0.5).admitted  # the deprecated single floor still stands in for all gates


def test_relation_and_depth_gates_hold_fields_back_as_candidates(builder2):
    ev = depth_event(0.7)  # the depth confidence is the notes' own
    s = fm.source_from_event(ev)
    t = builder2.task(s, blind_for(ev))
    freq = {"from": "frequency", "value": {"per": "month", "typical": 2}}
    a = v2_answer(t, frequency=freq)
    a["roles"][0]["confidence"] = 0.7
    res = fm.ingest([s], {s["id"]: a})
    assert res.admitted[0]["frequency"] == {"per": "month", "typical": 2} and res.admitted[0]["roles"]  # at their gates: admitted
    ev = depth_event(0.65)
    s = fm.source_from_event(ev)
    t = builder2.task(s, blind_for(ev))
    a = v2_answer(t, frequency=freq)
    a["roles"][0]["confidence"] = 0.65
    res = fm.ingest([s], {s["id"]: a})
    assert res.admitted == []  # the relations gate leaves no role, and an entry without relations is a candidate (frequency is gated the same way)
    assert [c["field"] for c in res.candidates if c["id"] == s["id"]].count("frequency") == 1
    assert [c["reason"] for c in res.candidates if c["id"] == s["id"] and c["field"] == "entry"] == ["relations: no role with an agency mix"]
    assert {c["field"] for c in res.candidates} >= {"frequency", f"roles.{t['input']['roles'][0]}"}


def test_gate_failure_rates_are_reported_per_gate(builder2):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder2.task(s, blind_for(ev))
    a = v2_answer(t)
    a["domains"][1]["confidence"] = 0.6
    r = fm.gate_failure_rates([s], {s["id"]: a})
    assert r["domain"]["fields"] == 2 and r["domain"]["failing"] == 1 and r["domain"]["share"] == 0.5 and r["rarity"]["failing"] == 0 and r["relations"]["fields"] == 1 and r["depth"]["share"] is None


@pytest.mark.usefixtures("undrawable_ok")
def test_below_gate_fields_become_candidates_not_renormalised(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    co = pick(t, "coarse", 2)
    a = answer_for(t, domains=[{"id": co[0], "channel": "doing", "weight": 0.6, "reason": "x", "confidence": 0.9},
                               {"id": co[1], "channel": "doing", "weight": 0.4, "reason": "y", "confidence": 0.3},
                               {"id": pick(t, "fine")[0], "channel": "knowing", "weight": 1, "reason": "z", "confidence": 0.9}])
    res = fm.ingest([s], {s["id"]: a})
    kept = {d["id"]: d["weight"] for d in res.admitted[0]["domains"]}
    assert kept == {co[0]: 0.6, pick(t, "fine")[0]: 1} and any(c["field"] == "domains.coarse" for c in res.candidates)  # the survivor keeps its weight 0.6 (never renormalised); the 0.4 is unassigned
    assert res.admitted[0]["unassigned_weight"] == {"coarse": pytest.approx(0.4)}
    a2 = answer_for(t, domains=[{"id": co[0], "channel": "doing", "weight": 1, "reason": "x", "confidence": 0.9}, {"id": pick(t, "fine", 2)[0], "channel": "knowing", "weight": 0.5, "reason": "y", "confidence": 0.9},
                                {"id": pick(t, "fine", 2)[1], "channel": "knowing", "weight": 0.5, "reason": "z", "confidence": 0.3}])
    res3 = fm.ingest([s], {s["id"]: a2})
    assert len(res3.admitted) == 1 and {d["id"]: d["weight"] for d in res3.admitted[0]["domains"]} == {co[0]: 1, pick(t, "fine", 2)[0]: 0.5}  # the fine survivor keeps 0.5, never renormalised
    assert res3.admitted[0]["unassigned_weight"] == {"fine": pytest.approx(0.5)}
    assert any(c["field"] == "domains.fine" for c in res3.candidates) and b.map_ready(res3.admitted[0]) == {"angle": True, "colour": True, "radius": True, "depth": False}
    lowev = event(3)
    lowev["notes"]["prevalence"]["confidence"] = 0.2
    sl = fm.source_from_event(lowev)
    tl = builder.task(sl, blind_for(lowev))
    res2 = fm.ingest([sl], {sl["id"]: answer_for(tl)})
    assert res2.admitted == [] and any("share_pure" in c["reason"] for c in res2.candidates)


@pytest.mark.usefixtures("undrawable_ok")
def test_check_variant_disagreement_demotes_unconfirmed_domains(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    co = pick(t, "coarse", 3)
    main = answer_for(t, domains=[{"id": co[0], "channel": "doing", "weight": 1, "reason": "x", "confidence": 0.9},
                                  {"id": pick(t, "fine")[0], "channel": "knowing", "weight": 1, "reason": "z", "confidence": 0.9}])
    chk = answer_for(t, domains=[{"id": co[2], "channel": "doing", "weight": 1, "reason": "x", "confidence": 0.9},
                                 {"id": pick(t, "fine")[0], "channel": "knowing", "weight": 1, "reason": "z", "confidence": 0.9}])
    res = fm.ingest([s], {s["id"]: main}, {s["id"]: chk})
    assert [d["id"] for d in res.admitted[0]["domains"]] == [pick(t, "fine")[0]] and any("check variant" in c["reason"] for c in res.candidates)  # the coarse domain the check did not give is unconfirmed: no angle left
    chk2 = answer_for(t, domains=[main["domains"][0], {"id": pick(t, "fine", 2)[1], "channel": "knowing", "weight": 1, "reason": "z", "confidence": 0.9}])
    res2 = fm.ingest([s], {s["id"]: main}, {s["id"]: chk2})
    assert [d["id"] for d in res2.admitted[0]["domains"]] == [co[0]] and any(c["field"] == "domains.fine" for c in res2.candidates)
    assert fm.agreement(main, chk)["top_coarse_equal"] is False and fm.agreement(main, main)["top_coarse_equal"] is True


# ---- the validator ----
def test_id_outside_shortlist_is_rejected(builder):
    ev = event()
    t = builder.task(fm.source_from_event(ev), blind_for(ev))
    ids = {c["id"] for c in t["input"]["shortlist"]}
    outside = next(c["id"] for c in builder.cards if c["id"] not in ids and c["id"].startswith("c."))
    a = answer_for(t)
    a["domains"][0]["id"] = outside
    with pytest.raises(ValidationError, match="shortlist"):
        fm.validate_final_match_answer(a, t)


@pytest.mark.parametrize("mutate,msg", [
    (lambda a: a["domains"][0].update(weight=0.7), "sum to 1"),
    (lambda a: a.update(confidence=1.2), "confidence"),
    (lambda a: a["domains"][0].update(confidence=-0.1), "confidence"),
    (lambda a: a["domains"][0].update(channel="seeing"), "channel"),
    (lambda a: a["roles"][0].update(role="stranger"), "role"),
    (lambda a: a["roles"][0]["agency_mix"][0].update(weight=0.5), "sum to 1"),
    (lambda a: a["roles"][0].update(weight_basis="guess"), "weight_basis"),
    (lambda a: a["domains"].append(copy.deepcopy(a["domains"][0])), "repeat"),
])
def test_validator_rejects_malformed_answers(builder, mutate, msg):
    ev = event()
    t = builder.task(fm.source_from_event(ev), blind_for(ev))
    a = answer_for(t)
    mutate(a)
    with pytest.raises(ValidationError, match=msg):
        fm.validate_final_match_answer(a, t)


def test_rarity_only_where_the_notes_source_it(builder):
    ev = event()
    t = builder.task(fm.source_from_event(ev), blind_for(ev))
    fm.validate_final_match_answer(answer_for(t), t)
    a = answer_for(t)
    a["rarity"]["share_pure"]["value"] = 0.25  # a figure the notes do not carry
    with pytest.raises(ValidationError, match="notes"):
        fm.validate_final_match_answer(a, t)
    a = answer_for(t)
    a["rarity"]["share_by_birth_cohort"] = {"from": "prevalence.share_by_birth_cohort", "value": {"source": "x", "points": [[1990, 0.5], [2000, 0.6]]}, "confidence": 0.7}  # no such path in the notes
    with pytest.raises(ValidationError, match="notes"):
        fm.validate_final_match_answer(a, t)
    a = answer_for(t)
    a["rarity"]["share_pure"]["confidence"] = 1.5
    with pytest.raises(ValidationError, match="confidence"):
        fm.validate_final_match_answer(a, t)
    a = answer_for(t)
    a["rarity"]["context_rates"] = {"from": "prevalence.share_pure", "value": 0.6, "confidence": 0.8}  # not a rarity field the matcher fills
    with pytest.raises(ValidationError, match="rarity"):
        fm.validate_final_match_answer(a, t)


def test_runner_batch_validates_through_validate_answers(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    lines = fm.batch_lines([t])
    good = answer_for(t)
    for k in ("task_id", "task_type", "input_hash", "variant", "prompt_version"):
        good[k] = t[k]
    good["model"] = json.loads(lines[0])["model"]
    from lifeimage.validate import validate_answers
    assert validate_answers(lines, [json.dumps(good)]) == []
    bad = copy.deepcopy(good)
    bad["domains"][0]["id"] = "c.not_on_the_list"
    assert any("shortlist" in e for e in validate_answers(lines, [json.dumps(bad)]))


# ---- isolation and the shortlist ----
def test_notes_never_reach_the_blind_or_det_extract_input(builder):
    ev = event()
    s = fm.source_from_event(ev)
    assert set(fm.blind_event(s)) == {"id", "text", "focus"}
    seen = []
    real = builder.ex.extract
    builder.ex.extract = lambda text, top=5: (seen.append(text), real(text, top=top))[1]
    try:
        builder.shortlist(s, blind_for(ev))
    finally:
        builder.ex.extract = real
    assert seen and all("synthetic note" not in x and "Synthetic online" not in x for x in seen)
    probe = b.assert_notes_absent(fm.blind_event(s), {"provenance": {"notes": ev["notes"]["note"]}})  # blind input carries no notes
    assert probe
    with pytest.raises(ValidationError):
        b.assert_notes_absent({"input": ev["notes"]["note"]}, {"provenance": {"notes": ev["notes"]["note"]}})  # the guard bites
    t = builder.task(s, blind_for(ev))
    assert ev["notes"]["note"] in json.dumps(t)  # only the final-match task carries them


def test_shortlist_does_not_reveal_which_ids_are_intended(world, builder):
    events, blind = world
    for ev in events[:12]:
        s = fm.source_from_event(ev)
        t = builder.task(s, blind[ev["id"]])
        text = json.dumps(t)
        assert "intended_domains" not in text and '"intended"' not in text
        assert all(d["reason"] not in text for d in ev["intended_domains"])  # the generator's own wording of its intent never rides along
        sl = t["input"]["shortlist"]
        assert {d["id"] for d in ev["intended_domains"]} <= {c["id"] for c in sl}  # recall: the agreement measure is defined
        for lv in ("coarse", "fine"):
            assert len([c for c in sl if c["level"] == lv]) <= governed("finalmatch.shortlist_k")
        assert all(set(c) == set(sl[0]) for c in sl)  # entries are alike: no via, score or mark
        order = [c["id"] for c in sl]
        h = lambda i: hashlib.sha256(f"{ev['id']}:0:{i}".encode()).hexdigest()
        assert order == sorted(order, key=h), "order is a hash of the event and the id alone, never of the source of the id"
    ev = events[0]
    s = fm.source_from_event(ev)
    other = dict(s, intended_domains=[])
    a = [c["id"] for c in builder.task(s, blind[ev["id"]])["input"]["shortlist"]]
    c = [c["id"] for c in builder.task(other, blind[ev["id"]])["input"]["shortlist"]]
    assert len(a) == len(c)  # padded with statement-similar domains: the size does not tell
    assert [i for i in a if i in c] == [i for i in c if i in a]  # the shared ids keep their relative order


def test_variants_reorder_the_shortlist_and_share_the_input_hash(world, builder):
    events, blind = world
    ev = events[3]
    s = fm.source_from_event(ev)
    t0, t1 = builder.task(s, blind[ev["id"]], 0), builder.task(s, blind[ev["id"]], 1)
    assert t0["input_hash"] == t1["input_hash"] and t0["variant"] == 0 and t1["variant"] == 1
    assert sorted(c["id"] for c in t0["input"]["shortlist"]) == sorted(c["id"] for c in t1["input"]["shortlist"])
    assert [c["id"] for c in t0["input"]["shortlist"]] != [c["id"] for c in t1["input"]["shortlist"]]


# ---- proposals ----
def new(label, parent="c.retail_shopping"):
    return {"label": label, "parent_id": parent, "gloss": "a kind of activity no listed domain names", "evidence": "the statement names it"}


def test_new_domains_are_capped_per_answer(builder):
    ev = event()
    t = builder.task(fm.source_from_event(ev), blind_for(ev))
    n = governed("finalmatch.max_new_domains")
    ok = answer_for(t, new_domains=[new(f"gadget swapping {i}") for i in range(n)])
    fm.validate_final_match_answer(ok, t)
    with pytest.raises(ValidationError, match="new_domains"):
        fm.validate_final_match_answer(answer_for(t, new_domains=[new(f"gadget swapping {i}") for i in range(n + 1)]), t)
    with pytest.raises(ValidationError, match="new_domains"):  # a proposal for a domain the shortlist already holds is not new
        fm.validate_final_match_answer(answer_for(t, new_domains=[new(t["input"]["shortlist"][0]["label"])]), t)


def rows(event_id, label_by_variant, parent="c.retail_shopping"):
    out = []
    for v, label in label_by_variant.items():
        out += fm.proposal_rows(event_id, v, {"new_domains": [new(label, parent)]})
    return out


def test_single_variant_proposal_is_not_promoted_but_an_agreeing_pair_is(builder):
    cards = builder.cards
    assert fm.promote(rows("e1", {0: "gadget swapping"}), cards) == []
    got = fm.promote(rows("e1", {0: "gadget swapping", 1: "swapping gadgets"}), cards)
    assert len(got) == 1 and got[0]["parent_id"] == "c.retail_shopping" and got[0]["events"] == ["e1"] and got[0]["variants"] == [0, 1]
    # disagreement: another label, another parent, or the same variant twice is no confirmation
    assert fm.promote(rows("e1", {0: "gadget swapping", 1: "vintage restoration"}), cards) == []
    other = rows("e1", {0: "gadget swapping"}) + rows("e1", {1: "gadget swapping"}, parent="c.video_gaming")
    assert fm.promote(other, cards) == []
    assert fm.promote(rows("e1", {0: "gadget swapping"}) + rows("e2", {1: "gadget swapping"}), cards) == []  # the check is per event
    same = rows("e1", {0: "gadget swapping"}) * 2
    assert fm.promote(same, cards) == []


def test_agreeing_proposal_for_an_existing_domain_is_not_promoted(builder):
    cards = builder.cards
    label = next(c["label"] for c in cards if c["id"] == "c.retail_shopping")
    assert fm.promote(rows("e1", {0: label, 1: label}), cards) == []  # domain_refine already matches it


def test_proposals_land_in_the_log_never_in_the_canonical_domain_files(tmp_path, builder):
    import lifeimage.final_match as m
    coarse, fine = m.ROOT / "data/coarse/seed_v3.jsonl", m.ROOT / "data/fine/fine_v1.jsonl"
    before = (coarse.read_bytes(), fine.read_bytes())
    log = tmp_path / "domain_proposals.jsonl"
    m.append_proposals(log, rows("e1", {0: "gadget swapping", 1: "swapping gadgets"}), builder.cards)
    m.append_proposals(log, rows("e1", {0: "gadget swapping", 1: "swapping gadgets"}), builder.cards)  # idempotent
    got = [json.loads(l) for l in log.read_text().splitlines()]
    assert sorted(g["kind"] for g in got) == ["promotion", "proposal", "proposal"]
    assert (coarse.read_bytes(), fine.read_bytes()) == before


# ---- measures ----
@pytest.mark.usefixtures("undrawable_ok")
def test_report_measures_agreement_with_intent_and_the_map_ready_counts(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    main = answer_for(t)
    main["domains"][0]["id"] = "c.retail_shopping" if "c.retail_shopping" in [c["id"] for c in t["input"]["shortlist"]] else main["domains"][0]["id"]
    res = fm.ingest([s], {s["id"]: main}, {s["id"]: main})
    rep = fm.report([s], {s["id"]: main}, {s["id"]: main}, res, base_counts=b.map_ready_counts([]))
    assert rep["intent_is_not_gold"] is True and rep["events"] == 1
    assert rep["agreement_with_intent"]["top_coarse"] == 1.0 and rep["check_agreement"]["top_coarse_equal"] == 1.0
    assert rep["admitted"] == 1 and rep["candidates"] == 0 and rep["map_ready_after"]["radius"] == 1 and rep["map_ready_before"]["entries"] == 0


# ---- stage 1 ----
def test_stage1_batches_are_ready_and_hide_the_intent():
    import pathlib
    main = fm.STAGE_DIR / "final_match.v1.stage1.jsonl"
    chk = fm.STAGE_DIR / "final_match.v1.stage1.check.jsonl"
    assert main.exists() and chk.exists(), "stage-1 batches are not written (run tools/build_final_match_batches.py)"
    m = [json.loads(l) for l in pathlib.Path(main).read_text().splitlines()]
    c = [json.loads(l) for l in pathlib.Path(chk).read_text().splitlines()]
    assert 8 <= len(m) - 1 <= 12 and len(c) == len(m)
    assert "intended_domains" not in json.dumps(m) + json.dumps(c) and m[0]["task_type"] == "final_match"
    assert [t["input_hash"] for t in m[1:]] == [t["input_hash"] for t in c[1:]] and {t["variant"] for t in c[1:]} == {1}
    man = json.loads((fm.STAGE_DIR / "final_match.v1.stage1.manifest.json").read_text())
    assert len(man["events"]) == len(m) - 1 and len({e["sector"] for e in man["events"]}) >= 8  # the sectors live in the manifest, never in a task
    assert man["validate"] and man["ingest"]


# ---- version 2 (lead review of stage 1: purchase mix leak, sectors at coarse, missing fine; author: fine first, parentage is soft, depth from the notes) ----
@pytest.fixture(scope="module")
def builder2():
    return fm.Builder(version=2, expand_fine_children=False)


def v2_task(builder2, ev=None):
    ev = ev or event()
    return builder2.task(fm.source_from_event(ev), blind_for(ev))


def v2_answer(task, **over):
    """A valid v2 answer: the first fine and the first coarse shortlist domain."""
    a = answer_for(task, prompt_version=2, **over)
    a["roles"] = [dict(r, confidence=r.get("confidence", 0.8)) for r in a["roles"]]
    return a


def as_v1(a):
    return dict(a, roles=[{k: v for k, v in r.items() if k != "confidence"} for r in a["roles"]])


def sector_entry(builder):
    c = next(c for c in builder.cards if c["id"].startswith("s."))
    return {"id": c["id"], "label": c["label"], "level": "coarse", "parent": None, "description": ""}


def test_v1_answer_with_beneficiary_on_a_class_passes_v1_but_the_v2_prompt_carries_the_rule():
    v1, v2 = fm.read_prefix(version=1), fm.read_prefix(version=2)
    assert "beneficiary" in v1 and "exchange" not in v1.lower()  # the v1 text gave the purchase mix with no bound (the leak)
    low = " ".join(v2.lower().split())
    assert "exchange" in low and "attending a class" in low and "no beneficiary" in low and "received" in low  # participation without exchange: no beneficiary unless receipt is stated
    assert "walking the family dog" in low and "producer" in low and "care" in low
    assert "no_fine_fits" in v2 and "network" in low and "frequency" in low and len(v2) <= len(v1) * 1.25
    d = low.index("- `domains`")
    assert low.index("fine", d) < low.index("coarse", d)  # narrow first: the domains rule names fine before coarse


def test_v2_shortlist_has_no_sector_lists_fine_first_adds_the_fines_parents_and_v1_is_unchanged(world, builder2):
    events, blind = world
    b1 = fm.Builder(version=1)
    srcs = [fm.source_from_event(e) for e in events[:6]]
    for s in srcs:
        sl = builder2.shortlist(s, blind.get(s["id"]))
        assert not any(c["id"].startswith("s.") for c in sl)
        levels = [c["level"] for c in sl]
        assert levels == sorted(levels, key=lambda l: l != "fine")  # fine entries first
        ids = {c["id"] for c in sl}
        assert all(p in ids for c in sl if c["level"] == "fine" for p, _ in builder2.fine_parents(c["id"]))  # known parents are candidates, unmarked
        assert all(set(c) == {"id", "label", "level", "parent", "description"} for c in sl)
    assert builder2.task(srcs[0], blind.get(srcs[0]["id"]))["prompt_version"] == 2 and b1.task(srcs[0], blind.get(srcs[0]["id"]))["prompt_version"] == 1


def test_v2_validator_rejects_a_sector_at_the_coarse_level_and_v1_accepts_it(builder2):
    t = v2_task(builder2)
    sec = sector_entry(builder2)
    t["input"]["shortlist"].append(sec)
    a = v2_answer(t, domains=[{"id": sec["id"], "channel": "doing", "weight": 1, "reason": "x", "confidence": 0.7},
                              {"id": pick(t, "fine")[0], "channel": "doing", "weight": 1, "reason": "y", "confidence": 0.7}])
    with pytest.raises(ValidationError, match="sector"):
        fm.validate_final_match_answer(a, t)
    t1 = copy.deepcopy(t)
    t1["prompt_version"] = 1
    fm.validate_final_match_answer(as_v1(a), t1)  # v1 keeps working


def test_v2_validator_requires_a_fine_domain_or_a_stated_reason(builder2):
    t = v2_task(builder2)
    only = [{"id": pick(t, "coarse")[0], "channel": "doing", "weight": 1, "reason": "x", "confidence": 0.7}]
    none_fine = v2_answer(t, domains=only)
    assert any(c["level"] == "fine" for c in t["input"]["shortlist"])
    with pytest.raises(ValidationError, match="fine"):
        fm.validate_final_match_answer(none_fine, t)
    fm.validate_final_match_answer(dict(none_fine, no_fine_fits=True, no_fine_reason="no fine domain names the cooking"), t)
    with pytest.raises(ValidationError, match="reason"):
        fm.validate_final_match_answer(dict(none_fine, no_fine_fits=True), t)
    with pytest.raises(ValidationError, match="no_fine_fits"):  # contradiction: a fine entry and the claim that none fits
        fm.validate_final_match_answer(v2_answer(t, no_fine_fits=True, no_fine_reason="none"), t)
    t1 = copy.deepcopy(t)
    t1["prompt_version"] = 1
    fm.validate_final_match_answer(as_v1(none_fine), t1)  # v1 accepts a missing fine level
    t["input"]["shortlist"] = [c for c in t["input"]["shortlist"] if c["level"] == "coarse"]
    fm.validate_final_match_answer(none_fine, t)  # no fine candidate on the shortlist: nothing is owed


def test_a_coarse_level_that_omits_a_fines_parent_is_accepted_and_parent_overlap_reports_it(builder2):
    t = v2_task(builder2)
    a = v2_answer(t)
    fine = a["domains"][1]["id"]
    parents = [p for p, _ in builder2.fine_parents(fine)]
    assert parents, "the chosen fine domain has a known coarse parent"
    stray = next(c["id"] for c in t["input"]["shortlist"] if c["level"] == "coarse" and c["id"] not in parents)
    a["domains"][0]["id"] = stray
    fm.validate_final_match_answer(a, t)  # accepted: parentage is soft membership, never required
    o = fm.parent_overlap(a, builder2.fine_parents)
    assert o["coarse_not_parents"] == [stray] and o["chosen_parents"] == [] and o["unchosen_parents"] == sorted(parents) and o["parents"] == sorted(parents)
    a["domains"][0]["id"] = parents[0]
    o2 = fm.parent_overlap(a, builder2.fine_parents)
    assert o2["chosen_parents"] == [parents[0]] and o2["coarse_not_parents"] == [] and fm.parent_overlap(a, builder2.fine_parents) == o2  # deterministic


def test_ingest_records_parent_overlap_per_entry(builder2):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder2.task(s, blind_for(ev))
    res = fm.ingest([s], {s["id"]: v2_answer(t)}, parents_of=builder2.fine_parents)
    assert set(res.parent_overlap) == {s["id"]} and set(res.parent_overlap[s["id"]]) == {"parents", "chosen_parents", "unchosen_parents", "coarse_not_parents"}
    assert fm.ingest([s], {s["id"]: v2_answer(t)}).parent_overlap == {}


def depth_event(conf=0.8):
    ev = event()
    ev["notes"]["frequency"] = {"per": "month", "typical": 2, "basis": "synthetic ordering diary: about two orders a month", "confidence": conf}
    ev["notes"]["duration"] = {"value": 20, "unit": "minute", "confidence": conf}
    ev["notes"]["duration_basis"] = "synthetic diary: a single order takes about twenty minutes"
    return ev


@pytest.mark.usefixtures("undrawable_ok")
def test_depth_is_copied_from_the_notes_with_a_named_source_and_enters_the_entry(builder2):
    ev = depth_event()
    s = fm.source_from_event(ev)
    t = builder2.task(s, blind_for(ev))
    freq = {"from": "frequency", "value": {"per": "month", "typical": 2}, "confidence": 0.8}
    dur = {"from": "duration", "value": {"value": 20, "unit": "minute"}, "confidence": 0.8}
    a = v2_answer(t, frequency=freq, duration=dur)
    fm.validate_final_match_answer(a, t)
    res = fm.ingest([s], {s["id"]: a})
    assert res.admitted[0]["frequency"] == {"per": "month", "typical": 2} and res.admitted[0]["duration"] == {"value": 20, "unit": "minute"}
    assert b.map_ready(res.admitted[0])["depth"] is True
    assert not any(d["mechanism"].startswith("depth") for d in res.degraded)
    for bad, msg in ((dict(freq, value={"per": "month", "typical": 9}), "copy it"), (dict(freq, **{"from": "prevalence"}), "path"), (dict(freq, confidence=2), "confidence")):
        with pytest.raises(ValidationError, match=msg):
            fm.validate_final_match_answer(v2_answer(t, frequency=bad), t)
    lev = depth_event(0.1)
    sl = fm.source_from_event(lev)
    low = fm.ingest([sl], {sl["id"]: v2_answer(builder2.task(sl, blind_for(lev)), frequency=freq)})
    assert "frequency" not in low.admitted[0] and any(c["field"] == "frequency" for c in low.candidates)  # below the floor: a candidate, as for rarity
    ev2 = depth_event()
    del ev2["notes"]["duration_basis"]
    t2 = builder2.task(fm.source_from_event(ev2), blind_for(ev2))
    with pytest.raises(ValidationError, match="source"):
        fm.validate_final_match_answer(v2_answer(t2, duration=dur), t2)  # no named source in the notes: leave it out
    t1 = copy.deepcopy(t)
    t1["prompt_version"] = 1
    with pytest.raises(ValidationError, match="keys"):
        fm.validate_final_match_answer(a, t1)  # v1 has no depth keys


def test_stage1_v2_batches_are_built_and_deterministic(world):
    import pathlib
    events, blind = world
    main = fm.STAGE_DIR / "final_match.v2.stage1.jsonl"
    assert main.exists(), "v2 stage-1 batches are not written (tools/build_final_match_batches.py --stage stage1 --n 10 --version 2)"
    m = [json.loads(l) for l in pathlib.Path(main).read_text().splitlines()]
    assert m[0]["prompt_version"] == 2 and m[0]["prefix"] == fm.read_prefix(version=2) and len(m) - 1 == 10
    assert all(t["prompt_version"] == 2 for t in m[1:]) and not any(c["id"].startswith("s.") for t in m[1:] for c in t["input"]["shortlist"])
    b2 = fm.Builder(version=2, expand_fine_children=False)
    chosen = fm.select_stage([fm.source_from_event(e) for e in events], b2, 10)
    tasks = [b2.task(s, blind.get(s["id"]), 0) for s in chosen]
    assert [t["input_hash"] for t in m[1:]] == [t["input_hash"] for t in tasks]
    assert main.read_text() == "\n".join(fm.batch_lines(tasks, version=2)) + "\n"
    assert any("frequency" in t["input"]["notes"] for t in m[1:]), "the re-sourced notes (frequency, duration) are in the tasks"


def test_v2_optional_keys_pass_the_answer_schema():
    """The v2 prompt offers frequency, duration and no_fine_fits; the shared answer schema must admit them (stage 1 runners dropped depth when it did not)."""
    import json
    from pathlib import Path
    schema = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "answer.schema.json").read_text())
    props = schema["properties"]
    for key, typ in (("frequency", ["object", "string", "null"]), ("duration", ["object", "string", "null"]), ("rarity", ["object", "array"]), ("no_fine_fits", "boolean"), ("no_fine_reason", "string")):
        assert props[key]["type"] == typ, key  # frequency, duration and rarity may be names of notes fields (LI.124 bank write); null only for source_depth (the schema's allOf rule restores object|string for other kinds)


# ---- LI.124: rarity, frequency and duration confidences are the notes', never the runner's ----
def _stage1_v2_fixture():
    import pathlib
    d = pathlib.Path(__file__).parent / "fixtures" / "final_match_v2_stage1"
    events = []
    for l in (d / "final_match.v2.stage1.jsonl").read_text().splitlines()[1:]:
        inp = json.loads(l)["input"]
        events.append({"id": inp["id"], "statement": inp["statement"], "focus": inp["focus"], "notes": inp["notes"], "intended_domains": []})
    return events, d


def test_stage1_v2_rarity_confidence_is_the_notes_not_the_runners():
    """Outcome: the lead's stage-1 v2 review found every rarity field failing the 0.8 gate because runners restated 0.6 under notes saying 0.82. Red baseline: 0 admitted, 18/18 rarity fields fail.
    After: rarity fields carry the notes' confidence, so events whose notes prevalence confidence clears the gate are admitted when their domains pass."""
    events, d = _stage1_v2_fixture()
    srcs, mains, checks = fm.load_stage("stage1", out_dir=d, events=events, version=2)
    rates = fm.gate_failure_rates(srcs, mains, checks)
    assert rates["rarity"]["fields"] > 0
    assert rates["rarity"]["failing"] < rates["rarity"]["fields"], f"all {rates['rarity']['failing']} rarity fields fail: the runner's stated confidence overrode the notes"
    assert fm.ingest(srcs, mains, checks).admitted, "nothing admitted although some notes confidence clears the gate"


def test_runner_confidence_for_notes_figures_is_ignored_and_absence_allowed():
    ev = event(0)
    ev["notes"]["frequency"] = {"per": "month", "typical": 2, "basis": "synthetic panel", "confidence": 0.75}
    s = fm.source_from_event(ev)
    a = {"rarity": {"share_pure": {"from": "prevalence.share_engaged", "value": 0.6}}, "frequency": {"from": "frequency", "value": {"per": "month", "typical": 2}, "confidence": 0.1}}
    out, rej = fm.adopt_notes_confidence(s, a)
    assert out["rarity"]["share_pure"]["confidence"] == 0.8 and out["frequency"]["confidence"] == 0.75 and not rej
    a = {"rarity": {"share_pure": {"from": "prevalence.share_engaged", "value": 0.7, "confidence": 0.9}}}  # copy error: the field is rejected, loudly
    out, rej = fm.adopt_notes_confidence(s, a)
    assert "share_pure" not in out["rarity"] and rej[0]["field"] == "rarity.share_pure"


# ---- lead-review actions: a reviewer's holds and corrections reapply deterministically on every ingest ----
HELD, CORRECTED = "li119.r2.08", "li119.r2.06"
MIX = [{"agency": "producer", "weight": 0.7, "scope": "taking the prescribed tablet with water"}, {"agency": "participant", "weight": 0.3, "scope": "taking the prescribed tablet with water"}]
OUTS = ("events.jsonl", "v4.jsonl", "candidates.jsonl")


def _ingest_stage2(tmp_path, monkeypatch, actions, name="run"):
    """Runs the ingest tool on stage 2 (v2) into a scratch library with `actions` as the review file; returns (dir, report, warning texts)."""
    import shutil
    import sys
    import warnings
    sys.path.insert(0, str(fm.ROOT / "tools"))
    import final_match_ingest as ing
    d = tmp_path / name
    (d / "data" / "library").mkdir(parents=True)
    shutil.copy(b.V4, d / "v4.jsonl")
    acts = d / "review_actions.jsonl"
    acts.write_text("".join(json.dumps(a) + "\n" for a in actions), encoding="utf-8")
    monkeypatch.setattr(fm, "REVIEW_ACTIONS", acts, raising=False)
    monkeypatch.setattr(fm, "EVENTS_V4", d / "events.jsonl")
    monkeypatch.setattr(fm, "PROPOSALS", d / "proposals.jsonl")
    monkeypatch.setattr(fm, "ROOT", d)
    monkeypatch.setattr(b, "V4", d / "v4.jsonl")
    monkeypatch.setattr(b, "CANDIDATES", d / "candidates.jsonl")
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        ing.main(["--all", "--version", "2", "--write"])
    return d, json.loads((d / "data" / "library" / "final_match_v2_stage2_report.json").read_text()), [str(x.message) for x in w]


def _rows(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


HOLD = {"id": HELD, "action": "hold", "reason": "denominator: a test hold", "reviewer": "lead", "review": "reviews/test.md"}
CORRECT = {"id": CORRECTED, "action": "correct", "field": "roles.patient.agency_mix", "value": MIX, "reason": "solo routine (LI.114)", "reviewer": "lead", "review": "reviews/test.md"}


def test_review_hold_moves_the_event_to_candidates_with_the_reason(tmp_path, monkeypatch):
    base, _, _ = _ingest_stage2(tmp_path, monkeypatch, [], "base")
    assert HELD in {r["task_id"] for r in _rows(base / "events.jsonl")}  # admitted without a review
    d, rep, _ = _ingest_stage2(tmp_path, monkeypatch, [HOLD])
    assert HELD not in {r["task_id"] for r in _rows(d / "events.jsonl")} | {r["task_id"] for r in _rows(d / "v4.jsonl")}
    held = [c for c in _rows(d / "candidates.jsonl") if c["id"] == HELD and c["field"] == "entry"]
    assert len(held) == 1 and held[0]["reason"] == "review hold: denominator: a test hold"
    assert rep["review_holds"] == 1 and rep["review_corrections"] == 0


def test_review_correction_lands_with_provenance(tmp_path, monkeypatch):
    d, rep, _ = _ingest_stage2(tmp_path, monkeypatch, [CORRECT])
    rec = next(r for r in _rows(d / "events.jsonl") + _rows(d / "v4.jsonl") if r["task_id"] == CORRECTED)
    assert rec["roles"][0]["agency_mix"] == MIX and rec["roles"][0]["agency"] == "producer"
    old = [{"agency": "producer", "weight": 1.0, "scope": "taking the prescribed tablet with water"}]
    assert rec["provenance"]["review"] == [{"field": "roles.patient.agency_mix", "old": old, "new": MIX, "reason": "solo routine (LI.114)", "reviewer": "lead"}]
    assert rep["review_corrections"] == 1 and rep["review_holds"] == 0


def test_review_actions_are_idempotent(tmp_path, monkeypatch):
    d1, r1, _ = _ingest_stage2(tmp_path, monkeypatch, [HOLD, CORRECT], "one")
    d2, r2, _ = _ingest_stage2(tmp_path, monkeypatch, [HOLD, CORRECT], "two")
    for n in OUTS:
        assert (d1 / n).read_bytes() == (d2 / n).read_bytes(), n
    assert r1 == r2 and r1["review_holds"] == 1 and r1["review_corrections"] == 1
    import final_match_ingest as ing  # a second ingest into the same library changes nothing: the correction is not appended twice
    before = {n: (d2 / n).read_bytes() for n in OUTS}
    ing.main(["--all", "--version", "2", "--write"])
    assert before == {n: (d2 / n).read_bytes() for n in OUTS}


def test_review_hold_removes_an_entry_written_by_an_earlier_ingest(tmp_path, monkeypatch):
    d, _, _ = _ingest_stage2(tmp_path, monkeypatch, [], "late")
    assert HELD in {r["task_id"] for r in _rows(d / "events.jsonl")}
    (d / "review_actions.jsonl").write_text(json.dumps(HOLD) + "\n", encoding="utf-8")
    import final_match_ingest as ing
    ing.main(["--all", "--version", "2", "--write"])
    assert HELD not in {r["task_id"] for r in _rows(d / "events.jsonl")}


def test_review_action_on_an_unknown_id_warns_loudly_not_errors(tmp_path, monkeypatch):
    d, rep, warns = _ingest_stage2(tmp_path, monkeypatch, [dict(HOLD, id="li119.nope.99")])
    assert any(x["mechanism"] == "review action" and "li119.nope.99" in x["reason"] for x in rep["degraded"])
    assert any("DEGRADED review action" in w for w in warns) and rep["review_holds"] == 0
    assert HELD in {r["task_id"] for r in _rows(d / "events.jsonl")}  # nothing else was held


def test_review_correction_that_breaks_the_schema_or_a_gate_is_an_error(tmp_path, monkeypatch):
    bad_mix = [{"agency": "participant", "weight": 0.7, "scope": "x"}, {"agency": "producer", "weight": 0.3, "scope": "x"}]  # heaviest is no longer the role's agency
    bad = (dict(CORRECT, value=bad_mix), dict(CORRECT, field="roles.patient.nonsense_key.deeper"), dict(CORRECT, field="domains.0.weight", value=7), dict(CORRECT, field="domains.0.confidence", value=0.01))
    for i, act in enumerate(bad):
        with pytest.raises(ValidationError):
            _ingest_stage2(tmp_path, monkeypatch, [act], f"bad{i}")


# ---- LI.111(1) the denominator gate: pure rarity is the class's share of the known population ----
def _den_source(builder, share, cohort="adulthood", kept=None, den="__default__", i=0):
    """A synthetic event whose notes state `share` as the denominator's share of the population; `kept` is a {key: value} of fields added to the prevalence (the subpopulation rate kept beside a converted share)."""
    ev = event(i)
    pv = ev["notes"]["prevalence"]
    pv["cohort"] = cohort
    if den == "__default__":
        pv["denominator"] = {"population": "synthetic subpopulation", "share_of_population": share, "source": "synthetic census"}
    elif den is not None:
        pv["denominator"] = den
    pv.update(kept or {})
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    return s, {s["id"]: answer_for(t)}


def _den_ingest(builder, *args, **kw):
    s, mains = _den_source(builder, *args, **kw)
    return s, fm.ingest([s], mains)


def test_denominator_min_share_is_governed_at_one_half():
    assert governed("finalmatch.denominator_min_share") == 0.5


def test_an_entry_resting_on_a_subpopulation_over_x2_off_the_population_is_a_candidate_not_admitted(builder):
    """Outcome: a share of children (29% of the population) written as the class's pure rarity is admitted today; it must wait as a candidate with reason `denominator: ...`."""
    s, res = _den_ingest(builder, 0.29)
    assert res.admitted == [], "an entry whose denominator is 29% of the population was admitted as pure rarity"
    c = [x for x in res.candidates if x["id"] == s["id"] and x["field"] == "entry"]
    assert len(c) == 1 and c[0]["reason"].startswith("denominator: ") and "0.29" in c[0]["reason"] and "finalmatch.denominator_min_share" in c[0]["reason"]


@pytest.mark.usefixtures("undrawable_ok")
def test_the_denominator_gate_boundary_is_one_half_inclusive(builder):
    assert len(_den_ingest(builder, 0.5)[1].admitted) == 1
    s, res = _den_ingest(builder, 0.49)
    assert res.admitted == [] and any(x["reason"].startswith("denominator: ") for x in res.candidates if x["field"] == "entry")
    assert len(_den_ingest(builder, 0.7079)[1].admitted) == 1 and len(_den_ingest(builder, 1.0)[1].admitted) == 1  # adult denominators stay


@pytest.mark.usefixtures("undrawable_ok")
def test_the_denominator_threshold_is_read_from_the_governed_value(builder, monkeypatch):
    from lifeimage import governed as g
    monkeypatch.setitem(g.GOVERNED, "finalmatch.denominator_min_share", dict(g.GOVERNED["finalmatch.denominator_min_share"], default=0.3))
    assert len(_den_ingest(builder, 0.4)[1].admitted) == 1 and _den_ingest(builder, 0.29)[1].admitted == []


@pytest.mark.usefixtures("undrawable_ok")
def test_a_missing_denominator_is_admitted_with_a_loud_degraded_entry(builder):
    res = _den_ingest(builder, None, den=None)[1]
    assert len(res.admitted) == 1
    d = [x for x in res.degraded if x["mechanism"] == "denominator"]
    assert len(d) == 1 and "denominator unstated" in d[0]["reason"] and d[0]["entries"] == 1


@pytest.mark.parametrize("den", [{"population": "x", "share_of_population": 0}, {"population": "x", "share_of_population": 1.5}, {"population": "x", "share_of_population": "0.7"}, {"population": "x"}, {}])
def test_a_malformed_denominator_never_passes_the_gate_silently(builder, den):
    s, res = _den_ingest(builder, None, den=den)
    assert res.admitted == [] and any(x["id"] == s["id"] and x["field"] == "entry" and x["reason"].startswith("denominator: ") for x in res.candidates)


@pytest.mark.usefixtures("undrawable_ok")
def test_a_share_stated_as_converted_to_the_whole_population_passes(builder):
    """The marker local writes (LI.119 backfill): `cohort == "all"` with the subpopulation rate kept in `context_rates` or `share_global_by_stage`."""
    rates = {"context_rates": {"demographics": {"children_0_17": {"share": 0.784, "source": "synthetic", "confidence": 0.85}}}}
    s, res = _den_ingest(builder, 0.2921, cohort="all", kept=rates)
    assert len(res.admitted) == 1 and not [x for x in res.candidates if x["reason"].startswith("denominator")]
    assert not [x for x in res.degraded if x["mechanism"] == "denominator"]
    kept = {"share_global_by_stage": {"middle childhood": 0.9}, "age_source": "synthetic"}
    assert len(_den_ingest(builder, 0.1157, cohort="all", kept=kept)[1].admitted) == 1


def test_the_converted_marker_needs_both_the_all_cohort_and_a_kept_rate(builder):
    """Adversarial: claiming `all` without the subpopulation rate, or keeping a rate under another cohort, is not a conversion."""
    assert _den_ingest(builder, 0.29, cohort="all")[1].admitted == []
    assert _den_ingest(builder, 0.29, cohort="all", kept={"context_rates": {}})[1].admitted == []
    assert _den_ingest(builder, 0.29, cohort="adulthood", kept={"context_rates": {"demographics": {"x": {"share": 0.8}}}})[1].admitted == []


def test_the_events_state_their_denominators_and_the_marker_holds_on_every_small_one():
    events = fm.load_events()
    assert len(events) >= 84 and {f"li119.r4.{i:02d}" for i in range(1, 31)} <= {e["id"] for e in events}
    small = [e for e in events if e["notes"]["prevalence"].get("denominator", {}).get("share_of_population", 1) < 0.5]
    assert len(small) >= 20
    for e in small:
        p = e["notes"]["prevalence"]
        assert p["cohort"] == "all" and (p.get("context_rates") or p.get("share_global_by_stage")), e["id"]
    assert all("denominator" in e["notes"]["prevalence"] or e["notes"]["prevalence"].get("unsourced") for e in events)  # an unsourced rarity (LI.131) states no denominator


# ---- withdrawn review actions ----
def test_a_withdrawn_hold_does_not_apply(tmp_path, monkeypatch):
    d, rep, _ = _ingest_stage2(tmp_path, monkeypatch, [dict(HOLD, withdrawn="superseded by the denominator gate")])
    assert HELD in {r["task_id"] for r in _rows(d / "events.jsonl")} and rep["review_holds"] == 0
    assert not [c for c in _rows(d / "candidates.jsonl") if c["id"] == HELD and c["field"] == "entry"]


def test_a_withdrawn_correction_does_not_apply_and_the_withdrawal_needs_a_reason(tmp_path, monkeypatch):
    d, rep, _ = _ingest_stage2(tmp_path, monkeypatch, [dict(CORRECT, withdrawn="superseded")])
    rec = next(r for r in _rows(d / "events.jsonl") + _rows(d / "v4.jsonl") if r["task_id"] == CORRECTED)
    assert "review" not in rec["provenance"] and rep["review_corrections"] == 0
    for i, bad in enumerate(("", "  ", 7)):
        with pytest.raises(ValidationError):
            _ingest_stage2(tmp_path, monkeypatch, [dict(HOLD, withdrawn=bad)], f"bad{i}")


def test_the_denominator_holds_in_the_review_file_are_withdrawn_and_the_other_actions_are_kept():
    acts = [a for a in fm.load_review_actions() if a["review"].endswith(("bank_review_stage2.md", "bank_review_stage3.md", "bank_review_stage4.md"))]  # later reviews add their own actions
    holds = [a for a in acts if a["action"] == "hold"]
    old = [a for a in holds if a["review"].endswith("bank_review_stage2.md")]
    assert len(old) == 7 and all(a["withdrawn"].startswith("superseded by the denominator gate") for a in old)
    assert {a["id"] for a in acts if a["action"] == "correct" and "withdrawn" not in a} == {"li119.r2.06", "li119.r3.03", "li119.r3.01", "li119.r5.052"}
    assert {a["id"] for a in holds if "withdrawn" not in a} == {"li119.r4.05", "li119.r5.023", "li119.r4.27"}


def test_a_correction_that_already_holds_is_a_no_op_without_error(tmp_path, monkeypatch):
    act = {"id": "li119.r3.03", "action": "correct", "field": "frequency.typical", "value": 1, "reason": "every Tuesday is once a week", "reviewer": "lead", "review": "reviews/test.md"}
    d, rep, _ = _ingest_stage2(tmp_path, monkeypatch, [act])
    rec = next(r for r in _rows(d / "events.jsonl") + _rows(d / "v4.jsonl") if r["task_id"] == "li119.r3.03")
    assert rec["frequency"]["typical"] == 1 and "review" not in rec["provenance"] and rep["review_corrections"] == 0


def test_a_lifted_hold_leaves_no_stale_entry_candidate(tmp_path, monkeypatch):
    """Outcome: an entry held by an earlier run and admitted once the hold is gone appears both in the bank and as a held candidate; the candidate row must go."""
    d, _, _ = _ingest_stage2(tmp_path, monkeypatch, [HOLD], "lift")
    assert [c for c in _rows(d / "candidates.jsonl") if c["id"] == HELD and c["field"] == "entry"]
    (d / "review_actions.jsonl").write_text("", encoding="utf-8")
    import final_match_ingest as ing
    ing.main(["--all", "--version", "2", "--write"])
    assert HELD in {r["task_id"] for r in _rows(d / "events.jsonl")}
    assert not [c for c in _rows(d / "candidates.jsonl") if c["id"] == HELD and c["field"] == "entry"], "a held candidate row outlived the hold"


def test_stage3_v2_batches_hold_the_r4_events_and_the_seven_rematched_ones():
    man = json.loads((fm.STAGE_DIR / "final_match.v2.stage3.manifest.json").read_text())
    ids = [e["id"] for e in man["events"]]
    assert len(ids) == 37 and sum(".r4." in i for i in ids) == 30
    assert {i for i in ids if ".r4." not in i} == {f"li119.{x}" for x in ("r3.01", "r3.17", "r3.20", "r3.31", "r1.05", "r3.10", "r1.12")}
    main, check = fm.stage_files("stage3", version=2)
    assert len(main) == len(check) == 2
    for f in main + check:
        lines = f.read_text().splitlines()
        assert 1 < len(lines) - 1 <= 25 and "intended_domains" not in "".join(lines)
    got = [json.loads(l)["input"]["id"] for f in main for l in f.read_text().splitlines()[1:]]
    assert got == [i for i in got if i in set(ids)] and set(got) == set(ids)
    pv = {json.loads(l)["input"]["id"]: json.loads(l)["input"]["notes"]["prevalence"] for f in main for l in f.read_text().splitlines()[1:]}
    assert all("denominator" in p for p in pv.values())  # the revised notes, not the stage-2 text


# ---- stage 3 review fixes: converted share, required relations, review actions ----
CONVERTED = {"context_rates": {"demographics": {"preprimary_age_3_5": {"share": 0.6086, "source": "synthetic", "confidence": 0.82}}}}


def _converted_source(builder, named="prevalence.share_engaged", cohort="all", kept=CONVERTED):
    """A notes block as li119.r4.03: share_engaged is the subpopulation rate (0.6086), share_pure the whole-population value (0.0286); the runner names `named`."""
    ev = event(7)
    pv = ev["notes"]["prevalence"]
    pv.update(cohort=cohort, share_engaged=0.6086, share_pure=0.0286, denominator={"population": "synthetic preschool-age children", "share_of_population": 0.047, "source": "synthetic census"})
    pv.update(kept or {})
    s = fm.source_from_event(ev)
    a = answer_for(builder.task(s, blind_for(ev)))
    a["rarity"] = {"share_pure": {"from": named, "value": pv[named.split(".", 1)[1]], "confidence": 0.8}}
    return s, a


@pytest.mark.usefixtures("undrawable_ok")
def test_a_converted_share_is_used_whichever_path_the_runner_named(builder):
    """Outcome: the entry carries the notes' whole-population share_pure (0.0286), not the subpopulation rate the runner's named path holds (0.6086)."""
    s, a = _converted_source(builder)
    res = fm.ingest([s], {s["id"]: a})
    assert len(res.admitted) == 1
    assert res.admitted[0]["rarity"]["share_pure"] == 0.0286


def test_a_differing_runner_value_is_a_loud_degraded_entry(builder):
    s, a = _converted_source(builder)
    res = fm.ingest([s], {s["id"]: a})
    d = [x for x in res.degraded if x["mechanism"] == "converted share"]
    assert len(d) == 1 and s["id"] in d[0]["reason"] and "0.6086" in d[0]["reason"] and "0.0286" in d[0]["reason"]


@pytest.mark.usefixtures("undrawable_ok")
def test_a_runner_that_names_the_converted_value_is_not_degraded(builder):
    s, a = _converted_source(builder, named="prevalence.share_pure")
    res = fm.ingest([s], {s["id"]: a})
    assert res.admitted[0]["rarity"]["share_pure"] == 0.0286
    assert not [x for x in res.degraded if x["mechanism"] == "converted share"]


@pytest.mark.parametrize("cohort,kept", [("adulthood", CONVERTED), ("all", None)])
def test_without_the_conversion_marker_the_runners_figure_stands(builder, cohort, kept):
    """Adversarial: the notes' share_pure replaces the runner's only where the notes state a whole-population conversion."""
    s, a = _converted_source(builder, cohort=cohort, kept=kept)
    res = fm.ingest([s], {s["id"]: a})
    assert not [x for x in res.degraded if x["mechanism"] == "converted share"]
    assert [e["rarity"]["share_pure"] for e in res.admitted if e] in ([0.6086], [])


def test_a_converted_share_without_a_stated_share_pure_is_left_to_the_runner(builder):
    s, a = _converted_source(builder)
    del s["notes"]["prevalence"]["share_pure"]
    res = fm.ingest([s], {s["id"]: a})
    assert not [x for x in res.degraded if x["mechanism"] == "converted share"]


def test_an_entry_without_a_role_carrying_an_agency_mix_never_enters_the_bank(builder):
    """Outcome: a role below the relations gate leaves roles [], and that entry is admitted today; it must wait as a candidate with the reason."""
    s, a = _converted_source(builder, named="prevalence.share_pure")
    a["roles"][0]["confidence"] = 0.5  # below bank.gate.relations
    res = fm.ingest([s], {s["id"]: a})
    assert res.admitted == [], "an entry with roles [] was admitted"
    c = [x for x in res.candidates if x["id"] == s["id"] and x["field"] == "entry"]
    assert len(c) == 1 and c[0]["reason"] == "relations: no role with an agency mix"


@pytest.mark.usefixtures("undrawable_ok")
def test_an_entry_with_one_gated_in_role_still_enters(builder):
    s, a = _converted_source(builder, named="prevalence.share_pure")
    a["roles"][0]["confidence"] = 0.9
    assert len(fm.ingest([s], {s["id"]: a}).admitted) == 1


def _ingest_stage(tmp_path, monkeypatch, stage, actions=None, name="run"):
    import shutil
    import sys
    import warnings
    sys.path.insert(0, str(fm.ROOT / "tools"))
    import final_match_ingest as ing
    d = tmp_path / name
    (d / "data" / "library").mkdir(parents=True)
    shutil.copy(b.V4, d / "v4.jsonl")
    acts = d / "review_actions.jsonl"
    acts.write_text("".join(json.dumps(a) + "\n" for a in (fm.load_review_actions() if actions is None else actions)), encoding="utf-8")
    monkeypatch.setattr(fm, "REVIEW_ACTIONS", acts, raising=False)
    monkeypatch.setattr(fm, "EVENTS_V4", d / "events.jsonl")
    monkeypatch.setattr(fm, "PROPOSALS", d / "proposals.jsonl")
    monkeypatch.setattr(fm, "ROOT", d)
    monkeypatch.setattr(b, "V4", d / "v4.jsonl")
    monkeypatch.setattr(b, "CANDIDATES", d / "candidates.jsonl")
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        ing.main(["--all", "--version", "2", "--write"])  # later stages hold some of its events, so a single-stage write refuses; the rebuild replays them in order
    return d, json.loads((d / "data" / "library" / f"final_match_v2_{stage}_report.json").read_text())


@pytest.fixture(scope="module")
def stage3(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    try:
        yield _ingest_stage(tmp_path_factory.mktemp("s3"), mp, "stage3")
    finally:
        mp.undo()


def test_stage3_r4_03_carries_the_converted_share(stage3):
    d, _ = stage3
    rec = next(r for r in _rows(d / "events.jsonl") + _rows(d / "v4.jsonl") if r["task_id"] == "li119.r4.03")
    assert rec["rarity"]["share_pure"] == 0.0286


def test_stage3_r1_12_is_a_candidate_not_a_bank_entry(stage3):
    d, _ = stage3
    assert "li119.r1.12" not in {r["task_id"] for r in _rows(d / "events.jsonl") + _rows(d / "v4.jsonl")}
    assert [c for c in _rows(d / "candidates.jsonl") if c["id"] == "li119.r1.12" and c["field"] == "entry" and c["reason"] == "relations: no role with an agency mix"]


def test_stage3_r4_05_hold_lapsed_when_stage4_rematched_it_and_r3_01_is_weekly(stage3):
    d, _ = stage3
    bank = {r["task_id"]: r for r in _rows(d / "events.jsonl") + _rows(d / "v4.jsonl")}
    lapsed = json.loads((d / "data" / "library" / "final_match_v2_review_lapsed.json").read_text())
    assert [(x["action"], x["review_stage"], x["superseded_by"]) for x in lapsed if x["id"] == "li119.r4.05"] == [("hold", 3, "stage4")]  # LI.131: the stage 3 hold reviewed stage 3's match
    assert not [c for c in _rows(d / "candidates.jsonl") if c["id"] == "li119.r4.05" and c["reason"].startswith("review hold: proxy: share_pure 0.91")]
    assert bank["li119.r3.01"]["frequency"]["per"] == "week" and bank["li119.r3.01"]["frequency"]["typical"] == 1


def test_stage3_bank_has_no_duplicate_ids_and_every_entry_has_relations(stage3):
    d, _ = stage3
    ids = [r["task_id"] for r in _rows(d / "events.jsonl")]
    assert len(ids) == len(set(ids))
    for r in _rows(d / "events.jsonl") + _rows(d / "v4.jsonl"):
        assert any(x.get("agency_mix") for x in r["roles"]), r["task_id"]


def test_the_review_file_holds_the_stage3_actions():
    acts = [a for a in fm.load_review_actions() if "withdrawn" not in a]
    assert {(a["id"], a["action"]) for a in acts} >= {("li119.r4.05", "hold"), ("li119.r3.01", "correct")}
    assert all(a["review"].endswith("bank_review_stage3.md") for a in acts if a["id"] in ("li119.r4.05", "li119.r3.01"))


# ---- whole-bank rebuild: every stage replays in order, the latest answer of an event wins, reviews apply once at the end ----
# The module-scoped `stage3` fixture keeps its path patches until the module ends, so the real bank paths are captured at import.
REAL = {"root": fm.ROOT, "events": fm.EVENTS_V4, "v4": b.V4, "candidates": b.CANDIDATES, "proposals": fm.PROPOSALS}


def _scratch_bank(tmp_path, monkeypatch, name="lib"):
    """A scratch library seeded with the current bank files (events, full entries, candidates, proposals); returns (dir, ingest module)."""
    import shutil
    import sys
    sys.path.insert(0, str(REAL["root"] / "tools"))
    import final_match_ingest as ing
    d = tmp_path / name
    (d / "data" / "library").mkdir(parents=True)
    for src, dst in (("events", "events.jsonl"), ("v4", "v4.jsonl"), ("candidates", "candidates.jsonl"), ("proposals", "proposals.jsonl")):
        shutil.copy(REAL[src], d / dst)
    monkeypatch.setattr(fm, "EVENTS_V4", d / "events.jsonl")
    monkeypatch.setattr(fm, "PROPOSALS", d / "proposals.jsonl")
    monkeypatch.setattr(fm, "ROOT", d)
    monkeypatch.setattr(b, "V4", d / "v4.jsonl")
    monkeypatch.setattr(b, "CANDIDATES", d / "candidates.jsonl")
    return d, ing


STAGES = ("stage1", "stage2", "stage3")


def _stage_results(version=2):
    """{stage: Result} of each stage ingested alone, in stage order (no write)."""
    import sys
    sys.path.insert(0, str(REAL["root"] / "tools"))
    from final_match_report import stage_report
    return {st: stage_report(st, "events", None, version)[3] for st in STAGES}


def _events_of(r):
    return {c["id"] for c in r.candidates} | {e["task_id"] for e in r.admitted}


def _latest_stage_expectation(version=2):
    """({event: its latest stage}, {stage: Result alone})."""
    res = _stage_results(version)
    latest = {}
    for st, r in res.items():
        for e in _events_of(r):
            latest[e] = st
    return latest, res


def _bank_ids(d):
    return [r["task_id"] for n in ("events.jsonl", "v4.jsonl") for r in _rows(d / n)]


def test_rewriting_an_earlier_stage_cannot_regress_a_later_one(tmp_path, monkeypatch):
    """Outcome: li119.r1.12 is admitted by stage 2 and held back by stage 3 (no role with relations). After stage 3 is written, re-writing stage 2 must leave stage 3's verdict:
    r1.12 stays out of the bank. A single-stage write that would regress a later stage refuses and names `--all`."""
    d, ing = _scratch_bank(tmp_path, monkeypatch)
    ing.main(["--all", "--version", "2", "--write"])
    assert "li119.r1.12" not in _bank_ids(d), "stage 3's hold of r1.12 did not take"
    with pytest.raises(SystemExit) as ex:
        ing.main(["--stage", "stage2", "--version", "2", "--write"])
    assert "--all" in str(ex.value) and "stage3" in str(ex.value)
    assert "li119.r1.12" not in _bank_ids(d), "stage 2 overwrote stage 3's r1.12"


def test_dry_run_of_an_earlier_stage_still_works(tmp_path, monkeypatch, capsys):
    d, ing = _scratch_bank(tmp_path, monkeypatch)
    before = {n: (d / n).read_bytes() for n in OUTS}
    ing.main(["--stage", "stage2", "--version", "2"])
    assert json.loads(capsys.readouterr().out)["events"] > 0 and before == {n: (d / n).read_bytes() for n in OUTS}


def _rebuild(tmp_path, monkeypatch, name="lib"):
    d, ing = _scratch_bank(tmp_path, monkeypatch, name)
    ing.main(["--all", "--version", "2", "--write"])
    return d, ing


def test_rebuild_takes_the_latest_stage_for_events_matched_in_several(tmp_path, monkeypatch):
    latest, res = _latest_stage_expectation()
    voided = set(json.loads(fm.RERUN_IDS.read_text(encoding="utf-8")))  # stage 6 answers on a wrong input: held until stage6r answers (tests/test_stage6_inputs.py)
    multi = {e for e in latest if sum(e in _events_of(r) for r in res.values()) > 1} - voided
    assert "li119.r1.12" in multi and len(multi) >= 5
    d, _ = _rebuild(tmp_path, monkeypatch)
    cands = _rows(d / "candidates.jsonl")
    bank = {r["task_id"]: r for n in ("events.jsonl", "v4.jsonl") for r in _rows(d / n)}
    for e in multi:
        r = res[latest[e]]
        want_c = sorted(json.dumps(c, sort_keys=True) for c in r.candidates if c["id"] == e)
        assert sorted(json.dumps(c, sort_keys=True) for c in cands if c["id"] == e) == want_c, f"{e}: candidates are not exactly {latest[e]}'s"
        want_a = [a for a in r.admitted if a["task_id"] == e]
        assert (e in bank) == bool(want_a), e
        if want_a:
            assert bank[e] == want_a[0], f"{e}: the bank entry is not {latest[e]}'s"
    assert "li119.r1.12" not in bank and any(c["id"] == "li119.r1.12" and c["field"] == "entry" and c["reason"] == "relations: no role with an agency mix" for c in cands)


def test_rebuild_moves_a_relationless_entry_from_the_bank_to_the_candidates(tmp_path, monkeypatch):
    d, ing = _scratch_bank(tmp_path, monkeypatch)
    stale = next(c["value"] for c in _rows(d / "candidates.jsonl") if c["id"] == "li119.r1.09" and c["field"] == "entry")  # the record an older ingest admitted: roles without relations
    assert not any(x.get("agency_mix") for x in stale["roles"])
    with (d / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(stale) + "\n")
    assert "li119.r1.09" in _bank_ids(d), "premise: the bank holds r1.09"
    ing.main(["--all", "--version", "2", "--write"])
    assert "li119.r1.09" not in _bank_ids(d)
    held = [c for c in _rows(d / "candidates.jsonl") if c["id"] == "li119.r1.09" and c["field"] == "entry"]
    assert len(held) == 1 and held[0]["reason"] == "relations: no role with an agency mix"


def test_rebuilt_bank_has_no_duplicates_and_every_entry_has_relations_and_a_map_position(tmp_path, monkeypatch):
    d, _ = _rebuild(tmp_path, monkeypatch)
    ids = _bank_ids(d)
    assert len(ids) == len(set(ids)), "an event is in the bank twice"
    rows = _rows(d / "candidates.jsonl")
    assert len(rows) == len({json.dumps(c, sort_keys=True) for c in rows}), "a candidate row is duplicated"
    assert not set(ids) & {c["id"] for c in rows if c["field"] == "entry"}, "an entry is both in the bank and held as a candidate"
    for r in _rows(d / "events.jsonl"):  # the matched events; the second input set (et.*) is not matched yet and carries no domains
        assert any(x.get("agency_mix") for x in r["roles"]), r["task_id"]
        m = b.map_ready(r)
        assert m["angle"] and m["colour"] and m["radius"], r["task_id"]


def test_rebuild_is_deterministic_and_applies_review_actions_once(tmp_path, monkeypatch):
    d1, ing = _rebuild(tmp_path, monkeypatch, "one")
    first = {n: (d1 / n).read_bytes() for n in OUTS}
    ing.main(["--all", "--version", "2", "--write"])
    assert first == {n: (d1 / n).read_bytes() for n in OUTS}, "a second rebuild changed bytes"
    d2, _ = _rebuild(tmp_path, monkeypatch, "two")
    assert first == {n: (d2 / n).read_bytes() for n in OUTS}, "the rebuild depends on the bank it started from"
    for r in _rows(d1 / "events.jsonl") + _rows(d1 / "v4.jsonl"):
        rv = r["provenance"].get("review", [])
        assert len({json.dumps(x, sort_keys=True) for x in rv}) == len(rv), f"{r['task_id']}: a review correction is recorded twice"


def test_rebuild_leaves_other_entries_alone_and_writes_every_stage_report(tmp_path, monkeypatch):
    d, ing = _scratch_bank(tmp_path, monkeypatch)
    before = [r for r in _rows(d / "v4.jsonl") if r["task_id"].startswith("et.")]
    ing.main(["--all", "--version", "2", "--write"])
    assert [r for r in _rows(d / "v4.jsonl") if r["task_id"].startswith("et.")] == before
    for st in STAGES:
        assert (d / "data" / "library" / f"final_match_v2_{st}_report.json").exists(), st


# ---- the committed bank is the rebuild's output ----
def test_committed_bank_has_no_relationless_entry_and_takes_the_latest_stage():
    events = _rows(REAL["events"]) + _rows(REAL["v4"])
    ids = [r["task_id"] for r in events]
    assert len(ids) == len(set(ids))
    assert "li119.r1.09" not in ids and "li119.r1.12" not in ids
    for r in events:
        assert any(x.get("agency_mix") for x in r["roles"]), f"{r['task_id']} has no role with an agency mix"
        if r["task_id"].startswith("et."):
            continue  # the second input set awaits its own match: no domains yet
        m = b.map_ready(r)
        assert m["angle"] and m["colour"] and m["radius"], r["task_id"]
    held = {c["id"]: c["reason"] for c in _rows(REAL["candidates"]) if c["field"] == "entry"}
    assert held.get("li119.r1.09") == "relations: no role with an agency mix" and held.get("li119.r1.12") == "relations: no role with an agency mix"


# ---- T3 shortlist fine-recall probe: live music (r2.08) and classroom (r3.10) ----
def test_shortlist_v2_baseline_misses_live_music_and_classroom_fines(world, builder2):
    events, blind = world
    by_id = {e["id"]: e for e in events}
    for eid, missed in (("li119.r2.08", ("f.concert", "f.art_attending_performing")), ("li119.r3.10", ("f.class_taking",))):
        s = fm.source_from_event(by_id[eid])
        fines = {c["id"] for c in builder2.shortlist(s, blind.get(eid)) if c["level"] == "fine"}
        for fid in missed:
            assert fid not in fines, f"{eid} baseline unexpectedly offered {fid}"


def test_shortlist_downward_fine_expansion_offers_live_music_and_classroom_fines(world):
    events, blind = world
    by_id = {e["id"]: e for e in events}
    bx = fm.Builder(version=2, expand_fine_children=True)
    k = governed("finalmatch.shortlist_k")

    def fine_ids(eid):
        sl = bx.shortlist(fm.source_from_event(by_id[eid]), blind.get(eid))
        assert not any(c["id"].startswith("s.") for c in sl)
        levels = [c["level"] for c in sl]
        assert levels == sorted(levels, key=lambda l: l != "fine")
        fines = [c["id"] for c in sl if c["level"] == "fine"]
        assert len(fines) <= k
        all_ids = {c["id"] for c in sl}
        assert all(p in all_ids for fid in fines for p, _ in bx.fine_parents(fid))
        return set(fines)

    assert {"f.concert", "f.art_attending_performing"} <= fine_ids("li119.r2.08")
    assert "f.class_taking" in fine_ids("li119.r3.10")


# ---- Round 6 (247/247 coarse coverage, T1 compliance, & LI.76 domain refinement) ----
def test_round6_closes_all_coarse_domains_with_t1_compliance_and_valid_domain_refine():
    from lifeimage import domain_refine as dr
    from lifeimage.render.basemap import load_all_cards
    root = REAL["root"]
    lib = root / "data" / "library" / "li119"
    ev16 = fm.load_events(lib / "events_r1_r6_2026-12-09.jsonl")
    ev6 = fm.load_events(lib / "events_r6_2026-12-09.jsonl")
    assert len(ev6) == 60 and len(ev16) == 294
    coarse = {c["id"] for c in load_all_cards(root) if c["id"].startswith("c.")}
    covered = {d["id"] for e in ev16 for d in e.get("intended_domains", []) if d["id"].startswith("c.")}
    assert coarse <= covered and len(coarse) == 247
    for e in ev6:
        pv = e["notes"]["prevalence"]
        assert pv["cohort"] == "all" and fm.denominator_check(fm.source_from_event(e))[0] == "ok"
        assert pv["share_engaged"] >= pv["share_pure"] - 1e-9
    evs = dr.collect_events([(lib / "blind_v12_r1_r6_batch.jsonl", lib / "blind_v12_r1_r6_answers.jsonl")], min_version=5)
    assert len({e["item"] for e in evs}) == 294 and len(evs) == 297


# ---- shortlist expansion is on by default, governed, and leaves committed stage 1-3 batches valid ----
def test_builder_expands_fine_children_by_default_with_governed_constants(world):
    events, blind = world
    by_id = {e["id"]: e for e in events}
    assert (governed("finalmatch.expand_bonus"), governed("finalmatch.expand_top_coarse"), governed("finalmatch.expand_sector_fines")) == (0.6, 5, 3)
    for k in ("finalmatch.expand_bonus", "finalmatch.expand_top_coarse", "finalmatch.expand_sector_fines"):
        assert "shortlist_recall_probe_r1_r6" in GOVERNED[k]["source"]
    sl = fm.Builder(version=2).shortlist(fm.source_from_event(by_id["li119.r2.08"]), blind.get("li119.r2.08"))
    assert {"f.concert", "f.art_attending_performing"} <= {c["id"] for c in sl if c["level"] == "fine"}


def test_committed_stage1_to_3_batches_still_validate_with_expansion_on():
    from lifeimage.validate import validate_answers as v
    d = REAL["root"] / "data" / "batches" / "library"
    files = [p for st in ("stage1", "stage2", "stage3") for p in sorted(d.glob(f"final_match.v2.{st}*.jsonl"))
             if ".answers" not in p.name and "manifest" not in p.name]
    assert files
    for p in files:
        ans = p.with_name(p.name[:-len(".jsonl")] + ".answers.jsonl")
        if ans.exists():
            assert v(p.read_text().splitlines(), ans.read_text().splitlines()) == [], p.name


# ---- admission requires drawability (stage 4 finding 1) ----
STAGE4_UNDRAWABLE = ("li119.r4.27", "li119.r4.29", "li119.r5.140", "li119.r5.141")


def test_an_entry_whose_map_ready_is_incomplete_never_enters_the_bank(builder):
    """Outcome: an event whose depth fails its gate (no frequency or duration) was admitted; it must wait as a candidate naming the missing part."""
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    res = fm.ingest([s], {s["id"]: answer_for(t)})
    assert res.admitted == [], "an entry that cannot be drawn was admitted"
    c = [x for x in res.candidates if x["id"] == s["id"] and x["field"] == "entry"]
    assert len(c) == 1 and c[0]["reason"] == "depth: not drawable (map_ready incomplete: depth)"


def test_the_gate_names_every_missing_part_and_a_complete_entry_still_enters(builder2):
    ev = depth_event(0.9)
    s = fm.source_from_event(ev)
    t = builder2.task(s, blind_for(ev))
    ok = v2_answer(t, frequency={"from": "frequency", "value": {"per": "month", "typical": 2}})
    assert len(fm.ingest([s], {s["id"]: ok}).admitted) == 1
    ev = event()  # no depth notes
    s = fm.source_from_event(ev)
    res = fm.ingest([s], {s["id"]: v2_answer(builder2.task(s, blind_for(ev)))})
    assert res.admitted == [] and any(x["field"] == "entry" and x["reason"].startswith("depth: not drawable (map_ready incomplete: ") for x in res.candidates)


def test_rebuild_keeps_the_stage4_undrawable_events_out_and_removes_an_earlier_ingests_entry(tmp_path, monkeypatch):
    d, ing = _scratch_bank(tmp_path, monkeypatch)
    cand = copy.deepcopy(_rows(d / "events.jsonl")[0])  # an entry an earlier ingest wrote, without frequency or duration
    cand["task_id"] = "li119.r4.27"
    cand.pop("frequency", None)
    cand.pop("duration", None)
    with (d / "events.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(cand) + "\n")  # what an earlier ingest wrote
    ing.main(["--all", "--write"])
    ids = _bank_ids(d)
    assert not set(STAGE4_UNDRAWABLE) & set(ids), "an undrawable stage 4 entry is in the bank"
    rows = _rows(d / "candidates.jsonl")
    for i in STAGE4_UNDRAWABLE:  # r4.27's share was restated across ages at confidence 0.3 (S3), below the rarity gate, so it waits as a candidate on its rarity
        e = [c for c in rows if c["id"] == i and c["field"] == "entry"]
        want = "rarity.share_pure was not admitted" if i == "li119.r4.27" else "depth: not drawable (map_ready incomplete: "
        assert len(e) == 1 and e[0]["reason"].startswith(want), i
    for n in ("events.jsonl", "v4.jsonl"):
        assert all(all(b.map_ready(r).values()) for r in _rows(d / n)), n
    assert len(ids) == len(set(ids))


def test_a_stage6_correction_leaves_the_stage5_report_alone_and_reaches_the_bank():
    """LI.132: a review action belongs to the stage whose match it reviewed. A stage 6 correction on an event stage 5 also matched
    must not touch stage 5's own report (its record has another role name), and the rebuilt bank carries it (r7.001 ironing: a
    solo routine, producer 0.7 / participant 0.3, LI.114)."""
    sys.path.insert(0, str(fm.ROOT / "tools"))
    from final_match_report import stage_report
    _, _, _, res5, _ = stage_report("stage5")
    assert not any(r.get("reviewer") == "lead" and "stage 6" in r.get("reason", "") for e in res5.admitted if e for r in e["provenance"].get("review", []))
    bank = {json.loads(l)["id"]: json.loads(l) for l in fm.EVENTS_V4.read_text(encoding="utf-8").splitlines() if l.strip()}
    mix = sorted((m["agency"], m["weight"]) for m in bank["li119.r7.001"]["roles"][0]["agency_mix"])
    assert mix == [("participant", 0.3), ("producer", 0.7)]
