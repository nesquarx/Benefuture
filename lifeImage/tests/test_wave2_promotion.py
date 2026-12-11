"""Wave 2 review findings 1 and 2: an alias's parents are its target's, and promotion dedupes across waves."""
import glob
import json
from pathlib import Path

import pytest

from lifeimage import domain_refine_events as dre
from lifeimage import refine_promote as rp
from lifeimage.render.basemap import load_all_cards

ROOT = Path(__file__).resolve().parent.parent
BATCHES = ROOT / "data" / "batches"
LI130 = ROOT / "data" / "library" / "li130"
W2 = sorted(BATCHES.glob("domain_refine_events.v3.wave2.part0?.jsonl"))
W2 = [p for p in W2 if not p.name.endswith(".answers.jsonl")]
FLAGGED = {"Preschool classroom", "Digital communication", "Drug dealing", "Legal disputes", "Taking tests and examinations",
           "Social etiquette", "Software engineering"}


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.fixture(scope="module")
def cards():
    return {c["id"]: c for c in load_all_cards(ROOT)}


def ans(tid="t1-v0", variant=0, verdict="accept_alias", name="Flying", up=None, alias_target="f.air", conf=0.8):
    up = up or {"c.other": 1.0}
    return {"task_id": tid, "input_hash": tid[:-3], "variant": variant, "verdict": verdict, "verdict_confidence": conf, "name": name,
            "name_confidence": 0.8, "alias_target": alias_target, "aliases": [{"text": name, "confidence": 0.7}], "upstream": up,
            "upstream_confidences": {k: 0.8 for k in up}, "typed_parents": [], "reason": "r", "candidate_events": []}


FINE = {"f.air": {"id": "f.air", "label": "air", "links": [{"id": "c.air_travel", "rel": "upstream", "weight": 0.75},
                                                              {"id": "c.tourism_travel", "rel": "upstream", "weight": 0.25},
                                                              {"id": "s.travel", "rel": "upstream", "weight": 1.0}]},
        "c.root": {"id": "c.root", "label": "root", "links": [{"id": "s.x", "rel": "upstream", "weight": 1.0}]}}


# --- finding 2: alias parents -------------------------------------------------------------------------------------------------
def test_the_seven_wave_2_aliases_whose_upstream_omits_the_target_are_flagged_and_still_valid(cards):
    flagged = set()
    coarse = {i for i in cards if i.startswith("c.")}
    fine = {i for i in cards if i.startswith("f.")}
    for b in W2:
        lines = b.read_text(encoding="utf-8").splitlines()
        al = b.with_name(b.name.replace(".jsonl", ".answers.jsonl")).read_text(encoding="utf-8").splitlines()
        assert dre.check_answers(lines, al, coarse_ids=coarse, fine_ids=fine) == []  # flagged answers are not rejected
        for f in dre.check_flags(lines, al, cards):
            flagged.add(f)
    names = {f.split("'")[1] for f in flagged}
    assert names == FLAGGED and len(flagged) == 7


@pytest.mark.parametrize("answer,flag", [
    (ans(up={"c.air_travel": 1.0}), False),               # shares a parent of the fine target
    (ans(up={"c.other": 1.0}), True),                      # shares none
    (ans(alias_target="c.root", up={"c.root": 1.0}), False),  # a coarse target in the upstream
    (ans(alias_target="c.root", up={"c.other": 1.0}), True),
    (ans(verdict="accept_new_fine", up={"c.other": 1.0}), False),  # only aliases are checked
])
def test_alias_upstream_flag(answer, flag):
    assert bool(dre.alias_upstream_flags(answer, FINE)) is flag


