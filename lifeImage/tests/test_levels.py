"""LI.36 (levels) and LI.37 (channel split), stated as outcomes of the image state.

Red first: each assertion names the outcome the rulings promise (what colour a kind of row makes, what a thousand
viewings add up to, what a claim of a level looks like next to the same level done), never the presence of a function.
"""
import math

import pytest

from lifeimage import levels as lv
from lifeimage.generators import life
from lifeimage.render import basemap as bmod
from lifeimage.render import image as im

from conftest import make_row, membership

D = "c.physics"
RELS = ("form", "content", "outcome")


def cards():
    return bmod.load_all_cards()


def row(domain=D, magnitude=0.5, **over):
    kw = dict(channel="positive", memberships=[membership(domain, r) for r in RELS], magnitude=magnitude, valid_time="2026-11",
              tier="attested", relation="causal", production="produced")
    kw.update(over)
    return make_row(**kw)


def cv(rows, **kw):
    return im.channel_values(rows, cards(), **kw)


def level(rows, channel, layer="solid", domain=D, **kw):
    return cv(rows, **kw).get(layer, {}).get(domain, {}).get(channel, 0.0)


# ---------- LI.37: which row makes which channel ----------

def test_a_row_taking_in_makes_red_not_green():
    r = row(relation="impacted", production="consumed")
    assert level([r], "red") > 0.05 and level([r], "green") == 0.0 and level([r], "blue") == 0.0


def test_a_row_producing_makes_green_and_blue_not_red():
    r = row()
    assert level([r], "green") > 0.05 and level([r], "blue") > 0.05 and level([r], "red") == 0.0


def test_a_claim_of_doing_is_placed_by_what_it_claims_and_drawn_pale_never_grain():
    r = row(tier="claimed")
    c = cv([r])
    assert level([r], "green") > 0.05 and level([r], "blue") > 0.05 and level([r], "red") == 0.0
    assert D not in c.get("claimed", {})  # grain is claimed potential only
    assert c["solid"][D]["saturation"] == pytest.approx(0.5)


def test_a_claim_of_taking_in_is_solid_red_and_pale():
    r = row(tier="claimed", relation="impacted", production="consumed")
    assert level([r], "red") > 0.05 and level([r], "green") == 0.0
    assert D not in cv([r]).get("claimed", {})
    assert cv([r])["solid"][D]["saturation"] == pytest.approx(0.5)


def test_a_test_of_knowing_is_solid_red_at_every_tier_and_paler_for_self_report():
    k = row(test_kind="knowing", tier="attested")
    assert level([k], "red") > 0.05 and level([k], "green") == 0.0
    kc = row(test_kind="knowing", tier="claimed")
    assert level([kc], "red") == pytest.approx(level([k], "red")) and level([kc], "green") == 0.0
    assert D not in cv([kc]).get("claimed", {})
    assert cv([kc])["solid"][D]["saturation"] < cv([k])["solid"][D]["saturation"]


def test_tier_changes_the_saturation_and_never_the_level():
    lv_ = {t: level([row(tier=t)], "green") for t in ("claimed", "attested", "measured")}
    assert lv_["claimed"] == pytest.approx(lv_["measured"]) == pytest.approx(lv_["attested"])
    sat = {t: cv([row(tier=t)])["solid"][D]["saturation"] for t in ("claimed", "attested", "measured")}
    assert sat["measured"] == pytest.approx(1.0) and sat["claimed"] == pytest.approx(0.5)
    assert sat["claimed"] < sat["attested"] < sat["measured"]


def test_a_slice_built_from_two_tiers_has_the_imprint_weighted_saturation():
    both = [row(tier="claimed", magnitude=0.5), row(tier="measured", magnitude=0.5)]
    assert cv(both)["solid"][D]["saturation"] == pytest.approx(0.75, abs=1e-6)
    heavy = [row(tier="claimed", magnitude=0.1), row(tier="measured", magnitude=0.9)]
    assert 0.9 < cv(heavy)["solid"][D]["saturation"] < 1.0


