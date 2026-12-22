"""Test-first unit tests for LI.146 Step 1 paragraph parse (verbatim spans, ID checks, scorer compat)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_score
from lifeimage import li146_step1_parse as sp


def test_verbatim_span_checker():
    para = "Marie studied physics in Paris.\nShe   won   two Nobel Prizes in science."
    assert sp.snap_verbatim_span("Marie studied physics in Paris.", para) == "Marie studied physics in Paris."
    assert sp.snap_verbatim_span("She won two Nobel Prizes in science.", para) == "She   won   two Nobel Prizes in science."
    assert sp.snap_verbatim_span("She became a famous chemist in Berlin.", para) is None


def test_domain_id_checker():
    valid_ids = {"c.physics", "f.radioactivity_research"}
    raw = {
        "id": "p.test.1",
        "life_stage": "adult",
        "overall_confidence": 0.88,
        "acts": [
            {
                "verb": "studied",
                "span": "Marie studied physics in Paris.",
                "actor": "focus",
                "status": "occurred",
                "agency": "participant",
                "relations": {
                    "form": ["c.physics", "f.hallucinated_domain"],
                    "content": [],
                    "outcome": [],
                    "setting": [],
                },
                "outcome_text": "",
                "outcome_strength": "",
                "no_leaf_fits": False,
                "life_stage": "youth",
                "confidence": 0.91,
            },
            {
                "verb": "fabricated",
                "span": "This sentence does not appear anywhere.",
                "actor": "focus",
                "status": "occurred",
                "agency": "producer",
                "relations": {"form": [], "content": [], "outcome": [], "setting": []},
                "outcome_text": "",
                "outcome_strength": "",
                "no_leaf_fits": False,
                "life_stage": "adult",
                "confidence": 0.5,
            },
            {
                "verb": "sponsored",
                "span": "A patron funded her lab.",
                "actor": "other",
                "status": "occurred",
                "agency": "producer",
                "relations": {"form": ["c.physics"], "content": [], "outcome": [], "setting": []},
                "outcome_text": "",
                "outcome_strength": "",
                "no_leaf_fits": False,
                "life_stage": "adult",
                "confidence": 0.8,
            },
        ],
        "new_domains": [],
    }
    para_text = "Marie studied physics in Paris. A patron funded her lab."
    cleaned, stats = sp.verify_and_normalize_parse(raw, para_text, valid_ids)
    assert stats["dropped_non_verbatim_spans"] == 1
    assert stats["dropped_invalid_ids"] == 1
    assert len(cleaned["acts"]) == 2
    assert cleaned["acts"][0]["relations"]["form"] == ["c.physics"]
    # `actor == "other"` always clears relations
    assert cleaned["acts"][1]["relations"] == {"form": [], "content": [], "outcome": [], "setting": []}


def test_step1_parse_and_li146_score_compat():
    para = "Ada translated notes on the Analytical Engine and published an algorithm."
    valid_ids = {"c.computer_science", "c.mathematics"}

    def fake_backend(prompt: str, schema: dict) -> dict:
        return {
            "id": "p.ada.1",
            "life_stage": "adult",
            "overall_confidence": 0.9,
            "acts": [
                {
                    "verb": "translated",
                    "span": "Ada translated notes on the Analytical Engine",
                    "actor": "focus",
                    "status": "occurred",
                    "agency": "producer",
                    "relations": {"form": [], "content": [], "outcome": [], "setting": []},
                    "outcome_text": "",
                    "outcome_strength": "",
                    "no_leaf_fits": False,
                    "life_stage": "adult",
                    "confidence": 0.89,
                },
                {
                    "verb": "published",
                    "span": "published an algorithm.",
                    "actor": "focus",
                    "status": "occurred",
                    "agency": "producer",
                    "relations": {"form": [], "content": [], "outcome": [], "setting": []},
                    "outcome_text": "",
                    "outcome_strength": "",
                    "no_leaf_fits": False,
                    "life_stage": "adult",
                    "confidence": 0.92,
                },
            ],
            "new_domains": [],
        }

    pred, meta = sp.parse_paragraph(
        {"id": "p.ada.1", "focus": "Ada", "text": para},
        valid_domain_ids=valid_ids,
        backend_fn=fake_backend,
    )
    assert pred["id"] == "p.ada.1"
    assert pred["life_stage"] == "adult"
    assert len(pred["acts"]) == 2
    assert 0.01 <= pred["overall_confidence"] <= 0.99
    assert 0.01 <= pred["acts"][0]["confidence"] <= 0.99
    assert meta["dropped_non_verbatim_spans"] == 0

    graph = {"nodes": [], "edges": []}
    score = li146_score.compare([pred], [pred], graph)
    assert score["act_f1"] == 1.0
    assert score["actor"] == 1.0
    assert score["agency"] == 1.0
    assert score["status"] == 1.0


def test_sealed_test_path_blocked():
    with pytest.raises(ValueError, match="paragraphs_test"):
        sp.guard_not_sealed_test(Path("data/library/li146/paragraphs_test.jsonl"))


def test_missing_agency_not_silently_defaulted_and_near_miss_snap():
    para = "Marie Curie designed a mobile radiography unit during the war."
    snapped, was_near = sp.snap_near_miss_span("Marie Curie design a mobile radiography unit during war", para)
    assert was_near is True
    assert snapped is not None and "radiography" in snapped

    raw = {
        "id": "p.ag.1",
        "life_stage": "adult",
        "overall_confidence": 0.8,
        "acts": [
            {
                "verb": "designed",
                "span": "Marie Curie designed a mobile radiography unit during the war.",
                "actor": "focus",
                "status": "occurred",
                "agency": "",
                "life_stage": "adult",
                "confidence": 0.8,
            }
        ],
    }
    cleaned, stats = sp.verify_and_normalize_parse(raw, para, set())
    assert stats["missing_or_invalid_agency"] == 1
    assert cleaned["acts"][0]["agency"] == "unknown"
