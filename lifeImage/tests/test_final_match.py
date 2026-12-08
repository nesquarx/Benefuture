"""LI.122 final matcher probes: the only step that reads rarity research notes creates bank v4 values, admitted only at or above the floor (LI.121), and proposes domains the map may grow by.

Outcome tests, run red on the baseline (a stub that matches nothing, accepts any answer, lists every domain with the intended ones first, and promotes any single proposal): the baseline leaves the bank with 0
map-complete entries, accepts an id outside the shortlist, reveals the generator's intent by position and promotes on one say-so. The generator's `intended_domains` are the generator's intent, not gold."""
import copy
import hashlib
import json

import pytest

from lifeimage import bank_v4 as b
from lifeimage import final_match as fm
from lifeimage.governed import governed
from lifeimage.validate import ValidationError

V3 = b.load(b.V3)
FLOOR = b.admit_floor()
SOURCED = [e for e in V3 if e["prevalence"]["confidence"] >= FLOOR]  # the v3 entries whose rarity input already clears the floor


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
    srcs = [fm.source_from_entry(b.migrate_v3(e)) for e in SOURCED[:3]]
    before = b.map_ready_counts([b.migrate_v3(e) for e in SOURCED[:3]])["complete"]
    assert before == 0
    mains = {}
    for s in srcs:
        t = builder.task(s)
        mains[s["id"]] = fm.validate_final_match_answer(answer_for(t), t)
    res = fm.ingest(srcs, mains)
    assert [e["task_id"] for e in res.admitted] == [s["id"] for s in srcs]
    for e in res.admitted:
        b.validate_event_type_v4(e)
        assert all(b.map_ready(e).values()) and e["provenance"]["notes"]
        assert not e["roles"][0].get("migrated") and e["roles"][0]["agency_mix"][0]["agency"] == "participant"
    assert b.map_ready_counts(res.admitted)["complete"] == 3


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
def test_below_floor_answer_never_enters_the_bank(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    res = fm.ingest([s], {s["id"]: answer_for(t, conf=0.3, rarity_conf=0.8)})
    assert res.admitted == [] and res.candidates and res.candidates[0]["field"] == "entry" and "floor" in res.candidates[0]["reason"]
    # a confident answer cannot lift a low-confidence source: the entry's confidence is capped by the notes it rests on
    low = event(1)
    low["notes"]["prevalence"]["confidence"] = 0.4
    s2 = fm.source_from_event(low)
    t2 = builder.task(s2, blind_for(low))
    res2 = fm.ingest([s2], {s2["id"]: answer_for(t2, conf=0.95)})
    assert res2.admitted == [] and "floor" in res2.candidates[0]["reason"]
    assert any(d["mechanism"].startswith("confidence cap") for d in res2.degraded)


def test_below_floor_fields_become_candidates_not_renormalised(builder):
    ev = event()
    s = fm.source_from_event(ev)
    t = builder.task(s, blind_for(ev))
    co = pick(t, "coarse", 2)
    a = answer_for(t, domains=[{"id": co[0], "channel": "doing", "weight": 0.6, "reason": "x", "confidence": 0.9},
                               {"id": co[1], "channel": "doing", "weight": 0.4, "reason": "y", "confidence": 0.3},
                               {"id": pick(t, "fine")[0], "channel": "knowing", "weight": 1, "reason": "z", "confidence": 0.9}])
    res = fm.ingest([s], {s["id"]: a})
    assert res.admitted == [] and any(c["field"] == "domains.coarse" for c in res.candidates)  # the coarse level left whole (0.6 alone is no 1): no angle, so no bank entry
    assert any(c["field"] == "entry" and "no coarse domain" in c["reason"] for c in res.candidates)
    a2 = answer_for(t, domains=[{"id": co[0], "channel": "doing", "weight": 1, "reason": "x", "confidence": 0.9}, {"id": pick(t, "fine", 2)[0], "channel": "knowing", "weight": 0.5, "reason": "y", "confidence": 0.9},
                                {"id": pick(t, "fine", 2)[1], "channel": "knowing", "weight": 0.5, "reason": "z", "confidence": 0.3}])
    res3 = fm.ingest([s], {s["id"]: a2})
    assert len(res3.admitted) == 1 and [d["id"] for d in res3.admitted[0]["domains"]] == [co[0]]  # the fine level left whole: angle only, never renormalised
    assert any(c["field"] == "domains.fine" for c in res3.candidates) and b.map_ready(res3.admitted[0]) == {"angle": False, "colour": False, "radius": True, "depth": False}
    # a rarity figure below the floor leaves the entry (no radius input without share_pure): the entry is a candidate
    res2 = fm.ingest([s], {s["id"]: answer_for(t, rarity_conf=0.2)})
    assert res2.admitted == [] and any("share_pure" in c["reason"] for c in res2.candidates)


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
    assert res.admitted == [] and any("check variant" in c["reason"] for c in res.candidates)  # the coarse domain the check did not give is unconfirmed: no angle left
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


# ---- version 2 (lead review of stage 1: purchase mix leak, sectors at coarse, missing fine; author: fine first, coarse follows) ----
@pytest.fixture(scope="module")
def builder2():
    return fm.Builder(version=2)


def v2_task(builder2, ev=None):
    ev = ev or event()
    return builder2.task(fm.source_from_event(ev), blind_for(ev))


def fine_answer(task, n=1, **over):
    """A valid v2 answer: `n` fine entries (weights equal), no coarse entry."""
    fines = pick(task, "fine", n)
    a = answer_for(task, domains=[{"id": f, "channel": "doing", "weight": 1 / n, "reason": "the act", "confidence": 0.7} for f in fines], prompt_version=2)
    a.update(over)
    return a


def sector_entry(builder):
    c = next(c for c in builder.cards if c["id"].startswith("s."))
    return {"id": c["id"], "label": c["label"], "level": "coarse", "parent": None, "description": ""}


def test_v1_answer_with_beneficiary_on_a_class_passes_v1_but_the_v2_prompt_carries_the_rule():
    v1, v2 = fm.read_prefix(version=1), fm.read_prefix(version=2)
    assert "beneficiary" in v1 and "exchange" not in v1.lower()  # the v1 text gave the purchase mix with no bound (the leak)
    low = " ".join(v2.lower().split())
    assert "exchange" in low and "attending a class" in low and "no beneficiary" in low and "received" in low  # participation without exchange: no beneficiary unless receipt is stated
    assert "walking the family dog" in low and "producer" in low and "care" in low
    assert "no_fine_fits" in v2 and "further field" in low and len(v2) <= len(v1) * 1.2
    assert low.index("fine") < low.index("coarse", low.index("- `domains`"))  # narrow first: the domains rule names fine before coarse


def test_v2_shortlist_has_no_sector_lists_fine_first_and_v1_is_unchanged(world, builder2):
    events, blind = world
    b1 = fm.Builder(version=1)
    srcs = [fm.source_from_event(e) for e in events[:6]]
    for s in srcs:
        sl = builder2.shortlist(s, blind.get(s["id"]))
        assert not any(c["id"].startswith("s.") for c in sl)
        levels = [c["level"] for c in sl]
        assert levels == sorted(levels, key=lambda l: l != "fine")  # fine entries first
        assert all(c["parents"] for c in sl if c["level"] == "fine" and builder2.fine_parents(c["id"]))
    assert builder2.task(srcs[0], blind.get(srcs[0]["id"]))["prompt_version"] == 2 and b1.task(srcs[0], blind.get(srcs[0]["id"]))["prompt_version"] == 1


def test_v2_validator_rejects_a_sector_at_the_coarse_level_and_v1_accepts_it(builder2):
    t = v2_task(builder2)
    sec = sector_entry(builder2)
    t["input"]["shortlist"].append(sec)
    a = fine_answer(t)
    a["domains"].append({"id": sec["id"], "channel": "doing", "weight": 0.2, "reason": "x", "confidence": 0.7})
    with pytest.raises(ValidationError, match="sector"):
        fm.validate_final_match_answer(a, t)
    a1 = answer_for(t, domains=[{"id": sec["id"], "channel": "doing", "weight": 1, "reason": "x", "confidence": 0.7},
                                {"id": pick(t, "fine")[0], "channel": "doing", "weight": 1, "reason": "y", "confidence": 0.7}])
    t1 = copy.deepcopy(t)
    t1["prompt_version"] = 1
    fm.validate_final_match_answer(a1, t1)  # v1 keeps working


def test_v2_validator_requires_a_fine_domain_or_a_stated_reason(builder2):
    t = v2_task(builder2)
    co = pick(t, "coarse")[0]
    only = [{"id": co, "channel": "doing", "weight": 1, "reason": "x", "confidence": 0.7}]
    none_fine = fine_answer(t, domains=only)
    assert any(c["level"] == "fine" for c in t["input"]["shortlist"])
    with pytest.raises(ValidationError, match="fine"):
        fm.validate_final_match_answer(none_fine, t)
    fm.validate_final_match_answer(dict(none_fine, no_fine_fits=True, no_fine_reason="no fine domain names the cooking"), t)
    with pytest.raises(ValidationError, match="reason"):
        fm.validate_final_match_answer(dict(none_fine, no_fine_fits=True), t)
    with pytest.raises(ValidationError, match="no_fine_fits"):  # contradiction: a fine entry and the claim that none fits
        fm.validate_final_match_answer(fine_answer(t, no_fine_fits=True, no_fine_reason="none"), t)
    t1 = copy.deepcopy(t)
    t1["prompt_version"] = 1
    a1 = answer_for(t, domains=only)
    fm.validate_final_match_answer(a1, t1)  # v1 accepts a missing fine level
    t["input"]["shortlist"] = [c for c in t["input"]["shortlist"] if c["level"] == "coarse"]
    fm.validate_final_match_answer(dict(none_fine), t)  # no fine candidate on the shortlist: nothing is owed


def test_v1_answer_whose_coarse_level_disagrees_with_its_fines_parents_is_flagged(builder):
    t = builder.task(fm.source_from_event(event()), blind_for(event()))
    a = answer_for(t)
    fine = a["domains"][1]["id"]
    parents = [p for p, _ in builder.fine_parents(fine)] if hasattr(builder, "fine_parents") else []
    assert parents, "the chosen fine domain has a coarse parent"
    stray = next(c["id"] for c in t["input"]["shortlist"] if c["level"] == "coarse" and c["id"] not in parents)
    a["domains"][0]["id"] = stray
    fm.validate_final_match_answer(a, t)  # v1 accepts it: the levels are chosen independently
    d = fm.coarse_disagreement(a, builder.fine_parents)
    assert d["extra"] == [stray] and set(d["missing"]) == set(parents)
    a["domains"][0]["id"] = parents[0]
    assert fm.coarse_disagreement(a, builder.fine_parents)["extra"] == []


def test_v2_coarse_equals_the_fines_parents_plus_justified_extras(builder2):
    t = v2_task(builder2)
    fines = pick(t, "fine", 2)
    sl = {c["id"]: c for c in t["input"]["shortlist"]}
    a = fine_answer(t, n=2)
    fm.validate_final_match_answer(a, t)
    ex = fm.expand_answer(a, t)
    coarse = [d for d in ex["domains"] if not d["id"].startswith("f.")]
    want = {p["id"] for f in fines for p in sl[f]["parents"]}
    assert {d["id"] for d in coarse} <= want and want <= {d["id"] for d in coarse} or len(coarse) == governed("finalmatch.max_domains")
    assert abs(sum(d["weight"] for d in coarse) - 1) < 1e-9 and sum(d["weight"] for d in ex["domains"] if d["id"].startswith("f.")) == pytest.approx(1)
    assert fm.expand_answer(a, t) == ex  # deterministic
    only = next(c["id"] for c in t["input"]["shortlist"] if c["level"] == "coarse" and c["id"] not in want)
    b2 = fine_answer(t, n=2)
    b2["domains"].append({"id": only, "channel": "doing", "weight": 0.25, "reason": "x", "confidence": 0.7})
    fm.validate_final_match_answer(b2, t)
    ex2 = fm.expand_answer(b2, t)
    cw = {d["id"]: d["weight"] for d in ex2["domains"] if not d["id"].startswith("f.")}
    assert cw[only] == pytest.approx(0.25) and sum(cw.values()) == pytest.approx(1) and set(cw) - {only} <= want
    par = sorted(p["id"] for p in sl[fines[0]]["parents"])[0]
    t["input"]["shortlist"].append({"id": par, "label": par, "level": "coarse", "parent": None, "description": ""})
    dup = fine_answer(t, n=1)
    dup["domains"].append({"id": par, "channel": "doing", "weight": 0.2, "reason": "x", "confidence": 0.7})
    with pytest.raises(ValidationError, match="follow from"):
        fm.validate_final_match_answer(dup, t)
    assert {d["id"] for d in fm.expand_answer(fine_answer(t, n=2), t)["domains"] if not d["id"].startswith("f.")} >= {fm.derive_coarse(fine_answer(t, n=2), t["input"]["shortlist"])[0]["id"]}  # the derived parents are always present
    # a v1-shaped coarse level missing a chosen fine's parent is flagged as missing (and an answer cannot omit a parent in v2: the expansion adds it)
    v1a = answer_for(t)
    assert fm.coarse_disagreement(v1a, builder2.fine_parents)["missing"], "the stray coarse level misses the fine domain's parent"


def test_stage1_v2_batches_are_built_and_deterministic(world):
    import pathlib
    events, blind = world
    main = fm.STAGE_DIR / "final_match.v2.stage1.jsonl"
    assert main.exists(), "v2 stage-1 batches are not written (tools/build_final_match_batches.py --stage stage1 --n 10 --version 2)"
    m = [json.loads(l) for l in pathlib.Path(main).read_text().splitlines()]
    assert m[0]["prompt_version"] == 2 and m[0]["prefix"] == fm.read_prefix(version=2) and len(m) - 1 == 10
    assert all(t["prompt_version"] == 2 for t in m[1:]) and not any(c["id"].startswith("s.") for t in m[1:] for c in t["input"]["shortlist"])
    b2 = fm.Builder(version=2)
    chosen = fm.select_stage([fm.source_from_event(e) for e in events], b2, 10)
    tasks = [b2.task(s, blind.get(s["id"]), 0) for s in chosen]
    assert [t["input_hash"] for t in m[1:]] == [t["input_hash"] for t in tasks]
    assert main.read_text() == "\n".join(fm.batch_lines(tasks, version=2)) + "\n"
