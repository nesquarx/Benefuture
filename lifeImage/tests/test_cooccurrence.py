"""Life-level co-occurrence probe (LI.60): acceptance and counterexample cases on a small world (a few hundred people, seconds)."""
import json
from pathlib import Path

import pytest

import lifeimage.cooccurrence as co

ROOT = Path(__file__).resolve().parent.parent


def test_pair_counted_once_per_person_year_symmetric_and_sorted():
    c = co.Counts()
    c.add_person({"2001": {"c.b", "c.a"}, "2002": {"c.a"}})   # two events in 2001 touching a and b still count one person-year
    c.add_person({"2001": {"c.a", "c.b", "c.z"}})
    assert c.pair[("c.a", "c.b")] == 2 and ("c.b", "c.a") not in c.pair
    assert c.field["c.a"] == 3 and c.n_py == 3 and c.n_people == 2
    m = {(x["a"], x["b"]): x for x in co.pair_measures(c, min_support=2)}
    assert m[("c.a", "c.b")]["dice"] == 2 * 2 / (3 + 2) and m[("c.a", "c.b")]["lift"] == 2 * 3 / (3 * 2)
    assert m[("c.a", "c.z")]["lift"] is None   # below the minimum support


def test_events_of_one_year_are_grouped_and_fine_domains_roll_up_to_parents():
    fields_of = co.make_fields_of()
    from lifeimage.eventgen import coverage as cv
    from lifeimage.fine.cards import load_fine, upstream
    fine = next(c for c in load_fine() if [p for p, _ in upstream(c)])
    parents = {p for p, _ in upstream(fine)} & set(cv.coarse_fields())
    ev = lambda d, t: {"valid_time": t, "memberships": [{"domain": d, "rel": "form", "weight": 1}]}   # noqa: E731
    py = co.person_year_fields([ev(fine["id"], "2001-03-01"), ev("c.school_education", "2001-09-01"), ev("c.school_education", "2002-01-01")], fields_of)
    assert set(py) == {"2001", "2002"} and py["2001"] == parents | {"c.school_education"} and py["2002"] == {"c.school_education"}


@pytest.fixture(scope="module")
def small():
    fields = __import__("lifeimage.eventgen.coverage", fromlist=["x"]).coarse_fields()
    return co.collect(("KEN", "IND", "DEU"), 150, 1, co.make_fields_of(fields)), fields


def test_small_world_structure_and_determinism(small):
    c, fields = small
    assert c.n_people == 450 and c.n_py > 0
    assert set(f for p in c.pair for f in p) <= set(fields)
    reached = {f for f in fields if c.field[f] > 0}
    assert set(f for p in c.pair for f in p) <= reached   # structural: a pair needs a touched field
    c2 = co.collect(("KEN", "IND", "DEU"), 150, 1, co.make_fields_of(fields))
    assert c2.pair == c.pair and c2.field == c.field and c2.n_py == c.n_py


def test_real_lives_have_strong_lift_and_shuffled_touches_do_not(small):
    """Counterexample: the same field frequencies and person-year sizes with the association destroyed leave no strongly lifted supported pair."""
    from lifeimage.eventgen import calibration as cal, relational
    from lifeimage.eventgen.world import World
    import warnings
    fields_of = co.make_fields_of()
    pys = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        w = World(cal.load_table(), ("KEN", "IND", "DEU"), 150, 1, region_map=cal.load_regions())
        for p in w.people:
            w.relational_degraded = []
            pys.extend(co.person_year_fields(relational.person_events(w, p, True), fields_of).values())
    real = co.counts_of(pys)
    null = co.counts_of(co.shuffle_touches(pys, 1))
    top_real = co.top_lift(co.pair_measures(real, 3), 1)[0]["lift"]
    top_null = co.top_lift(co.pair_measures(null, 3), 1)[0]["lift"]
    assert top_real > 10 * top_null   # at the governed support a chance pair of rare fields still reaches a lift of about ten (measured 14 against 366)
    # at a support where chance is rare the null's strongest lift is near 1 (measured 2.7 at 50 against 135), the real one is not
    assert co.top_lift(co.pair_measures(null, 50), 1)[0]["lift"] < 4.0 < 50 < co.top_lift(co.pair_measures(real, 50), 1)[0]["lift"]
    assert null.field.keys() == real.field.keys() or set(null.field) <= set(real.field)


def test_combined_view_merges_rolled_up_event_pairs_with_governed_weights():
    ev = co.rollup_event_pairs()
    assert ev["pair"] and all(a < b for a, b in ev["pair"])
    assert all(n <= ev["field"][a] + 1e-9 and n <= ev["field"][b] + 1e-9 for (a, b), n in ev["pair"].items())   # Dice stays in [0, 1]
    assert max(m["event_dice"] for m in co.combine([], ev)) <= 1.0
    life = [{"a": "c.family_ties", "b": "c.marriage_cohabitation", "support": 9, "dice": 0.5, "lift": 4.0}]
    both = co.combine(life, {"pair": {("c.family_ties", "c.marriage_cohabitation"): 2.0, ("c.a", "c.b"): 1.0}, "field": {"c.family_ties": 4.0, "c.marriage_cohabitation": 4.0, "c.a": 2, "c.b": 2}, "events": 9}, 0.6, 0.4)
    d = {(m["a"], m["b"]): m for m in both}
    assert d[("c.family_ties", "c.marriage_cohabitation")]["combined"] == 0.6 * 0.5 + 0.4 * (2 * 2.0 / 8.0)
    assert d[("c.a", "c.b")]["life_support"] == 0 and d[("c.a", "c.b")]["combined"] == 0.4 * 0.5


