"""Event depth (LI.82): calibrator, schema fields, per-domain profiles, generators. Acceptance and counterexample tests."""
import copy
import json
from pathlib import Path

import pytest

from lifeimage import depth as D
from lifeimage.governed import GOVERNED, governed
from lifeimage.validate import ValidationError, validate_evidence

ROOT = Path(__file__).resolve().parents[1]


def _ev(text, **kw):
    return D.event_depth(text, **kw)


# ---- calibrator acceptance and counterexamples ----

def test_preschool_learning_event_gets_low_depth_stated():
    r = _ev("A four-year-old learns the colours at preschool.")
    assert r["basis"] == "stated" and r["depth"] <= 0.15


def test_discovered_a_new_research_event_gets_high_depth_stated():
    r = _ev("A researcher discovers a new species of beetle in a canopy survey.")
    assert r["basis"] == "stated" and r["depth"] >= 0.9


def test_child_discovering_something_new_stays_shallow():
    """Counterexample: a frontier word does not lift a school-stage event to the rim."""
    r = _ev("A first-grade pupil discovers a new way to sort buttons.")
    assert r["depth"] < 0.4


def test_depth_rises_along_the_education_ladder():
    ladder = ["A toddler plays at nursery.", "A pupil learns to read in primary school.", "A teenager studies algebra in secondary school.",
              "An undergraduate studies mechanics.", "A master's student models a beam.", "A doctoral student defends her thesis."]
    ds = [_ev(t)["depth"] for t in ladder]
    assert ds == sorted(ds) and ds[0] < 0.15 and ds[-1] >= 0.7


def test_no_evidence_is_default_loudly_and_never_stated():
    r = _ev("Buys a loaf of bread at the corner shop.")
    assert r["basis"] == "default" and r["depth"] == governed("depth.default")
    assert r["evidence"] == []


def test_only_indirect_evidence_is_derived_not_stated():
    r = _ev("Brushes her teeth before bed.", extreme="trivial")
    assert r["basis"] == "derived" and r["depth"] < 0.3
    r = _ev("Wins a gold-standard prize", extreme="peak")
    assert r["basis"] in ("stated", "derived")


def test_default_never_masquerades_as_stated():
    for t in ["Walks to the station.", "Cooks rice for dinner.", "Reads the evening paper."]:
        r = _ev(t)
        assert r["basis"] == "default"
    with pytest.raises(ValueError):
        D.check_depth(0.3, "stated", evidence=[])   # stated needs evidence
    with pytest.raises(ValueError):
        D.check_depth(0.7, "default")               # default must equal the governed default


def test_deterministic():
    t = "A senior engineer pioneers a new method for weld inspection."
    assert _ev(t) == _ev(t)


def test_all_depth_anchors_are_governed_and_in_unit_interval():
    names = [n for n in GOVERNED if n.startswith("depth.anchor.")]
    assert len(names) >= 12
    assert all(0.0 <= governed(n) <= 1.0 and GOVERNED[n]["source"] for n in names)
    assert 0.0 < governed("depth.default") < 1.0 and governed("depth.min_support") >= 2


# ---- schema and validator ----

def _row():
    from lifeimage.eventgen import events as ev
    import datetime as dt
    return ev.make_row("person:x", "KEN", "preschool", dt.date(2000, 1, 1), 4.0, "ev:x-01")


def test_evidence_schema_accepts_optional_depth_and_stays_backward_compatible():
    r = _row()
    r2 = {k: v for k, v in r.items() if k not in ("depth", "depth_basis")}
    validate_evidence(r2, allow_negative=True, membership_rels={"form", "content", "outcome", "setting"})  # old rows still pass
    r3 = {**r2, "depth": 0.2, "depth_basis": "stated"}
    validate_evidence(r3, allow_negative=True, membership_rels={"form", "content", "outcome", "setting"})


def test_evidence_schema_rejects_bad_depth():
    r = {k: v for k, v in _row().items() if k not in ("depth", "depth_basis")}
    rels = {"form", "content", "outcome", "setting"}
    for bad in ({"depth": 1.2, "depth_basis": "stated"}, {"depth": -0.1, "depth_basis": "stated"}, {"depth": 0.4, "depth_basis": "guess"},
                {"depth": 0.4}, {"depth_basis": "stated"}):
        with pytest.raises((ValidationError, ValueError, Exception)):
            validate_evidence({**r, **bad}, allow_negative=True, membership_rels=rels)


def test_catalogue_checker_allows_optional_depth_keys():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    import check_event_catalogue as c
    rows = [json.loads(l) for l in open(ROOT / "data/events/catalogue_v1.jsonl")][:5]
    rows = [{**r, "depth": 0.3, "depth_basis": "default"} for r in rows]
    assert not [p for p in c.schema_problems(rows) if p.startswith("keys")]


# ---- profiles ----

def _items(domain, depths, basis="stated"):
    return [([domain], d, basis) for d in depths]


