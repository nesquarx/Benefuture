"""Unit tests for LI.146 MLX LoRA SFT dataset builder (zero dev/test leakage, CI-safe)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_train_lora as tl


def test_guard_blocks_dev_and_test_overlap(tmp_path):
    dev_p = tmp_path / "paragraphs_dev.jsonl"
    dev_p.write_text(json.dumps({"id": "li146.dev.1", "text": "x"}) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="sealed"):
        tl.guard_no_dev_or_test_overlap([], tmp_path / "paragraphs_test.jsonl")

    with pytest.raises(ValueError, match="overlap"):
        tl.guard_no_dev_or_test_overlap([{"id": "li146.dev.1"}], dev_p)

    # Disjoint IDs pass
    tl.guard_no_dev_or_test_overlap([{"id": "untgt.gv.1"}], dev_p)


def test_build_step1_sft_example():
    row = {
        "id": "p1",
        "focus": "Maya Lin",
        "text": "Maya Lin studied architecture at Yale.",
        "life_stage": "youth",
        "acts": [
            {
                "verb": "studied",
                "span": "Maya Lin studied architecture at Yale",
                "actor": "focus",
                "status": "occurred",
                "agency": "participant",
                "outcome_text": "",
                "life_stage": "youth",
                "confidence": 0.92,
            }
        ],
    }
    ex = tl.build_step1_sft_example(row)
    assert [m["role"] for m in ex["messages"]] == ["system", "user", "assistant"]
    assert "Focus person: Maya Lin" in ex["messages"][1]["content"]
    target = json.loads(ex["messages"][2]["content"])
    assert target["life_stage"] == "youth"
    assert "overall_confidence" in target
    assert len(target["acts"]) == 1
    assert list(target["acts"][0].keys())[:2] == ["span", "verb"]
    assert target["acts"][0]["verb"] == "studied"
    assert target["acts"][0]["outcome_strength"] == ""
    assert target["acts"][0]["no_leaf_fits"] is False


def test_build_step1_sft_example_organisation():
    row = {
        "id": "org1",
        "focus": "Acme Labs",
        "entity_kind": "organisation",
        "text": "Acme Labs launched a solar battery division in 2022.",
        "life_stage": "adult",
        "acts": [],
    }
    ex = tl.build_step1_sft_example(row)
    assert "Focus organisation: Acme Labs" in ex["messages"][1]["content"]


def test_filter_not_domains_strips_credentials():
    cands = [
        {"id": "f.doctorate", "label": "Doctorate"},
        {"id": "c.physics", "label": "Physics"},
        {"id": "c.engineering", "label": "Engineering"},
    ]
    out = tl._filter_not_domains(cands, frozenset({"f.doctorate"}), top_k=2)
    assert [c["id"] for c in out] == ["c.physics", "c.engineering"]


def test_build_step3_sft_example_random_inject_pos_stays_in_bounds():
    nodes_by_id = {
        f"c.d{i}": {"id": f"c.d{i}", "label": f"D{i}", "level": "coarse", "description": "desc"}
        for i in range(6)
    }
    act = {
        "verb": "did",
        "span": "did some work on alpha beta",
        "status": "occurred",
        "agency": "producer",
        "outcome_text": "",
        "relations": {"form": ["c.d5"], "content": [], "outcome": [], "setting": []},
    }
    cands = [{"id": f"c.d{i}", "label": f"D{i}", "level": "coarse", "description": "desc", "parents": []} for i in range(5)]
    ex1 = tl.build_step3_sft_example(act, "x", cands, nodes_by_id, top_k=5, random_inject_pos=True)
    ex2 = tl.build_step3_sft_example(act, "x", cands, nodes_by_id, top_k=5, random_inject_pos=True)
    t1 = json.loads(ex1["messages"][2]["content"])
    t2 = json.loads(ex2["messages"][2]["content"])
    assert t1["form"] == t2["form"]  # deterministic
    assert 0 <= t1["form"][0] < 5


def test_build_lora_dataset_controls_shuffle_drop_empty_and_weights(tmp_path):
    class _DummySL:
        nodes_by_id = {"c.work": {"id": "c.work", "label": "Work", "level": "coarse", "description": "work"}}
        parents_by_id = {}

        def shortlist(self, span, verb="", top_k=25):
            return [{"id": "c.work", "label": "Work", "level": "coarse", "description": "work", "parents": []}]

    neon_p = tmp_path / "samples_neon_b1.jsonl"
    qwen_p = tmp_path / "samples_qwen_b1.jsonl"
    neon_rows = []
    for i in range(20):
        neon_rows.append({
            "id": f"n{i}", "focus": "Alice", "text": f"Alice worked on project {i} in 2020.",
            "life_stage": "adult",
            "acts": [
                {"verb": "worked", "span": f"worked on project {i}", "actor": "focus", "status": "occurred", "agency": "producer", "relations": {"form": ["c.work"], "content": [], "outcome": [], "setting": []}},
                {"verb": "noted", "span": f"project {i}", "actor": "focus", "status": "occurred", "agency": "producer", "relations": {"form": [], "content": [], "outcome": [], "setting": []}},
            ],
        })
    qwen_rows = [
        {
            "id": f"q{i}", "focus": "Bob", "text": f"Bob led team {i} in 2021.",
            "life_stage": "adult",
            "acts": [{"verb": "led", "span": f"led team {i}", "actor": "focus", "status": "occurred", "agency": "producer", "relations": {"form": ["c.work"], "content": [], "outcome": [], "setting": []}}],
        }
        for i in range(20)
    ]
    neon_p.write_text("\n".join(json.dumps(r) for r in neon_rows) + "\n", encoding="utf-8")
    qwen_p.write_text("\n".join(json.dumps(r) for r in qwen_rows) + "\n", encoding="utf-8")

    out_dir = tmp_path / "lora_out"
    rep = tl.build_lora_dataset(
        [neon_p, qwen_p],
        out_dir,
        dev_path=tmp_path / "missing_dev.jsonl",
        filter_credentials=False,
        shuffle_seed=42,
        drop_empty_step3=True,
        step1_repeat=2,
        source_weights={"neon": 3},
        shortlister=_DummySL(),
    )
    assert rep["step3_dropped_empty"] == 20
    # Valid set must NOT be repeated by step1_repeat or source_weights
    assert rep["valid_step1"] == rep["valid_step3"]
    # Train set gets 2x step1_repeat and 3x neon multiplier
    assert rep["train_step1"] > rep["train_step3"]
    # Shuffle determinism check
    t1 = (out_dir / "train.jsonl").read_text(encoding="utf-8")
    tl.build_lora_dataset(
        [neon_p, qwen_p], out_dir, dev_path=tmp_path / "missing_dev.jsonl", filter_credentials=False,
        shuffle_seed=42, drop_empty_step3=True, step1_repeat=2, source_weights={"neon": 3}, shortlister=_DummySL(),
    )
    assert (out_dir / "train.jsonl").read_text(encoding="utf-8") == t1


def test_build_lora_dataset_task_step1_only_skips_shortlister(tmp_path):
    bp = tmp_path / "samples_test.jsonl"
    bp.write_text(
        json.dumps({
            "id": "s1_only_0",
            "focus": "Ada",
            "text": "Ada received a scholarship and designed a turbine.",
            "life_stage": "adult",
            "acts": [
                {"verb": "received", "span": "received a scholarship", "actor": "focus", "status": "occurred", "agency": "beneficiary", "relations": {"form": [], "content": [], "outcome": [], "setting": []}},
            ],
        }) + "\n",
        encoding="utf-8",
    )
    rep = tl.build_lora_dataset(
        [bp],
        tmp_path / "s1_out",
        dev_path=tmp_path / "missing_dev.jsonl",
        filter_credentials=False,
        task="step1",
    )
    assert rep["task"] == "step1"
    assert rep["step1_examples"] == 1
    assert rep["step3_examples"] == 0
    assert rep["train_step3"] == 0
    assert rep["valid_step3"] == 0


def test_build_step3_sft_example_injects_missing_gold():
    graph = {
        "nodes": [
            {"id": "f.dental_studies", "label": "Dental studies", "level": "fine", "description": "Tooth care", "aliases": []},
            {"id": "c.health", "label": "Health", "level": "coarse", "description": "Medical care", "aliases": []},
        ],
        "edges": [{"source": "f.dental_studies", "target": "c.health", "rel": "upstream"}],
    }
    nodes_by_id = {n["id"]: n for n in graph["nodes"]}
    act = {
        "verb": "studied",
        "span": "studied dentistry",
        "status": "occurred",
        "agency": "participant",
        "outcome_text": "",
        "outcome_strength": None,
        "no_leaf_fits": False,
        "relations": {"form": ["f.dental_studies"], "content": [], "outcome": [], "setting": []},
        "domain_weights": {"f.dental_studies": 0.9},
        "domain_confidences": {"f.dental_studies": 0.92},
    }
    # Start with only c.health in shortlist so f.dental_studies must be injected
    cands = [{"id": "c.health", "label": "Health", "level": "coarse", "description": "Medical care", "parents": []}]
    ex = tl.build_step3_sft_example(act, "She studied dentistry.", cands, nodes_by_id, top_k=5)
    assert [m["role"] for m in ex["messages"]] == ["system", "user", "assistant"]
    target = json.loads(ex["messages"][2]["content"])
    assert len(target["form"]) == 1
    assert target["form"][0] == 1  # injected index
    assert target["outcome"] == []
    assert target["outcome_strength"] is None
