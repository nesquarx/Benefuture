"""Tests for joint `domain_refine_events` (domain refinement + relation-typed candidate event generation)."""
import json
from pathlib import Path

import pytest

from lifeimage import domain_refine_events as dre
from lifeimage import event_statement_lint as esl
from lifeimage.render.basemap import load_all_cards
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
PILOT_DIR = ROOT / "data" / "library" / "li119" / "domain_refine_events"


def _sample_task():
    cards = load_all_cards(ROOT)
    coarse = [c for c in cards if c["id"].startswith(("s.", "c."))]
    lines = dre.build_batch(
        [{"id": "cand.pottery_throwing", "label": "Wheel-thrown pottery", "kind": "li76_leaf_candidate"}],
        coarse,
    )
    assert len(lines) == 2
    hdr = json.loads(lines[0])
    task = json.loads(lines[1])
    assert hdr["task_type"] == dre.TASK
    assert "c.cooking" in hdr["prefix"]
    return task, {c["id"] for c in cards if c["id"].startswith("c.")}, {c["id"] for c in cards if c["id"].startswith("f.")}


def _valid_answer(task):
    return {
        "task_id": task["task_id"],
        "input_hash": task["input_hash"],
        "variant": 0,
        "prompt_version": 1,
        "task_type": dre.TASK,
        "model": "gemini-flash",
        "verdict": "accept_new_fine",
        "name": "Wheel-thrown pottery",
        "alias_target": None,
        "aliases": ["ceramic wheel throwing"],
        "upstream": {"c.crafts_hobbies": 0.6, "c.visual_arts": 0.4},
        "typed_parents": [{"id": "c.community_groups", "rel": "via_setting", "weight": 0.4}],
        "reason": "Specific craft & visual-art practice distinct from generic painting.",
        "candidate_events": [
            {
                "relation_type": "form",
                "agency": "producer",
                "focus": "Maya",
                "statement": "Every Thursday evening at the civic clay studio, 34-year-old Maya centers stoneware clay on a spinning wheel.",
                "cadence_hint": "week",
                "track": "universal_floor",
                "suggested_source_hint": "Eurostat EU-SILC ilc_scp07 artistic practice",
            },
            {
                "relation_type": "content",
                "agency": "consumer",
                "focus": "Liam",
                "statement": "Once a month, 29-year-old Liam studies a ceramic glaze chemistry monograph and compares firing curves.",
                "cadence_hint": "month",
                "track": "universal_floor",
                "suggested_source_hint": "Eurostat HETUS reading & hobby study",
            },
            {
                "relation_type": "outcome",
                "agency": "producer",
                "focus": "Priya",
                "statement": "Once a year, 41-year-old Priya exhibits twelve wood-fired stoneware vessels at a regional crafts fair.",
                "cadence_hint": "year",
                "track": "high_value",
                "suggested_source_hint": "UNESCO/EU-SILC cultural creators & exhibitions",
            },
        ],
    }


def test_validate_rejects_semantic_nonsense_and_bad_relations():
    task, cids, fids = _sample_task()
    ok = _valid_answer(task)
    assert dre.validate_answer(ok, task, coarse_ids=cids, fine_ids=fids) == ok

    # Nonsense verb-object in candidate event ("consumed a birthday")
    bad_nonsense = _valid_answer(task)
    bad_nonsense["candidate_events"][0]["statement"] = "Every Thursday evening, 34-year-old Maya consumed a birthday at the clay studio."
    with pytest.raises(ValidationError, match="event_statement_lint"):
        dre.validate_answer(bad_nonsense, task, coarse_ids=cids, fine_ids=fids)

    # Nonsense "participant in a credential"
    bad_cred = _valid_answer(task)
    bad_cred["candidate_events"][1]["statement"] = "Once a month, 29-year-old Liam was a participant in a credential at the craft guild."
    with pytest.raises(ValidationError, match="event_statement_lint"):
        dre.validate_answer(bad_cred, task, coarse_ids=cids, fine_ids=fids)

    # Fewer than 3 distinct relation types
    bad_rels = _valid_answer(task)
    bad_rels["candidate_events"][1]["relation_type"] = "form"
    bad_rels["candidate_events"][2]["relation_type"] = "form"
    with pytest.raises(ValidationError, match="distinct relation_type"):
        dre.validate_answer(bad_rels, task, coarse_ids=cids, fine_ids=fids)

    # Bad upstream weight sum
    bad_w = _valid_answer(task)
    bad_w["upstream"] = {"c.crafts_hobbies": 0.5, "c.visual_arts": 0.2}
    with pytest.raises(ValidationError, match="sum to"):
        dre.validate_answer(bad_w, task, coarse_ids=cids, fine_ids=fids)