def test_an_alias_is_promoted_with_its_targets_parents_never_the_runners_upstream():
    a0, a1 = ans(), ans(variant=1, tid="t1-v1", up={"c.runner_guess": 1.0})
    rec = rp.promotion_record({"id": "c.x", "label": "Flying"}, a0, a1, FINE)
    assert rec["kind"] == "alias" and rec["alias_target"] == "f.air"
    assert rec["upstream"] == {"c.air_travel": 0.75, "c.tourism_travel": 0.25}  # c.* parents of the target, sectors left out
    assert rec["upstream_source"] == "alias_target" and "c.runner_guess" not in json.dumps(rec["upstream"])
    root = rp.promotion_record({"id": "c.x", "label": "Flying"}, ans(alias_target="c.root"), ans(variant=1, tid="t1-v1", alias_target="c.root"), FINE)
    assert root["upstream"] == {"c.root": 1.0}  # a coarse target without coarse parents stands for itself


def test_the_event_queue_places_an_alias_under_its_targets_parents():
    a0 = ans(events=None) if False else dict(ans(), candidate_events=[{
        "statement": "A person flies.", "focus": "f", "relation_type": "setting", "agency": "participant", "track": "universal_floor",
        "cadence_hint": "occasional", "suggested_source_hint": "x"}])
    rec = rp.promotion_record({"id": "c.x", "label": "Flying"}, a0, ans(variant=1, tid="t1-v1"), FINE)
    rows = rp.candidate_event_queue([a0], {"t1": rec}, cards=FINE)
    assert rows[0]["domain_proposal"]["upstream"] == rec["upstream"] and rows[0]["domain_proposal"]["id"] == "f.air"


# --- finding 1: cross-wave dedupe -------------------------------------------------------------------------------------------
def fd(i, name, up, wave, **kw):
    return {"id": f"promo.{i}", "kind": "fine_domain", "status": "proposed", "name": name, "domain_id": "f." + name.lower().replace(" ", "_"),
            "upstream": up, "wave": wave, "source_task_ids": [f"{i}-v0", f"{i}-v1"], "source_candidate_label": name, **kw}


SYN = {"groups": [["journalism", "reporting"]]}


def test_a_synonym_name_under_the_same_parents_becomes_an_alias_of_the_earlier_wave_proposal():
    early = fd("a1", "Investigative reporting", {"c.journalism": 0.9, "c.news_media": 0.1}, 1)
    late = fd("b1", "Investigative journalism", {"c.journalism": 1.0}, 2)
    out, review = rp.dedupe_across_waves([early, late], SYN)
    got = {p["id"]: p for p in out}
    assert got["promo.a1"]["kind"] == "fine_domain"
    a = got["promo.b1"]
    assert a["kind"] == "alias" and a["alias_target"] == "f.investigative_reporting" and a["upstream"] == early["upstream"]
    assert "Investigative reporting" in a["dedupe"]["reason"] and a["dedupe"]["of"] == "promo.a1" and a["aliases"] == ["Investigative journalism"]
    assert review == [] and len([p for p in out if p["kind"] == "fine_domain"]) == 1  # never two fine domains for one concept


def test_the_same_normalised_name_is_an_alias_whatever_the_parents():
    early = fd("a1", "Table manners", {"c.etiquette_norms": 1.0}, 1)
    late = fd("b1", "table  Manners!", {"c.eating_drinking": 1.0}, 2)
    out, _ = rp.dedupe_across_waves([early, late], SYN)
    assert {p["id"]: p for p in out}["promo.b1"]["alias_target"] == "f.table_manners"


def test_uncertain_matches_stay_proposals_and_go_to_the_review_list():
    early = fd("a1", "Routine vaccination and screening", {"c.preventive_health": 1.0}, 1)
    late = fd("b1", "Vaccination", {"c.preventive_health": 0.6, "c.public_health_science": 0.4}, 2)
    out, review = rp.dedupe_across_waves([early, late], SYN)
    assert {p["id"]: p["kind"] for p in out} == {"promo.a1": "fine_domain", "promo.b1": "fine_domain"}
    assert len(review) == 1 and review[0]["new_id"] == "promo.b1" and review[0]["earlier_id"] == "promo.a1"
    assert review[0]["earlier_domain_id"] == "f.routine_vaccination_and_screening" and review[0]["upstream_overlap"] == pytest.approx(0.6)