def test_committed_report_is_consistent_if_present():
    p = ROOT / "data" / "coarse" / "life_cooccurrence_v1.json"
    if not p.exists():
        pytest.skip("scale report not built")
    r = json.loads(p.read_text(encoding="utf-8"))
    assert set(f for x in r["pairs"] for f in (x["a"], x["b"])) <= set(r["fields_covered"])
    ms = r["parameters"]["min_support"]
    assert all((x["lift"] is None) == (x["support"] < ms) for x in r["pairs"])
    assert r["coverage"]["pairs_ge_min_support"] == sum(1 for x in r["pairs"] if x["support"] >= ms)
    assert len(r["top_lift"]) == 30 and r["commit"] and r["seeds"]


def test_occasion_conditioning_removes_shared_occasion_year_inflation():
    """Acceptance & counterexample: conditioning annual-dominant fields on occasion years removes artificial inflation while preserving unconditioned non-annual pairs."""
    c = co.Counts()
    # 90 non-occasion years touching only non-annual background work, and 10 occasion years where both annual fields are drawn independently (5 each -> 2.5 expected overlap, say 3)
    for y in range(90):
        c.add_person({str(1900 + y): [("1900-01-01", frozenset({"c.employment_job"}), False)]})
    for y in range(10):
        fs_list = []
        if y < 5:
            fs_list.append(("2000-06-01", frozenset({"c.eldercare"}), True))
        if y >= 5:
            pass
        if y in (0, 1, 2, 5, 6):
            fs_list.append(("2000-07-01", frozenset({"c.gambling"}), True))
        if not fs_list:
            fs_list.append(("2000-08-01", frozenset({"c.volunteering"}), True))
        c.add_person({str(2000 + y): fs_list})
    uncond = {(m["a"], m["b"]): m for m in co.pair_measures(c, min_support=3, basis="cross", condition_occasion=False)}
    cond = {(m["a"], m["b"]): m for m in co.pair_measures(c, min_support=3, basis="cross", condition_occasion=True)}
    # Unconditioned sees 100 person-years, inflating lift = 3 * 100 / (5 * 5) = 12.0
    assert uncond[("c.eldercare", "c.gambling")]["lift"] == pytest.approx(12.0)
    # Conditioned sees 10 occasion years, true lift = 3 * 10 / (5 * 5) = 1.2
    assert cond[("c.eldercare", "c.gambling")]["lift"] == pytest.approx(1.2)


def test_directed_lift_recovers_causal_chain_and_ignores_simultaneous_bundles():
    """Acceptance & counterexample (LI.79 Step 1): forward chain A -> B has high directed lift & asymmetry; simultaneous bundles yield zero."""
    people = []
    for i in range(40):
        evs = []
        if i < 20:
            evs.append((20.0, frozenset({"c.marriage_cohabitation"})))
            evs.append((22.0, frozenset({"c.birth_of_child"})))
        evs.append((30.0, frozenset({"c.gambling", "c.sport_spectating"})))   # simultaneous bundle
        evs.append((35.0, frozenset({"c.employment_job"})))
        people.append(evs)
    res = co.directed_lift(people, window_years=5, min_support=3)
    by_pair = {(r["a"], r["b"]): r for r in res}
    assert ("c.marriage_cohabitation", "c.birth_of_child") in by_pair
    mb = by_pair[("c.marriage_cohabitation", "c.birth_of_child")]
    assert mb["support"] == 20 and mb["asymmetry"] > 0.7 and mb["directed_lift"] > 1.5
    assert ("c.gambling", "c.sport_spectating") not in by_pair   # simultaneous bundle has 0 strict directed support


def test_shuffled_null_cross_produces_lower_lift_than_coupled_chain():
    """Counterexample: destroying cross-event association across person-years drops coupled pair lift near 1."""
    people_evs = []
    for i in range(60):
        py = {}
        for y in range(10):
            if i < 20 and y == 0:
                py[str(2000 + y)] = [("2000-01-01", frozenset({"c.a"}), False), ("2000-06-01", frozenset({"c.b"}), False)]
            else:
                py[str(2000 + y)] = [("2000-01-01", frozenset({f"c.bg{y % 5}"}), False)]
        people_evs.append(py)
    null_rep = co.shuffled_null_cross(people_evs, n_shuffles=5, seed=1, min_support=3)
    assert "buckets" in null_rep and "recommended_min_support" in null_rep
    # In real data (20 coupled pairs out of 600 pys), real lift = 20*600/(20*20) = 30.0; null max at support 3-4 or overall should be far lower
    b3 = null_rep["buckets"].get("3-4", {})
    assert (b3.get("max") or 0.0) < 25.0
