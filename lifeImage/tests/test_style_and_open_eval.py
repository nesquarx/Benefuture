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

    # Variation Cue must live in user message, leaving system prefix byte-identical for cache hits
    from tools import local_runner as lr

    hdr = {"prefix": "STATIC SYSTEM PREFIX", "model": "local-mlx:mock"}
    m0 = lr._build_initial_messages(hdr, {"task_id": "t0-v0", "task_type": "domain_refine_events", "prompt_version": 3, "input_hash": "0" * 64, "variant": 0, "allowed_verdicts": ["accept_new_fine"], "input": {"x": 1}})
    m1 = lr._build_initial_messages(hdr, {"task_id": "t1-v0", "task_type": "domain_refine_events", "prompt_version": 3, "input_hash": "1" * 64, "variant": 0, "allowed_verdicts": ["accept_new_fine"], "input": {"x": 2}})
    assert m0[0]["content"] == hdr["prefix"]
    assert m1[0]["content"] == hdr["prefix"]
    assert "Variation Cue:" in m0[1]["content"]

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
    assert res["sector_hit_rate"] >= 0.9
    assert res["coarse_top3_hit_rate"] >= 0.9
    assert res["agency_match_rate"] >= 0.85
    assert set(res["by_genre"]) == {"resume", "biography", "prospectus", "open_internet"}
    assert len(res["per_sentence"]) == 24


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
    assert "fixed_sentence_streaks" in st
    audit_text = Path(mt["audit_path"]).read_text(encoding="utf-8")
    assert "## Open-Internet Random-50 Extraction Eval" in audit_text
    assert "## Fixed Regression Mastery & Retirement Check" in audit_text


def _make_synthetic_open_pool(path: Path, n: int = 120) -> None:
    templates = [
        ("biography", "she", "She earned her medical degree and treated rural clinic patients for twelve years."),
        ("resume", "the engineer", "Designed solar water pumps and supervised electrical technicians across regional farms."),
        ("prospectus", "graduates", "Program fellows complete laboratory chemistry training and publish peer-reviewed articles."),
        ("open_internet", "I", "My neighborhood group planted shade trees and organized evening cycling rides."),
    ]
    rows = []
    for i in range(n):
        genre, focus, base_txt = templates[i % len(templates)]
        rows.append(json.dumps({
            "id": f"oi.test.{i:03d}",
            "genre": genre,
            "text": f"{base_txt} (Cohort {i})",
            "focus": focus,
            "source": "wikipedia",
            "source_title": f"Entry {i}",
            "source_url": f"https://example.org/{i}",
            "retrieved": "2026-12-13",
        }))
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def test_classify_struggling_flags_edge_cases():
    reasons = ote.classify_struggling(
        {
            "band": "abstain",
            "confidence": 0.25,
            "domains": [],
            "verification_errors": ["missing domain"],
            "agency_mix": [{"agency": "participant", "weight": 0.45}],
        },
        bts_errors=["bad bts"],
    )
    for expected in ("abstain", "low_confidence", "bts_invalid", "verification_errors", "no_coarse_domain", "agency_unclear"):
        assert expected in reasons

    tie_reasons = ote.classify_struggling(
        {
            "band": "moderate",
            "confidence": 0.60,
            "domains": [
                {"domain": "c.cooking", "rel": "form", "weight": 0.51},
                {"domain": "c.shopping", "rel": "form", "weight": 0.49},
            ],
            "agency_mix": [{"agency": "producer", "weight": 0.85}],
        },
        bts_errors=[],
    )
    assert tie_reasons == ["domain_tie_or_flat"]


def test_evaluate_open_internet_milestone_sampling_and_disjoint_draws(tmp_path):
    clf = nx.NeurosymbolicClassifier(ROOT).fit()
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir(parents=True, exist_ok=True)

    missing_res = ote.evaluate_open_internet_milestone(
        clf,
        loop_dir=loop_dir,
        milestone=500,
        pool_path=tmp_path / "does_not_exist.jsonl",
    )
    assert missing_res["status"] == "pool_empty_or_exhausted"
    assert missing_res["sampled"] == 0

    pool_path = tmp_path / "open_internet_pool.jsonl"
    _make_synthetic_open_pool(pool_path, n=120)

    r1 = ote.evaluate_open_internet_milestone(clf, loop_dir=loop_dir, milestone=500, sample_size=50, pool_path=pool_path)
    assert r1["status"] == "ok"
    assert r1["sampled"] == 50
    assert r1["pool_unseen_before"] == 120
    assert r1["pool_unseen_after"] == 70
    assert Path(r1["out_path"]).exists()
    assert Path(r1["struggling_path"]).exists()

    # Same seed reproduces exact same draw; fresh draw without seed from remaining 70 is disjoint
    r1_rep = ote.evaluate_open_internet_milestone(
        clf,
        loop_dir=loop_dir,
        milestone=501,
        sample_size=50,
        pool_path=pool_path,
        seed=r1["seed"],
    )
    assert r1_rep["sampled_ids"] == r1["sampled_ids"]

    r2 = ote.evaluate_open_internet_milestone(
        clf,
        loop_dir=loop_dir,
        milestone=1000,
        sample_size=50,
        pool_path=pool_path,
        seen_ids=set(r1["sampled_ids"]),
    )
    assert r2["sampled"] == 50
    assert set(r1["sampled_ids"]).isdisjoint(set(r2["sampled_ids"]))
    assert r2["low_pool_warning"] is True