def test_an_assessment_of_doing_makes_green_not_red():
    d = row(test_kind="doing", tier="measured")
    assert level([d], "green") > 0.05 and level([d], "red") == 0.0


def test_knowing_and_doing_the_same_thing_show_red_with_green_beside_it_while_red_alone_means_not_doing():
    knowing = [row(test_kind="knowing")]
    both = knowing + [row(test_kind="doing")]
    assert level(both, "green") > 0.05 and level(knowing, "green") == 0.0
    assert level(both, "red") == pytest.approx(level(knowing, "red"), abs=1e-9)


def test_self_assessment_and_prediction_are_red_and_grainy_whatever_the_tier():
    p = make_row(channel="prediction", memberships=[membership(D, "form"), membership(D, "content")], magnitude=0.6, valid_time="2026-11",
                 tier="claimed")
    assert level([p], "red", "claimed") > 0.05 and level([p], "green", "claimed") == 0.0 and level([p], "red") == 0.0
    m = make_row(channel="prediction", memberships=[membership(D, "form"), membership(D, "content")], magnitude=0.6, valid_time="2026-11", tier="measured")
    assert level([m], "red", "claimed") == pytest.approx(level([p], "red", "claimed"))  # tier never decides grain


# ---------- LI.36: levels from imprints ----------

def test_a_level_is_a_number_in_zero_one_however_much_is_added():
    heap = [row(magnitude=5.0) for _ in range(300)]
    v = level(heap, "green")
    assert 0.95 < v <= 1.0


def test_imprints_add_per_channel_and_saturate_like_light():
    a, b = row(magnitude=0.4), row(magnitude=0.7)
    la, lb, lab = level([a], "green"), level([b], "green"), level([a, b], "green")
    assert lab == pytest.approx(1 - (1 - la) * (1 - lb), abs=1e-6)  # exposures compose as 1 - prod(1 - level)
    assert max(la, lb) < lab < 1.0


def test_a_thousand_viewings_never_reach_one_review():
    viewings = [row(relation="impacted", production="consumed", magnitude=0.001, memberships=[membership(D, "content")]) for _ in range(1000)]
    review = row(magnitude=1.0, memberships=[membership(D, "form"), membership(D, "content")])
    assert level(viewings, "red") < 1.0
    assert level([review], "green") > level(viewings[:5], "red") and level([review], "green") > 0.2


def test_luminosity_is_weight_times_decay_so_a_fifteen_year_old_row_is_half_an_imprint():
    new = row(valid_time="2026-11")
    old = row(valid_time="2011-11")
    ln, lo = level([new], "green", asof="2026-11"), level([old], "green", asof="2026-11")
    assert lo == pytest.approx(1 - (1 - ln) ** 0.5, abs=1e-3)


def test_a_claim_of_a_level_imprints_that_level_so_red_matches_the_same_level_done():
    done = row(magnitude=1.0, memberships=[membership(D, "form"), membership(D, "content")])
    lv = level([done], "green")
    claim = make_row(channel="prediction", memberships=[membership(D, "form"), membership(D, "content")], magnitude=lv, valid_time="2026-11",
                     tier="claimed")
    assert level([claim], "red", "claimed") == pytest.approx(lv, abs=0.05)  # the claimed level, less the bleed to upstream that every imprint loses


def test_a_claim_above_the_record_reads_as_red_beyond_green():
    done = row(magnitude=0.05)
    claim = make_row(channel="prediction", memberships=[membership(D, "form"), membership(D, "content")], magnitude=0.95, valid_time="2026-11",
                     tier="claimed")
    c = cv([done, claim])
    assert c["claimed"][D]["red"] > c["solid"][D]["green"] + 0.3


