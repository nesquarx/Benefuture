"""The rarity-sourcing queue of candidate events: statement and hints in, statistics left null (LI.111(1), LI.128)."""
import json
from pathlib import Path

from lifeimage import refine_promote as rp

ROOT = Path(__file__).resolve().parent.parent
EV = {"relation_type": "setting", "agency": "participant", "focus": "Ravi", "statement": "Ravi waited three hours at the gate.",
      "cadence_hint": "month", "track": "universal_floor", "suggested_source_hint": "national civil aviation authority passenger statistics",
      "confidences": {"relation_type": 0.8, "agency": 0.85, "cadence": 0.8, "track": 0.7, "naturalness": 0.9}}
ANS = {"task_id": "t1-v0", "verdict": "accept_new_fine", "name": "Taking flights", "upstream": {"c.air_travel": 1.0},
       "candidate_events": [EV]}
PROMO = {"source_candidate_id": "f.flights", "kind": "fine_domain", "name": "Taking flights", "upstream": {"c.air_travel": 1.0},
         "field": None, "track": "universal_floor", "source_task_ids": ["t1-v0", "t1-v1"]}


def test_rows_carry_the_statement_hints_and_leave_every_statistic_null():
    rows = rp.candidate_event_queue([ANS], {"t1": PROMO}, tasks_by_id={"t1-v0": "t1"})
    assert len(rows) == 1
    r = rows[0]
    assert r["statement"] == EV["statement"] and r["relation_type"] == "setting" and r["agency"] == "participant"
    assert r["cadence_hint"] == "month" and r["source_class_hint"] == EV["suggested_source_hint"]
    assert r["domain_proposal"]["name"] == "Taking flights" and r["domain_proposal"]["upstream"] == {"c.air_travel": 1.0}
    for k in ("share_pure", "denominator", "stock_or_flow", "source", "confidence", "relevant"):
        assert k in r and r[k] is None, k
    assert r["denominator_rule"].startswith("whole known population")  # LI.111(1)
    assert r["status"] == "awaiting_rarity_sourcing"


def test_only_events_of_promoted_answers_enter_and_rejects_do_not():
    rej = dict(ANS, task_id="t2-v0", verdict="reject", candidate_events=[])
    rows = rp.candidate_event_queue([ANS, rej], {"t1": PROMO}, tasks_by_id={"t1-v0": "t1", "t2-v0": "t2"})
    assert [r["source_task_id"] for r in rows] == ["t1-v0"]


def test_no_statistic_is_invented():
    rows = rp.candidate_event_queue([ANS], {"t1": PROMO}, tasks_by_id={"t1-v0": "t1"})
    text = json.dumps(rows)
    assert "%" not in text and "http" not in text


def test_ids_are_stable_and_unique():
    rows = rp.candidate_event_queue([ANS, dict(ANS, task_id="t3-v0")], {"t1": PROMO, "t3": PROMO}, tasks_by_id={"t1-v0": "t1", "t3-v0": "t3"})
    ids = [r["id"] for r in rows]
    assert len(set(ids)) == 2 and ids == [r["id"] for r in rp.candidate_event_queue([ANS, dict(ANS, task_id="t3-v0")], {"t1": PROMO, "t3": PROMO}, tasks_by_id={"t1-v0": "t1", "t3-v0": "t3"})]
