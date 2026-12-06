"""Equivalence ingest of the LI.110/LI.111 entries (LI.114): acceptance on the shipped files, counterexamples for the World/regional semantics."""
import copy
import json
from pathlib import Path

from lifeimage import credentials as C
from lifeimage import credentials_equivalence as E

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "library" / "credentials"
FILES = ("equivalence_li108_sample1_2026-12-06.json", "equivalence_li107_skeletons_2026-12-06.json")
BASE = DIR / "credentials_v1.jsonl"


def _load(name):
    return json.loads((DIR / name).read_text(encoding="utf-8"))


def _base_bank():
    """The shipped bank minus the records these files create (so the tests hold before and after the files are applied to it)."""
    ids = {e["record"]["id"] for f in FILES for e in _load(f) if "record" in e}
    return [r for r in C.load_bank(BASE) if r["id"] not in ids]


def _world(**kw):
    e = copy.deepcopy(next(x for x in _load(FILES[1]) if x["instrument"] == "cred.lang.cefr_b2_certified"))
    e.update(kw)
    return e


def test_li110_files_are_accepted_not_rejected():
    recs = _base_bank()
    for f in FILES:
        recs, rows = E.ingest(recs, _load(f))
        assert [(r["instrument"], r["reason"]) for r in rows if r["action"] == "rejected"] == [], f
    C.validate_bank(recs)
    have = {r["id"] for r in recs}
    assert {e["record"]["id"] for f in FILES for e in _load(f) if "record" in e} <= have


def test_world_entry_stores_class_share_as_global_with_age_source():
    recs, rows = E.ingest(_base_bank(), [_world()])
    assert rows[0]["action"] == "created", rows[0]["reason"]
    pv = {r["id"]: r for r in recs}["cred.lang.cefr_b2_certified"]["prevalence"]
    assert pv["share_global"] == pv["share_engaged"] == pv["share_pure"] == 0.012137
    assert pv["age_source"].startswith("UN World Population Prospects") and "adulthood" in pv["share_global_by_stage"]


def test_regional_entry_is_an_input_and_never_global():
    e = next(x for x in _load(FILES[0]) if x["instrument"] == "cred.de.grundschulabschluss")
    recs, rows = E.ingest(_base_bank(), [e])
    assert rows[0]["action"] == "created", rows[0]["reason"]
    pv = {r["id"]: r for r in recs}["cred.de.grundschulabschluss"]["prevalence"]
    assert "share_global" not in pv
    assert pv["regional_input_share"] == 0.96836 and pv["share_pure"] == 0.872656


def test_world_entry_missing_age_source_is_rejected():
    e = _world()
    del e["age_source"]
    _, rows = E.ingest(_base_bank(), [e])
    assert rows[0]["action"] == "rejected" and "age_source" in rows[0]["reason"]


def test_world_share_above_cohort_share_is_rejected():
    _, rows = E.ingest(_base_bank(), [_world(share_cohort=0.001)])
    assert rows[0]["action"] == "rejected" and "share_cohort" in rows[0]["reason"]


def test_stage_share_outside_unit_interval_is_rejected():
    for bad in (0, 1.5, -0.1):
        e = _world()
        e["share_global_by_stage"] = dict(e["share_global_by_stage"], adulthood=bad)
        _, rows = E.ingest(_base_bank(), [e])
        assert rows[0]["action"] == "rejected" and "share_global_by_stage" in rows[0]["reason"], bad


def test_regional_entry_cannot_lower_or_replace_a_global_share():
    recs, _ = E.ingest(_base_bank(), [_world()])
    before = copy.deepcopy({r["id"]: r for r in recs}["cred.lang.cefr_b2_certified"]["prevalence"])
    reg = _world(region="Germany", share=0.0001, share_pure=0.0001, regional_input_share=0.0001)
    reg["share_global_by_stage"] = {"adulthood": 0.0001}
    recs, rows = E.ingest(recs, [reg])
    pv = {r["id"]: r for r in recs}["cred.lang.cefr_b2_certified"]["prevalence"]
    assert rows[0]["action"] in ("created", "updated", "skipped")
    for k in ("share_global", "share_pure", "share_engaged", "share_global_by_stage"):
        assert pv[k] == before[k], k


def test_typical_age_passes_through():
    e = _world(typical_age={"value": 22, "source": "median age at B2 attainment (author-confirmed)"})
    recs, rows = E.ingest(_base_bank(), [e])
    assert rows[0]["action"] == "created", rows[0]["reason"]
    assert {r["id"]: r for r in recs}["cred.lang.cefr_b2_certified"]["prevalence"]["typical_age"]["value"] == 22