def test_pilot_20_answers_and_queue_pass_strict_validation():
    batch_p = PILOT_DIR / "pilot_20_batch.jsonl"
    ans_p = PILOT_DIR / "pilot_20_answers.jsonl"
    queue_p = PILOT_DIR / "pilot_20_candidate_events_queue.jsonl"
    summary_p = PILOT_DIR / "pilot_20_summary.json"
    assert batch_p.exists() and ans_p.exists() and queue_p.exists() and summary_p.exists()

    cards = load_all_cards(ROOT)
    cids = {c["id"] for c in cards if c["id"].startswith("c.")}
    fids = {c["id"] for c in cards if c["id"].startswith("f.")}

    queue, summary = dre.extract_bank_event_queue(batch_p, ans_p, coarse_ids=cids, fine_ids=fids)
    assert summary["tasks"] == 20
    assert len(queue) >= 45
    assert len(summary["event_relation_type_counts"]) >= 5

    # Every queued event passes lint cleanly & stays in awaiting_rarity_sourcing
    for item in queue:
        assert item["status"] == "awaiting_rarity_sourcing"
        assert esl.lint_statement(item["statement"], item["focus"]) == []


def test_v2_confidence_scoring_enforcement():
    cards = load_all_cards(ROOT)
    coarse = [c for c in cards if c["id"].startswith(("s.", "c."))]
    cids = {c["id"] for c in cards if c["id"].startswith("c.")}
    fids = {c["id"] for c in cards if c["id"].startswith("f.")}
    lines = dre.build_batch(
        [{"id": "cand.pottery_throwing", "label": "Wheel-thrown pottery", "kind": "li76_leaf_candidate"}],
        coarse,
        prompt_version=2,
    )
    task = json.loads(lines[1])

    def _v2_ans():
        a = _valid_answer(task)
        a["prompt_version"] = 2
        a["verdict_confidence"] = 0.88
        a["name_confidence"] = 0.91
        a["aliases"] = [{"text": "ceramic wheel throwing", "confidence": 0.85}]
        a["upstream_confidences"] = {"c.crafts_hobbies": 0.87, "c.visual_arts": 0.79}
        a["typed_parents"] = [{"id": "c.community_groups", "rel": "via_setting", "weight": 0.4, "confidence": 0.76}]
        for ev in a["candidate_events"]:
            ev["confidences"] = {
                "relation_type": 0.9,
                "agency": 0.91,
                "cadence": 0.85,
                "track": 0.88,
                "naturalness": 0.92,
            }
        return a

    ok = _v2_ans()
    assert dre.validate_answer(ok, task, coarse_ids=cids, fine_ids=fids) == ok

    # Confidence >= 1.0 rejected ("Confidence never reaches 1")
    bad_one = _v2_ans()
    bad_one["verdict_confidence"] = 1.0
    with pytest.raises(ValidationError, match="strictly in \\(0, 1\\)"):
        dre.validate_answer(bad_one, task, coarse_ids=cids, fine_ids=fids)

    # Confidence <= 0.0 rejected
    bad_zero = _v2_ans()
    bad_zero["typed_parents"][0]["confidence"] = 0.0
    with pytest.raises(ValidationError, match="strictly in \\(0, 1\\)"):
        dre.validate_answer(bad_zero, task, coarse_ids=cids, fine_ids=fids)

    # Mismatched upstream_confidences rejected
    bad_up = _v2_ans()
    bad_up["upstream_confidences"] = {"c.crafts_hobbies": 0.87}
    with pytest.raises(ValidationError, match="upstream_confidences keys"):
        dre.validate_answer(bad_up, task, coarse_ids=cids, fine_ids=fids)

    # Bare string alias rejected in v2
    bad_al = _v2_ans()
    bad_al["aliases"] = ["ceramic wheel throwing"]
    with pytest.raises(ValidationError, match="must be \\{text, confidence\\}"):
        dre.validate_answer(bad_al, task, coarse_ids=cids, fine_ids=fids)

    # Missing event confidence key rejected
    bad_ec = _v2_ans()
    del bad_ec["candidate_events"][0]["confidences"]["naturalness"]
    with pytest.raises(ValidationError, match="exact keys"):
        dre.validate_answer(bad_ec, task, coarse_ids=cids, fine_ids=fids)