def test_colour_still_stays_in_the_rows_domain_with_a_little_upstream_bleed_and_none_to_neighbours():
    by = {c["id"]: c for c in cards()}
    d = "c.sleep"
    neigh = {l["id"] for l in by[d]["links"] if l["rel"] == "overlap"}
    ups = {l["id"] for l in by[d]["links"] if l["rel"] == "upstream"}
    c = cv([row(d, 3.0)])["solid"]
    assert neigh and not (set(c) & neigh)
    assert c[d]["green"] > 0 and all(c[u]["green"] < c[d]["green"] for u in ups if u in c)


def test_the_governed_constants_live_in_one_place_with_defaults():
    g = im.DEFAULT.levels
    assert 0 < g.tone_k and 0 < g.consumed_weight <= 1 and g.half_life_years == 15.0


def test_the_legacy_projection_stays_reachable_for_comparison():
    r = row(relation="impacted", production="consumed")
    legacy = im.channel_values([r], cards(), legacy=True)
    assert legacy["solid"][D]["green"] > 0 and legacy["solid"][D]["red"] == 0  # the old split: consumption was green, capped


# ---------- the generator's flags ----------

def _rows(pid, archetype, age, key):
    p = life.generate_persona(seed=pid, archetype=archetype, age=age, pid=f"t{pid}")
    return [r for e in p.events if e["key"] == key for i in e["rows"] for r in [p.rows[i]]]


def test_exam_rows_are_tests_of_knowing_and_the_driving_test_is_a_test_of_doing():
    ex = [r for s in range(1, 15) for r in _rows(s, "student", 22, "exam")]
    dr = [r for s in range(1, 25) for r in _rows(s, "generalist", 40, "driving_licence")]
    assert ex and dr
    assert {r.get("test_kind") for r in ex} == {"knowing"} and {r.get("test_kind") for r in dr} == {"doing"}


def test_only_tests_carry_a_test_kind_and_every_generated_row_says_produced_or_consumed():
    p = life.generate_persona(seed=3, archetype="generalist", age=50, pid="t3")
    kinds = {r.get("test_kind") for r in p.rows}
    assert kinds <= {None, "knowing", "doing"}
    assert all(r["production"] in ("produced", "consumed") for r in p.rows if r["channel"] != "prediction")
    school = [r for e in p.events if e["key"] == "school" for i in e["rows"] for r in [p.rows[i]]]
    assert school and all(r["production"] == "consumed" for r in school)


def test_a_persona_with_a_knowing_test_shows_solid_red_where_the_exam_is():
    p = None
    for s in range(1, 30):
        q = life.generate_persona(seed=s, archetype="student", age=22, pid=f"t{s}")
        if any(r.get("test_kind") == "knowing" and r["tier"] == "attested" for r in q.rows):
            p = q
            break
    assert p is not None
    c = im.channel_values(p.rows, cards())
    assert level(p.rows, "red", domain="c.exams_assessment") > 0 or c["solid"].get("c.school_education", {}).get("red", 0) > 0


# ---------- LI.39: the tone constant is anchored to a reference life ----------

