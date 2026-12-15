"""candidate_event_relevance (LI.97 new kind, 10-task pilot): does a candidate event belong to the domain it was generated for?
The known misfit: the "Cosmology" setting event is amateur stargazing with an astronomy club (refine wave 1 review, defect 3)."""
import json
from pathlib import Path

import pytest

from lifeimage import event_relevance as er
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "data" / "library" / "li130" / "candidate_event_queue.jsonl"
MISFIT = "cev.f87a1f6fd7bb0db7.02"


def _rows():
    return [json.loads(l) for l in QUEUE.read_text(encoding="utf-8").splitlines() if l.strip()]


def _unjudged():
    """The queue as it stood before any relevance answer was ingested (ingested rows carry `relevance` and a `relevant` flag)."""
    return [{**{k: v for k, v in r.items() if k != "relevance"}, "relevant": None} for r in _rows()]


def _build(tmp_path):
    return er.build_batch(er.select_pilot(_rows(), 10), er.card_labels(ROOT))


def test_the_pilot_is_ten_tasks_with_the_known_misfit_and_hides_the_runner_side(tmp_path):
    lines = _build(tmp_path)
    hdr = json.loads(lines[0])
    tasks = [json.loads(l) for l in lines[1:]]
    assert hdr["task_type"] == "candidate_event_relevance" and hdr["model"] == "haiku" and hdr["prompt_version"] == 1 and len(tasks) == 10
    assert MISFIT in {t["input"]["event_id"] for t in tasks}
    t = next(t for t in tasks if t["input"]["event_id"] == MISFIT)
    assert t["input"]["domain"]["name"] == "Cosmology" and "astronomy club" in t["input"]["statement"]
    assert [p["label"] for p in t["input"]["domain"]["parents"]][:1] != [] and all(p["label"] and not p["label"].startswith("c.") for p in t["input"]["domain"]["parents"])
    blob = json.dumps(tasks)
    for hidden in ("runner_track", "track_proposal", "agency", "relation_type", "cadence_hint"):
        assert hidden not in blob  # the check sees the domain and the statement only
    assert len({x["task_id"] for x in tasks}) == 10 and lines == _build(tmp_path)  # deterministic


def _task_and_answer(**over):
    t = json.loads(_build(None)[1])
    a = {"task_id": t["task_id"], "task_type": er.TASK, "input_hash": t["input_hash"], "variant": 0, "prompt_version": 1, "model": "haiku",
         "verdict": "judged", "reason": "stargazing is a leisure hobby, not cosmology", "relevant": False, "better_domain_hint": "Amateur astronomy",
         "confidence": 0.8}
    a.update(over)
    return t, a


@pytest.mark.parametrize("over", [{"relevant": "no"}, {"confidence": 1.0}, {"confidence": 0.0}, {"reason": ""}, {"reason": "a\nb"},
                                  {"relevant": True, "better_domain_hint": "Amateur astronomy"}, {"better_domain_hint": 3}])
def test_validator_rejects_malformed_answers(over):
    t, a = _task_and_answer(**over)
    with pytest.raises(ValidationError):
        er.validate_answer(a, t)


def test_validator_accepts_relevant_and_irrelevant_answers():
    t, a = _task_and_answer()
    er.validate_answer(a, t)
    er.validate_answer(dict(a, relevant=True, better_domain_hint=None, reason="astronomy lecture"), t)
    assert er.check_answers(_build(None)[:2], [json.dumps(a)]) == []
    assert er.check_answers(_build(None)[:2], [])  # missing answer
    assert er.check_answers(_build(None)[:2], [json.dumps(dict(a, input_hash="x"))])


def test_ingest_fills_the_relevance_flag_where_confident_and_leaves_the_rest_undecided():
    rows = [r for r in _unjudged() if r["id"] in (MISFIT, "cev.f87a1f6fd7bb0db7.00")]
    assert all(r["relevant"] is None for r in rows)
    lines = er.build_batch(er.select_pilot(_unjudged(), 10), er.card_labels(ROOT))
    tasks = {json.loads(l)["input"]["event_id"]: json.loads(l) for l in lines[1:]}
    t = tasks[MISFIT]
    a = {"task_id": t["task_id"], "task_type": er.TASK, "input_hash": t["input_hash"], "variant": 0, "prompt_version": 1, "model": "haiku",
         "verdict": "judged", "reason": "stargazing club", "relevant": False, "better_domain_hint": "Amateur astronomy", "confidence": 0.85}
    out, summary = er.ingest(_unjudged(), [t], [a])
    by = {r["id"]: r for r in out}
    assert by[MISFIT]["relevant"] is False and by[MISFIT]["relevance"]["better_domain_hint"] == "Amateur astronomy"
    assert sum(r["relevant"] is not None for r in out) == 1 and summary == {"answered": 1, "relevant": 0, "irrelevant": 1, "undecided": 0}
    weak, _ = er.ingest(_unjudged(), [t], [dict(a, confidence=0.3)])
    w = {r["id"]: r for r in weak}[MISFIT]
    assert w["relevant"] is None and w["relevance"]["confidence"] == 0.3  # below the governed floor: recorded, never decided
    with pytest.raises(ValidationError):
        er.ingest(_unjudged(), [t], [dict(a, task_id="nope-v0")])
