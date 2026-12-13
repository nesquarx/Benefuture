"""Tests for `lifeimage/style_diversity.py`, `lifeimage/open_text_eval.py`, and 500-entry milestone auto-pause."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import neurosymbolic_extract as nx
from lifeimage import open_text_eval as ote
from lifeimage import style_diversity as sd
from tools import local_loop as ll


def test_style_directive_and_audit():
    cues = {sd.style_directive_for_task(f"task-{i}", "source_statement") for i in range(12)}
    assert len(cues) >= 4
    dre_cue = sd.style_directive_for_task("task-0", "domain_refine_events")
    assert "4 DIFFERENT grammatical voices" in dre_cue

    audit = sd.audit_style_diversity([
        "I finished my carpentry apprenticeship in Osaka last autumn.",
        "Led a clinic vaccination team across rural Kaduna District.",
        "Meera enrolled in evening nursing courses at Pune College.",
        "Workers were registered at the regional tax bureau in Lima.",
    ])
    assert audit["total"] == 4
    assert audit["unique_styles"] >= 3
    assert audit["repeated_openings"] == 0


def test_open_text_eval_runs_on_all_24_sentences():
    clf = nx.NeurosymbolicClassifier(ROOT).fit()
    res = ote.evaluate_open_text(clf)
    assert res["total"] == 24
    assert res["bts_invalid"] == 0
    assert res["coverage"] >= 0.9
    assert res["sector_hit_rate"] > 0.2
    assert res["coarse_top3_hit_rate"] > 0.1
    assert set(res["by_genre"]) == {"resume", "biography", "prospectus", "open_internet"}


def test_milestone_auto_pause_writes_random_50_sample_and_ack_clears(tmp_path):
    loop_dir = tmp_path / "loop"
    from tests.test_local_loop import CycleMockBackend

    # Set milestone_next=250 so bank_v4 (~223) + local events triggers immediately at milestone 250
    ll.save_state(loop_dir, {
        "cycle": 0,
        "seen_domain_ids": [],
        "seen_spec_ids": [],
        "seen_rarity_ids": [],
        "agreed_proposals_count": 0,
        "disagreements_count": 0,
        "candidate_events_count": 0,
        "drafted_events_count": 0,
        "milestone_next": 225,
    })
    summary = ll.run_cycle_with_backend(
        CycleMockBackend(),
        root=ROOT,
        loop_dir=loop_dir,
        domains_per_cycle=2,
        events_per_cycle=2,
        rarity_per_cycle=2,
        run_profiles=False,
        milestone_every=500,
    )
    assert summary["paused_for_review"] is True
    mt = summary["milestone_triggered"]
    assert mt["milestone"] == 225
    sample_lines = [l for l in Path(mt["sample_path"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(sample_lines) == 50
    assert Path(mt["audit_path"]).exists()

    rc = ll.main(["--loop-dir", str(loop_dir), "--ack-milestone", "225"])
    assert rc == 0
    st = ll.load_state(loop_dir)
    assert st["paused_for_review"] is False and st["pending_milestone"] is None
    assert st["milestone_next"] == 725


def test_milestone_sample_is_random_per_draw_and_reproducible_by_seed(tmp_path):
    pool = [{"id": f"e{i}", "statement": f"Person {i} did thing {i}."} for i in range(300)]
    a, _ = ll._write_milestone_audit(tmp_path / "a", 500, pool, [], [])
    b, _ = ll._write_milestone_audit(tmp_path / "b", 500, pool, [], [])
    c, _ = ll._write_milestone_audit(tmp_path / "c", 500, pool, [], [], seed=7)
    d, _ = ll._write_milestone_audit(tmp_path / "d", 500, pool, [], [], seed=7)
    ids = lambda p: [json.loads(l)["id"] for l in p.read_text().splitlines() if l.strip()]
    assert len(set(ids(a))) == 50 and ids(a) != ids(b)
    assert ids(c) == ids(d)