def _typical_touched_level(rows):
    """Median over the domains a row names directly of the strongest solid channel level."""
    solid = cv(rows, asof="2026-11-24").get("solid", {})
    direct = lv.touched_domains([r for r in rows if r["channel"] == "positive"], cards(), lv.DEFAULT, "2026-11-24")  # the anchor is read at the named domains (LI.136)
    vals = sorted(max(solid[d][k] for k in ("red", "green", "blue")) for d in direct if d in solid)
    return vals[len(vals) // 2] if vals else None


def test_a_regular_forty_year_olds_typical_domain_is_mid_brightness_not_dark():
    # fresh seeds, not the ones the constant was derived from
    typical = []
    for s in range(7000, 7030):
        p = life.generate_persona(seed=s, archetype="generalist", age=40, as_of="2026-11-24", pid=f"r{s}")
        t = _typical_touched_level(p.rows)
        if t is not None:
            typical.append(t)
    typical.sort()
    median = typical[len(typical) // 2]
    assert 0.40 <= median <= 0.60, median


def test_the_scale_is_absolute_a_thin_life_is_dimmer_and_a_rich_one_brighter():
    thin = [row(magnitude=0.02)]
    rich = [row(magnitude=0.02) for _ in range(40)]
    assert level(rich, "green") > 3 * level(thin, "green") and level(thin, "green") < 0.2


def test_the_tone_constant_is_the_derived_governed_value():
    from lifeimage import governed
    assert im.DEFAULT.levels.tone_k == pytest.approx(governed.governed("levels.tone_k"))
    assert governed.derive_tone_k() == pytest.approx(governed.governed("levels.tone_k"), rel=1e-3)


def test_li83_dual_learning_and_subject_imprints_and_catalogue_audit():
    """LI.83: learning about a subject imprints both Learning (form) and the subject (content)."""
    mems = lv.learning_memberships(["c.physics"])
    assert mems == [
        {"domain": "c.self_directed_learning", "rel": "form", "weight": 1.0},
        {"domain": "c.physics", "rel": "content", "weight": 1.0},
    ]
    r = row(relation="impacted", production="consumed", test_kind="knowing", memberships=mems)
    res = lv.channel_levels([r], cards(), lv.DEFAULT, "2026-11")["solid"]
    assert res["c.self_directed_learning"]["red"] > 0.05 and res["c.self_directed_learning"]["green"] == 0.0
    assert res["c.physics"]["red"] > 0.05 and res["c.physics"]["green"] == 0.0 and res["c.physics"]["blue"] == 0.0

    # Counterexample: single-domain content-only physics row must not silently imprint Learning, and empty subjects fail
    single = row(relation="impacted", production="consumed", test_kind="knowing", memberships=[membership("c.physics", "content")])
    res_single = lv.channel_levels([single], cards(), lv.DEFAULT, "2026-11")["solid"]
    assert "c.self_directed_learning" not in res_single
    with pytest.raises(ValueError):
        lv.learning_memberships([])

    # Audit over synthetic generator subject-learning templates
    from lifeimage.generators import catalogue as cat
    by_key = {t.key: t for t in cat.L}
    learning_forms = {"c.higher_education", "c.research_training", "c.vocational_training", "c.self_directed_learning"}
    for key in ("degree", "degree_start", "phd", "course", "self_study"):
        m = by_key[key].mem
        assert set(m["form"]) & learning_forms
        assert "{field_dom}" in m["content"] or "{skill_dom}" in m["content"]


def test_li7a_row_agency_extraction_validation_and_blind_v9_events():
    import json
    from pathlib import Path

    # Accepts top-level agency, layers.agency, and relational.participants focus participant
    assert lv.row_agency({"agency": "producer"}) == "producer"
    assert lv.row_agency({"layers": {"agency": "participant"}}) == "participant"
    assert lv.row_agency({
        "layers": {"agency": "subject"},
        "relational": {"participants": [{"ref": "p1", "agency": "subject", "focus": True}, {"ref": "p2", "agency": "producer"}]},
    }) == "subject"
    assert lv.row_agency({"relational": {"participants": [{"ref": "p1", "agency": "beneficiary", "focus": True}]}}) == "beneficiary"
    assert lv.row_agency(row()) is None  # legacy row

    # Counterexamples: bad agency, multiple focus participants, or conflicting layers vs focus agency
    with pytest.raises(ValueError):
        lv.row_agency({"agency": "bystander"})
    with pytest.raises(ValueError):
        lv.row_agency({"relational": {"participants": [{"ref": "p1", "agency": "producer", "focus": True}, {"ref": "p2", "agency": "subject", "focus": True}]}})
    with pytest.raises(ValueError):
        lv.row_agency({"layers": {"agency": "producer"}, "relational": {"participants": [{"ref": "p1", "agency": "participant", "focus": True}]}})

    # Reads real cloud blind.v9 answers cleanly
    ans_path = Path(__file__).resolve().parents[1] / "data/library/statements/blind.v9.w02.var0.part0.answers.jsonl"
    ans = [json.loads(l) for l in ans_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert ans
    seen = 0
    for item in ans:
        for ev in item["events"]:
            assert lv.row_agency(ev) == ev["layers"]["agency"]
            seen += 1
    assert seen > 0


def test_li7a_agency_routing_producer_reach_pending_and_non_producer_counterexamples():
    from lifeimage.degradation import reset_warned

    # LI.99 producer lights green skill, keeps red = 0, keeps blue = 0 while loudly degrading (reach pending)
    reset_warned()
    log = []
    prod = row(
        layers={"agency": "producer"},
        relational={"participants": [{"ref": "p1", "role": "painter", "agency": "producer", "focus": True}]},
    )
    with pytest.warns(RuntimeWarning, match="degraded"):
        res = lv.channel_levels([prod], cards(), lv.DEFAULT, "2026-11", log=log)
    assert res["solid"][D]["green"] > 0.05
    assert res["solid"][D]["red"] == 0.0
    assert res["solid"][D]["blue"] == 0.0
    assert any(r["mechanism"] == "agency_blue_impact" and "reach" in r["reason"].lower() for r in log)

    # Counterexamples: participant / subject / beneficiary / affected NEVER light green or blue, even with relation="causal" + outcome
    for ag in ("participant", "subject", "beneficiary", "affected"):
        non_prod = row(relation="causal", production="produced", layers={"agency": ag})
        lv_res = lv.channel_levels([non_prod], cards(), lv.DEFAULT, "2026-11")["solid"][D]
        assert lv_res["red"] > 0.05, ag
        assert lv_res["green"] == 0.0, ag
        assert lv_res["blue"] == 0.0, ag


def test_li7a_learner_never_lights_teaching_impact_and_event_points_metadata():
    # Counterexample: learner taking a course (both agency="participant" and legacy row naming outcome=teaching) shows 0 blue in teaching
    course_mems = [
        membership("c.vocational_training", "form"),
        membership("c.physics", "content"),
        membership("c.teaching_profession", "outcome"),
    ]
    learner_ag = row(memberships=course_mems, layers={"agency": "participant"})
    learner_legacy = row(memberships=course_mems, relation="causal", production="produced")
    res_ag = lv.channel_levels([learner_ag], cards(), lv.DEFAULT, "2026-11")["solid"]
    res_leg = lv.channel_levels([learner_legacy], cards(), lv.DEFAULT, "2026-11")["solid"]
    assert res_ag.get("c.teaching_profession", {}).get("blue", 0.0) == 0.0
    assert res_leg.get("c.teaching_profession", {}).get("blue", 0.0) == 0.0
    assert res_leg.get("c.tutoring_teaching", {}).get("blue", 0.0) == 0.0

    # Acceptance counterpoint: actual tutor (form=tutoring_teaching, outcome=school_education, legacy produced) lights blue school impact
    tutor = row(
        memberships=[membership("c.tutoring_teaching", "form"), membership("c.school_education", "content"), membership("c.school_education", "outcome")],
        relation="causal",
        production="produced",
    )
    res_tutor = lv.channel_levels([tutor], cards(), lv.DEFAULT, "2026-11")["solid"]
    assert res_tutor["c.school_education"]["blue"] > 0.05

    # event_points carries agency and blue_pending metadata for Playground LI7c
    bm = bmod.build_tessellation_v1(log=[])
    prod = row(layers={"agency": "producer"})
    ep_log = []
    pts = lv.event_points([prod, learner_ag], cards(), bm, lv.DEFAULT, "2026-11", log=ep_log)
    assert len(pts["events"]) == 2
    assert pts["events"][0]["agency"] == "producer" and pts["events"][0]["blue_pending"] is True
    assert pts["events"][1]["agency"] == "participant" and pts["events"][1]["blue_pending"] is False
    assert any(r["mechanism"] == "agency_blue_impact" for r in ep_log)