def test_newtonian_like_learning_domain_ends_before_the_rim():
    """Mechanics is learnt from childhood to PhD and almost never discovered anew: the 95th percentile sits below the rim."""
    ds = [0.12, 0.2, 0.3, 0.3, 0.38, 0.45, 0.45, 0.45, 0.55, 0.6, 0.6, 0.75, 0.3, 0.45, 0.2, 0.38]
    p = D.build_profiles(_items("c.mechanics", ds), min_support=8)["domains"]["c.mechanics"]
    assert p["quantiles"]["95"] < 0.9 and p["r_max"] < 0.9 and p["r_min"] > 0.0


def test_domain_with_frontier_events_reaches_the_rim():
    ds = [0.3, 0.45, 0.6, 0.75, 0.93, 0.93, 0.93, 0.93, 0.6, 0.75]
    p = D.build_profiles(_items("c.research", ds), min_support=8)["domains"]["c.research"]
    assert p["quantiles"]["95"] > 0.9 and p["r_max"] >= 0.9


def test_domain_with_too_little_support_gets_no_profile_and_is_listed():
    out = D.build_profiles(_items("c.thin", [0.3, 0.4, 0.5]), min_support=8)
    assert "c.thin" not in out["domains"]
    assert any(r["domain"] == "c.thin" and r["n"] == 3 for r in out["no_profile"])


def test_default_basis_events_do_not_count_as_support():
    items = _items("c.mostly_default", [0.3] * 40, basis="default") + _items("c.mostly_default", [0.2, 0.3], basis="derived")
    out = D.build_profiles(items, min_support=8)
    assert "c.mostly_default" not in out["domains"]
    row = [r for r in out["no_profile"] if r["domain"] == "c.mostly_default"][0]
    assert row["n"] == 2 and row["n_default"] == 40


def test_shape_fit_diamond_vs_dual_bell():
    import random
    rng = random.Random(7)
    tri = [rng.triangular(0.2, 0.8, 0.45) for _ in range(300)]
    two = [min(1, max(0, rng.gauss(0.15, 0.04))) for _ in range(150)] + [min(1, max(0, rng.gauss(0.8, 0.05))) for _ in range(150)]
    assert D.fit_shape(tri)["shape"] == "diamond"
    f = D.fit_shape(two)
    assert f["shape"] == "dual_bell" and len(f["params"]["mu"]) == 2 and f["params"]["mu"][0] < 0.3 < 0.65 < f["params"]["mu"][1]


def test_profile_deterministic_and_sorted():
    items = _items("c.a", [0.1 * i for i in range(1, 10)]) + _items("c.b", [0.2] * 9)
    a, b = D.build_profiles(items, min_support=8), D.build_profiles(list(reversed(items)), min_support=8)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


# ---- generators ----

def test_eventgen_rows_carry_depth_with_basis():
    r = _row()
    assert r["depth_basis"] == "stated" and r["depth"] <= 0.1   # preschool at age 4


def test_eventgen_default_kind_is_flagged_default():
    from lifeimage.eventgen import events as ev
    import datetime as dt
    r = ev.make_row("person:x", "KEN", "marriage", dt.date(2000, 1, 1), 28.0, "ev:x-02")
    assert r["depth_basis"] == "default" and r["depth"] == governed("depth.default")


def test_eventgen_work_depth_rises_with_age_and_is_derived():
    from lifeimage.eventgen import events as ev, relational  # noqa: F401  (relational registers the work kinds)
    import datetime as dt
    young = ev.make_row("person:x", "KEN", "industry_work_start", dt.date(2000, 1, 1), 18.0, "ev:x-03") if "industry_work_start" in ev.KINDS else None
    if young is None:
        pytest.skip("work kinds are registered by eventgen.relational")
    old = ev.make_row("person:x", "KEN", "industry_work_start", dt.date(2000, 1, 1), 45.0, "ev:x-04")
    assert young["depth_basis"] == old["depth_basis"] == "derived" and young["depth"] < old["depth"]


def test_wave2_rows_carry_depth_and_basis():
    from lifeimage import wave2_templates as w2
    rows = w2.generate_wave2_seeded()
    assert all(0.0 <= r["depth"] <= 1.0 and r["depth_basis"] in D.DEPTH_BASES for r in rows)
    assert all((r["depth_basis"] == "default") == (r["depth"] == governed("depth.default")) or r["depth_basis"] != "default" for r in rows)


def test_sidecar_and_profiles_files_consistent():
    side = [json.loads(l) for l in open(ROOT / "data/events/depth_v1.jsonl")]
    ids = [r["id"] for r in side]
    assert len(ids) == len(set(ids)) and all(r["depth_basis"] in D.DEPTH_BASES for r in side)
    prof = json.load(open(ROOT / "data/events/depth_profiles_v1.json"))
    for d, p in prof["domains"].items():
        q = p["quantiles"]
        assert p["n"] >= prof["min_support"] and 0 <= p["r_min"] <= q["50"] <= p["r_max"] <= 1
        assert [q[k] for k in ("5", "25", "50", "75", "95")] == sorted(q[k] for k in ("5", "25", "50", "75", "95"))
        assert p["shape"] in ("diamond", "dual_bell")
    assert all(r["n"] < prof["min_support"] for r in prof["no_profile"])