@pytest.mark.parametrize("late_up", [{"c.other": 1.0}])
def test_similar_names_under_different_parents_are_not_matched(late_up):
    early = fd("a1", "Investigative reporting", {"c.journalism": 1.0}, 1)
    late = fd("b1", "Investigative journalism", late_up, 2)
    out, review = rp.dedupe_across_waves([early, late], SYN)
    assert [p["kind"] for p in out] == ["fine_domain", "fine_domain"] and review == []


def test_same_wave_duplicates_collapse_to_the_first_by_id_and_other_kinds_pass_through():
    a = fd("a1", "Table manners", {"c.x": 1.0}, 2)
    b = fd("a2", "Table manners", {"c.x": 1.0}, 2)
    rej = {"id": "promo.r", "kind": "rejection", "name": "Table manners", "wave": 2}
    out, _ = rp.dedupe_across_waves([b, a, rej], SYN)
    kinds = {p["id"]: p["kind"] for p in out}
    assert kinds == {"promo.a1": "fine_domain", "promo.a2": "alias", "promo.r": "rejection"}


def test_wave_1_is_untouched_by_dedupe():
    wave1 = [json.loads(l) for l in (LI130 / "promotion_proposals.jsonl").read_text(encoding="utf-8").splitlines()]
    out, _ = rp.dedupe_across_waves([dict(p, wave=1) for p in wave1], SYN)
    assert [p["kind"] for p in out] == [p["kind"] for p in wave1]


def test_wave_2_proposals_dedupe_against_wave_1_in_the_committed_review_and_synonyms():
    syn = json.loads((LI130 / "dedupe_synonyms.json").read_text(encoding="utf-8"))
    assert any({"journalism", "reporting"} <= set(g) for g in syn["groups"])
    review = _jl(LI130 / "promotion_dedupe_review.jsonl")  # open rows only: the lead's decisions (promotion_dedupe_decisions.jsonl) remove theirs
    assert all({"new_id", "new_name", "earlier_id", "earlier_name", "earlier_domain_id", "name_similarity", "upstream_overlap",
                "basis", "reason"} <= set(r) for r in review)
    assert len({r["id"] for r in review}) == len(review)
    promos = {p["id"]: p for p in _jl(LI130 / "promotion_proposals.jsonl")}
    vacc = [p for p in promos.values() if p["name"] == "Vaccination"]  # the uncertain match was listed, and the lead decided it an alias
    assert vacc and vacc[0]["dedupe"]["of_name"] == "Routine vaccination and screening" and vacc[0]["dedupe"]["decided_by"] == "lead"


def test_dedupe_threshold_is_governed_and_listed():
    from lifeimage.governed import GOVERNED, governed
    assert governed("dedupe.name_jaccard") == 0.5
    assert "dedupe.name_jaccard" in (ROOT / "README.md").read_text(encoding="utf-8") and "LI." in GOVERNED["dedupe.name_jaccard"]["source"]


# --- wiring -----------------------------------------------------------------------------------------------------------------
def test_refine_promote_runs_over_wave_2_alongside_wave_1():
    ins = rp.default_inputs()
    names = [p.name for p in ins["batches"]]
    assert [n for n in names if ".wave1." in n] == [f"domain_refine_events.v2.wave1.part{i}.jsonl" for i in range(4)]
    assert [n for n in names if ".wave2." in n] == [f"domain_refine_events.v3.wave2.part{i:02d}.jsonl" for i in range(8)]
    assert all(p.exists() for k in ("batches", "v1", "v2") for p in ins[k])
    assert rp.wave_of(Path("domain_refine_events.v3.wave2.part00.jsonl")) == 2 and rp.wave_of(Path("domain_refine_events.v2.wave1.part0.jsonl")) == 1
