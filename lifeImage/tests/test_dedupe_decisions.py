"""The lead's dedupe decisions (wave 2 review, finding 1): decided review rows leave the review file, an alias decision turns the proposal into an alias."""
import json
from pathlib import Path

import pytest

from lifeimage import refine_promote as rp

ROOT = Path(__file__).resolve().parent.parent
LI130 = ROOT / "data" / "library" / "li130"


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def fd(i, name, up, wave):
    return {"id": f"promo.{i}", "kind": "fine_domain", "status": "proposed", "name": name, "domain_id": "f." + name.lower().replace(" ", "_"),
            "upstream": up, "field": "health", "track": "universal_floor", "wave": wave, "source_task_ids": [f"{i}-v0", f"{i}-v1"],
            "source_candidate_label": name, "typed_parents": []}


EARLY = fd("a1", "Routine vaccination and screening", {"c.preventive_health": 1.0}, 1)
LATE = fd("b1", "Vaccination", {"c.preventive_health": 0.6, "c.public_health_science": 0.4}, 2)
OTHER = fd("c1", "Caring for adults in the household", {"c.eldercare": 1.0}, 1)
REVIEW = [{"id": "dedupe.b1.a1", "new_id": "promo.b1", "earlier_id": "promo.a1"},
          {"id": "dedupe.b1.c1", "new_id": "promo.b1", "earlier_id": "promo.c1"},
          {"id": "dedupe.z9.a1", "new_id": "promo.z9", "earlier_id": "promo.a1"}]
DEC = [{"id": "promo.b1", "decision": "alias", "alias_of": "promo.a1", "reason": "the same screening programme", "decided_by": "lead"}]


def test_an_alias_decision_makes_the_proposal_an_alias_taking_the_earlier_domain_upstream_and_field():
    out, _ = rp.apply_dedupe_decisions([EARLY, LATE, OTHER], REVIEW, DEC)
    b = {p["id"]: p for p in out}["promo.b1"]
    assert b["kind"] == "alias" and b["alias_target"] == "f.routine_vaccination_and_screening"
    assert b["upstream"] == EARLY["upstream"] and b["field"] == "health" and b["aliases"] == ["Vaccination"]
    assert b["dedupe"]["decided_by"] == "lead" and "the same screening programme" in b["dedupe"]["reason"] and b["dedupe"]["of"] == "promo.a1"
    assert "typed_parents" not in b and sum(p["kind"] == "fine_domain" for p in out) == 2  # one fine domain fewer, never a second one for the concept


def test_every_review_row_of_a_decided_proposal_leaves_the_review_and_other_rows_stay():
    _, review = rp.apply_dedupe_decisions([EARLY, LATE, OTHER], REVIEW, DEC)
    assert [r["id"] for r in review] == ["dedupe.z9.a1"]


def test_a_distinct_decision_keeps_the_proposal_and_clears_its_rows():
    out, review = rp.apply_dedupe_decisions([EARLY, LATE], REVIEW[:2], [{"id": "promo.b1", "decision": "distinct", "reason": "other", "decided_by": "lead"}])
    assert {p["id"]: p["kind"] for p in out} == {"promo.a1": "fine_domain", "promo.b1": "fine_domain"} and review == []
    assert {p["id"]: p for p in out}["promo.b1"]["dedupe_decision"]["decision"] == "distinct"


def test_a_decision_naming_a_missing_or_non_domain_earlier_proposal_is_an_error():
    with pytest.raises(ValueError):
        rp.apply_dedupe_decisions([EARLY, LATE], REVIEW, [dict(DEC[0], alias_of="promo.nope")])
    with pytest.raises(ValueError):
        rp.apply_dedupe_decisions([EARLY, LATE], REVIEW, [dict(DEC[0], id="promo.nope")])


def test_no_decisions_change_nothing():
    assert rp.apply_dedupe_decisions([EARLY, LATE], REVIEW, []) == ([EARLY, LATE], REVIEW)


def test_the_real_review_is_decided_and_no_proposal_is_a_second_fine_domain_for_a_decided_concept():
    decisions = _jl(LI130 / "promotion_dedupe_decisions.jsonl")
    assert {d["id"] for d in decisions} >= {"promo.00f33ed54cd6a04f", "promo.5256efef84ef6539", "promo.dceea6ce74a62ac4"}
    decided = {d["id"] for d in decisions}
    assert not [r for r in _jl(LI130 / "promotion_dedupe_review.jsonl") if r["new_id"] in decided]
    promos = {p["id"]: p for p in _jl(LI130 / "promotion_proposals.jsonl")}
    want = {"promo.00f33ed54cd6a04f": "f.adult_caring_household", "promo.5256efef84ef6539": "f.adult_after_household_looking_non",
            "promo.dceea6ce74a62ac4": "f.routine_vaccination_and_screening"}
    for pid, target in want.items():
        assert promos[pid]["kind"] == "alias" and promos[pid]["alias_target"] == target and promos[pid]["dedupe"]["decided_by"] == "lead"
