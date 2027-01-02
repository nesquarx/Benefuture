"""Unit tests for the local Qwen-35B LI.146 Grow-Loop Quality Guard (CI-safe, zero network)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_grow_guard as gg


def _bank_item(pid: str, text: str = "Maya Lin designed a memorial in Washington DC.", focus: str = "Maya Lin") -> dict:
    return {
        "id": pid,
        "focus": focus,
        "text": text,
        "review_status": "needs_review",
        "acts": [
            {
                "verb": "designed",
                "span": "designed a memorial",
                "actor": "focus",
                "status": "occurred",
                "relations": {"form": ["f.architecture"], "content": [], "outcome": [], "setting": []},
                "confidence": 0.9,
            }
        ],
    }


def _map_item(nid: str = "f.gardening", label: str = "Gardening") -> dict:
    return {
        "id": nid,
        "label": label,
        "description": "Planting, weeding, and harvesting vegetables or flowers in a home or community garden.",
        "aliases": ["home gardening"],
        "parents": ["Home and household life"],
    }


def test_good_items_pass_through_to_accepted(tmp_path):
    cfg = gg.GrowGuardConfig(li146_dir=tmp_path)
    accepted = tmp_path / "accepted.jsonl"
    items = [_bank_item("p1"), _bank_item("p2")]
    rep = gg.process_batch(
        "bank",
        items,
        cfg=cfg,
        valid_ids={"f.architecture"},
        accepted_out=accepted,
        llm_fn=lambda s, u: {"verdict": "good", "category": "clean", "reason": "ok", "confidence": 0.95},
    )
    assert rep["status"] == "OK"
    assert rep["good"] == 2 and rep["bad"] == 0 and rep["severe"] == 0
    assert len(accepted.read_text().splitlines()) == 2
    assert gg.load_state(cfg)["bank_checked_total"] == 2


def test_bad_items_quarantined_and_milestone_triggers_bulk_fix_due(tmp_path):
    cfg = gg.GrowGuardConfig(li146_dir=tmp_path, bank_milestone=5, map_milestone=3, min_n_for_rate_pause=20)
    # First batch of 4 bank items: 3 good, 1 bad -> OK, no milestone yet
    items = [_bank_item(f"p{i}") for i in range(4)]

    def fake_llm(s, u):
        if '"id": "p3"' in u:
            return {"verdict": "bad", "category": "minor_style", "reason": "slightly coarse", "confidence": 0.7}
        return {"verdict": "good", "category": "clean", "reason": "ok", "confidence": 0.95}

    r1 = gg.process_batch("bank", items, cfg=cfg, valid_ids={"f.architecture"}, llm_fn=fake_llm)
    assert r1["status"] == "OK"
    assert r1["bulk_fix_due"] is False

    # Cross bank milestone=5 with 2 more good items -> BULK_FIX_DUE because bad queue is non-empty
    r2 = gg.process_batch(
        "bank",
        [_bank_item("p4"), _bank_item("p5")],
        cfg=cfg,
        valid_ids={"f.architecture"},
        llm_fn=lambda s, u: {"verdict": "good", "category": "clean", "reason": "ok", "confidence": 0.95},
    )
    assert r2["status"] == "BULK_FIX_DUE"
    assert r2["bulk_fix_due"] is True
    assert gg.build_guard_summary(cfg)["bank_bad_queued"] == 1


def test_single_severe_triggers_immediate_pause_and_resume_clears(tmp_path):
    cfg = gg.GrowGuardConfig(li146_dir=tmp_path)
    rep = gg.process_batch(
        "map",
        [_map_item("f.mixology", "Cocktail preparation")],
        cfg=cfg,
        llm_fn=lambda s, u: {"verdict": "severe", "category": "wiki_homonym", "reason": "TV sitcom", "confidence": 0.99},
    )
    assert rep["status"] == "PAUSE_FOR_SYSTEMIC_FIX"
    assert cfg.pause_path.exists()
    assert gg.load_state(cfg)["paused"] is True

    # Subsequent batch is refused while paused
    r_blocked = gg.process_batch(
        "map",
        [_map_item()],
        cfg=cfg,
        llm_fn=lambda s, u: {"verdict": "good", "category": "clean", "reason": "ok", "confidence": 0.9},
    )
    assert r_blocked["status"] == "PAUSED"

    # --resume clears pause cleanly
    rc = gg.main(["--li146-dir", str(tmp_path), "--resume"])
    assert rc == 0
    assert gg.load_state(cfg)["paused"] is False
    assert not cfg.pause_path.exists()


def test_systemic_category_spike_triggers_pause(tmp_path):
    cfg = gg.GrowGuardConfig(li146_dir=tmp_path, systemic_category_threshold=5)
    items = [_map_item(f"f.n{i}", f"Field {i}") for i in range(6)]
    rep = gg.process_batch(
        "map",
        items,
        cfg=cfg,
        llm_fn=lambda s, u: {"verdict": "bad", "category": "wrong_parent", "reason": "bad edge", "confidence": 0.9},
    )
    assert rep["status"] == "PAUSE_FOR_SYSTEMIC_FIX"
    assert any("systemic_category=wrong_parent" in r for r in rep["pause_reasons"])


def test_deterministic_precheck_catches_dev_overlap_and_homonym_without_llm(tmp_path):
    cfg = gg.GrowGuardConfig(li146_dir=tmp_path)
    called = []

    def fail_if_called(s, u):
        called.append(True)
        return {"verdict": "good", "category": "clean", "reason": "ok", "confidence": 1.0}

    # Bank dev_overlap
    b_rep = gg.process_batch(
        "bank",
        [_bank_item("dev_1")],
        cfg=cfg,
        valid_ids={"f.architecture"},
        dev_ids={"dev_1"},
        llm_fn=fail_if_called,
    )
    assert b_rep["severe"] == 1
    assert b_rep["status"] == "PAUSE_FOR_SYSTEMIC_FIX"
    assert not called

    # Resume and test map wiki_homonym precheck
    gg.main(["--li146-dir", str(tmp_path), "--resume"])
    homonym = {
        "id": "f.cocktail_prep",
        "label": "Cocktail preparation",
        "description": "Mixology is an American sitcom that aired during the 2013-14 television season.",
        "aliases": [],
        "parents": ["Cooking and food preparation"],
    }
    m_rep = gg.process_batch("map", [homonym], cfg=cfg, llm_fn=fail_if_called)
    assert m_rep["severe"] == 1
    assert m_rep["categories"] == {"wiki_homonym": 1}
    assert not called


def test_sealed_test_guard_blocks_cli(tmp_path):
    with pytest.raises(ValueError, match="sealed"):
        gg.main(["--li146-dir", str(tmp_path), "--kind", "bank", "--input", "lifeImage/data/library/li146/paragraphs_test.jsonl", "--dry-run"])


def test_parse_verdict_json_preserves_suggestions():
    raw = (
        '<think>hmm</think>'
        '{"verdict":"bad","category":"wrong_parent","reason":"bad edge","confidence":0.9,'
        '"suggested_description":"Scientific study of amphibians and reptiles.",'
        '"suggested_parents":["Biology and life sciences"],'
        '"suggested_relations":["Ecology and environmental science"]}'
    )
    res = gg._parse_verdict_json(raw)
    assert res["verdict"] == "bad"
    assert res["suggested_description"] == "Scientific study of amphibians and reptiles."
    assert res["suggested_parents"] == ["Biology and life sciences"]
    assert res["suggested_relations"] == ["Ecology and environmental science"]


def test_eval_all_resumable_skips_completed_ids(tmp_path):
    out_all = tmp_path / "eval_all.jsonl"
    calls = []

    def fake_llm(s, u):
        calls.append(json.loads(u)["id"])
        return {
            "verdict": "bad",
            "category": "stub",
            "reason": "needs better definition",
            "confidence": 0.85,
            "suggested_description": "Improved plain-English field definition.",
            "suggested_parents": ["Biology and life sciences"],
            "suggested_relations": ["Ecology"],
        }

    items = [_map_item("f.a", "Field A"), _map_item("f.b", "Field B")]
    r1 = gg.eval_all_resumable("map", items[:1], out_all, cfg=gg.GrowGuardConfig(li146_dir=tmp_path), llm_fn=fake_llm)
    assert r1["newly_evaluated"] == 1 and r1["with_suggestions"] == 1

    r2 = gg.eval_all_resumable("map", items, out_all, cfg=gg.GrowGuardConfig(li146_dir=tmp_path), llm_fn=fake_llm)
    assert r2["resumed_from"] == 1 and r2["newly_evaluated"] == 1
    assert calls == ["f.a", "f.b"]
    assert len(out_all.read_text().splitlines()) == 2


def test_format_bank_item_preserves_entity_kind():
    f_org = gg._format_bank_item_for_llm({"id": "o1", "focus": "CERN", "entity_kind": "organisation", "acts": []}, {})
    f_def = gg._format_bank_item_for_llm({"id": "p1", "focus": "Ada", "acts": []}, {})
    assert f_org["entity_kind"] == "organisation"
    assert f_def["entity_kind"] == "person"


def test_summarize_guard_failures_ranks_categories_and_writes_digest(tmp_path):
    results = [
        {"id": "p1", "verdict": "good", "category": "ok", "reason": ""},
        {"id": "p2", "verdict": "bad", "category": "wrong_domain_slot", "reason": "f.region_tibet in content"},
        {"id": "p3", "verdict": "bad", "category": "wrong_domain_slot", "reason": "setting mismatch"},
        {"id": "p4", "verdict": "bad", "category": "credential_as_domain", "reason": "BSc missed credential slot"},
        {"id": "p5", "verdict": "severe", "category": "nsfw_content", "reason": "explicit text"},
    ]
    digest = gg.summarize_guard_failures(results)
    assert digest["total"] == 5
    assert digest["good"] == 1
    assert digest["bad"] == 3
    assert digest["severe"] == 1
    assert digest["pass_rate"] == 0.2
    assert digest["top_issues"][0]["category"] == "wrong_domain_slot"
    assert digest["top_issues"][0]["count"] == 2
    assert "f.region_*" in digest["top_issues"][0]["hint"]
    assert len(digest["top_issues"][0]["examples"]) == 2