def test_fixed_mastery_retirement_and_hard_case_promotion(tmp_path):
    sentences_p = tmp_path / "fixed.jsonl"
    retired_p = tmp_path / "retired.jsonl"
    hard_p = tmp_path / "hard.jsonl"

    rows = [
        {"id": "f1", "genre": "resume", "text": "Tutored undergraduate math students in Pune.", "focus": "the tutor", "expected_sectors": ["s.learning"], "expected_coarse_any": ["c.tutoring_teaching"], "expected_agency": "producer"},
        {"id": "f2", "genre": "biography", "text": "Worked on ambiguous tasks daily.", "focus": "she", "expected_sectors": ["s.work"], "expected_coarse_any": ["c.employment_job"], "expected_agency": "producer"},
    ]
    sentences_p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    state: dict = {}
    m1 = ote.update_fixed_mastery(state, {"per_sentence": [{"id": "f1", "passed_all": True}, {"id": "f2", "passed_all": False}]}, retire_after_milestones=2)
    assert m1["ready_to_retire"] == []
    m2 = ote.update_fixed_mastery(state, {"per_sentence": [{"id": "f1", "passed_all": True}, {"id": "f2", "passed_all": True}]}, retire_after_milestones=2)
    assert m2["ready_to_retire"] == ["f1"]

    ret = ote.retire_mastered_sentences(m2["ready_to_retire"], sentences_path=sentences_p, retired_path=retired_p, milestone=1000)
    assert ret["retired_count"] == 1
    assert ret["retired_ids"] == ["f1"]
    assert ret["remaining_count"] == 1
    assert [r["id"] for r in ote.load_eval_sentences(sentences_p)] == ["f2"]
    assert [r["id"] for r in ote.load_eval_sentences(retired_p)] == ["f1"]

    prom = ote.promote_hard_cases(
        [
            {
                "id": "oi.hard.01",
                "genre": "resume",
                "text": "Led cross-border grid stabilization engineers across Kyushu substations.",
                "focus": "the engineer",
                "expected_sectors": ["s.work", "s.technology"],
                "expected_coarse_any": ["c.employment_job", "c.it_operations"],
                "expected_agency": "producer",
            }
        ],
        hard_cases_path=hard_p,
        milestone=500,
    )
    assert prom["added_count"] == 1
    clf = nx.NeurosymbolicClassifier(ROOT).fit()
    heval = ote.evaluate_hard_cases(clf, hard_cases_path=hard_p)
    assert heval["total"] == 1
    assert heval["bts_invalid"] == 0


def test_ingest_cycle_runs_open_eval50_at_milestone(tmp_path):
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir(parents=True, exist_ok=True)
    _make_synthetic_open_pool(loop_dir / "open_internet_pool.jsonl", n=120)

    from tests.test_local_loop import CycleMockBackend

    ll.save_state(loop_dir, {
        "cycle": 0,
        "seen_domain_ids": [],
        "seen_spec_ids": [],
        "seen_rarity_ids": [],
        "seen_open_eval_ids": [],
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
    mt = summary["milestone_triggered"]
    assert mt["open_eval50"]["status"] == "ok"
    assert mt["open_eval50"]["sampled"] == 50
    st = ll.load_state(loop_dir)
    assert len(st["seen_open_eval_ids"]) == 50
    assert st["fixed_mastery_milestones"] == [225]
    assert len(st["fixed_sentence_streaks"]) == 24


def test_milestone_sample_is_random_per_draw_and_reproducible_by_seed(tmp_path):
    pool = [{"id": f"e{i}", "statement": f"Person {i} did thing {i}."} for i in range(300)]
    a, _ = ll._write_milestone_audit(tmp_path / "a", 500, pool, [], [])
    b, _ = ll._write_milestone_audit(tmp_path / "b", 500, pool, [], [])
    c, _ = ll._write_milestone_audit(tmp_path / "c", 500, pool, [], [], seed=7)
    d, _ = ll._write_milestone_audit(tmp_path / "d", 500, pool, [], [], seed=7)
    ids = lambda p: [json.loads(l)["id"] for l in p.read_text().splitlines() if l.strip()]
    assert len(set(ids(a))) == 50 and ids(a) != ids(b)
    assert ids(c) == ids(d)
