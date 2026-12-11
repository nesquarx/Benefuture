"""Batches toward the 500-entry bank: wave 2 variant 2, wave 3 standards refinement, final-match stage 7 (batch files are gitignored, forced in)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BATCHES = ROOT / "data" / "batches"
LI130 = ROOT / "data" / "library" / "li130"


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def test_wave2_variant2_holds_exactly_the_37_disagreements_blind_on_the_v3_prompt():
    parts = sorted(BATCHES.glob("domain_refine_events.v3.wave2v2.part*.jsonl"))
    parts = [p for p in parts if not p.name.endswith(".answers.jsonl")]
    dis = {d["source_task_ids"][0][:-3] for d in _jl(LI130 / "promotion_disagreements.jsonl") if d["source_task_ids"][0][:-3] in
           {t["task_id"][:-3] for b in BATCHES.glob("domain_refine_events.v3.wave2.part??.jsonl") for t in _jl(b)[1:]}}
    got = []
    for p in parts:
        L = _jl(p)
        assert L[0]["model"] == "haiku" and L[0]["prompt_version"] == 3 and len(L) - 1 <= 25
        assert all(t["variant"] == 2 and t["task_id"].endswith("-v2") for t in L[1:])
        text = p.read_text(encoding="utf-8").split("\n", 1)[1]
        assert "verdict_confidence" not in text and "keyword_parents" not in text  # blind: no earlier answer, no keyword guess
        got += [t["task_id"][:-3] for t in L[1:]]
    assert len(parts) == 2 and len(got) == len(set(got)) == 37 and set(got) == dis


def _tasks(pattern, prompt=3):
    out = {}
    for p in sorted(BATCHES.glob(pattern)):
        if p.name.endswith(".answers.jsonl"):
            continue
        L = _jl(p)
        assert L[0]["model"] == "haiku" and prompt in (None, L[0]["prompt_version"])
        out[p.name] = L[1:]
    return out


def test_wave3_holds_every_standards_pool_row_once_in_parts_of_about_25_and_nothing_from_earlier_waves():
    parts = _tasks("domain_refine_events.v3.wave3.part??.jsonl")
    tasks = [t for ts in parts.values() for t in ts]
    pool = {r["id"]: r for r in _jl(LI130 / "standard_candidates.jsonl")}
    ids = [t["input"]["candidate"]["id"] for t in tasks]
    assert len(parts) == 14 and len(ids) == len(set(ids)) == len(pool) == 339 and set(ids) == set(pool)
    assert all(23 <= len(ts) <= 26 for ts in parts.values())
    earlier = {t["input"]["candidate"]["id"] for name, ts in _tasks("domain_refine_events.v[23].*.jsonl", None).items() if ".wave3" not in name for t in ts}
    assert not earlier & set(ids)
    assert all(t["variant"] == 0 and t["task_id"].endswith("-v0") for t in tasks)


def test_wave3_runners_see_the_standard_parent_never_the_keyword_guesses():
    for p in sorted(BATCHES.glob("domain_refine_events.v3.wave3*.part??.jsonl")):
        text = p.read_text(encoding="utf-8")
        for banned in ("keyword_parents", "near_existing", "proposed_parents", "data/gold", "label_match", "data/library"):
            assert banned not in text, (p.name, banned)
        for t in _jl(p)[1:]:
            c = t["input"]["candidate"]
            assert c["standard_parent"] and c["kind"] == "li130_standard_candidate" and c["source_url"].startswith("http")


def test_wave3_variant1_mirrors_every_task_blind_in_14_parts():
    v0 = {t["input_hash"] for ts in _tasks("domain_refine_events.v3.wave3.part??.jsonl").values() for t in ts}
    v1 = _tasks("domain_refine_events.v3.wave3v1.part??.jsonl")
    tasks = [t for ts in v1.values() for t in ts]
    assert len(v1) == 14 and {t["input_hash"] for t in tasks} == v0 and len(tasks) == 339
    assert all(t["variant"] == 1 and t["task_id"].endswith("-v1") for t in tasks)
    assert all("verdict" not in json.dumps(t["input"]) for t in tasks)


# --- stage 7 preparation: the candidate events need a blind extraction and a sourced rarity before the final match ---------------------------------
import importlib.util  # noqa: E402

from lifeimage import event_rarity as er  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402
from lifeimage.validate import ValidationError  # noqa: E402

import pytest  # noqa: E402

BANK = ROOT / "data" / "library" / "event_types_v4_events.jsonl"


def _eligible():
    return er.eligible_rows(_jl(LI130 / "promoted_event_queue.jsonl"), _jl(BANK))


def test_the_final_match_cannot_admit_an_unsourced_candidate_event():
    """Why stage 7 is not built from the queue as it stands: no candidate event has sourced rarity, and the gate needs it."""
    rows = _eligible()
    assert len(rows) == 103 and all(r["share_pure"] is None and r["source"] is None for r in rows)
    from lifeimage.governed import governed
    from lifeimage import library as lb
    assert lb.estimate_confidence_cap() < governed("bank.gate.rarity")  # an estimate can never pass the rarity gate


def test_eligible_rows_are_relevant_promoted_and_not_in_the_bank():
    rows = _eligible()
    bank = _jl(BANK)
    assert all(r["relevant"] is True and r["domain_proposal"]["agreed"] for r in rows)
    assert not {r["statement"] for r in rows} & {b["statement"] for b in bank}


def _parts(pattern):
    return [p for p in sorted(BATCHES.glob(pattern)) if not p.name.endswith(".answers.jsonl")]


def test_the_cand7_batches_pair_up_and_show_runners_nothing_but_the_statement_hints():
    ids = {r["id"] for r in _eligible()}
    blind, rarity = _parts("blind.v12.cand7.part?.jsonl"), _parts("candidate_event_rarity.v1.cand7.part?.jsonl")
    assert len(blind) == len(rarity) == 5
    got_b, got_r = [], []
    for pb, pr in zip(blind, rarity):
        tb, tr = _jl(pb)[1:], _jl(pr)[1:]
        assert 20 <= len(tb) == len(tr) <= 21
        assert [t["input"]["item"]["id"] for t in tb] == [t["input"]["event_id"] for t in tr]
        got_b += [t["input"]["item"]["id"] for t in tb]
        got_r += [t["input"]["event_id"] for t in tr]
        assert _jl(pb)[0]["prompt_version"] == 12 and _jl(pr)[0]["task_type"] == "candidate_event_rarity"
        for p in (pb, pr):
            text = p.read_text(encoding="utf-8")
            for banned in ("domain_proposal", "upstream", "relevance", "track_proposal", "runner_track", "data/gold", "label_match", "data/library", "intended"):
                assert banned not in text.split("\n", 1)[1], (p.name, banned)
    assert set(got_b) == set(got_r) == ids and len(got_b) == len(set(got_b)) == 103
    assert set(json.loads((BATCHES / "candidate_stage7.manifest.json").read_text())["events"]) == ids


def _task_and_answer(**over):
    row = _eligible()[0]
    t = _jl(sorted(BATCHES.glob("candidate_event_rarity.v1.cand7.part0.jsonl"))[0])[1]
    pv = {"share_engaged": 0.3, "share_pure": 0.3, "basis": "30% of adults got the shot; Example Statistics Office table X, 2022", "cohort": "all", "confidence": 0.8,
          "source": {"kind": "statistic", "name": "Example Statistics Office table X", "url": "https://example.org/tableX", "year": 2022, "region": "EU-27"},
          "denominator": {"population": "EU-27 population", "share_of_population": 1.0, "source": "https://example.org/pop"}}
    a = {"task_id": t["task_id"], "task_type": er.TASK, "input_hash": t["input_hash"], "variant": 0, "model": "haiku", "prompt_version": 1, "verdict": "sourced",
         "reason": "the national table measures it", "prevalence": pv, "quote": "30.0 per cent of adults", "retrieved_on": "2026-12-11", "stock_or_flow": "flow",
         "frequency": None, "duration": None, "duration_basis": None}
    a.update(over)
    return row, t, a


def test_a_sourced_answer_is_ingested_unverified_and_becomes_an_event_the_final_match_can_read():
    row, t, a = _task_and_answer()
    rows, summary = er.ingest([row], [t], [a])
    assert summary == {"answered": 1, "sourced": 1, "unsourced": 0}
    r = rows[0]
    assert r["status"] == "sourced_unverified" and r["share_pure"] == 0.3 and r["confidence"] == 0.8 and r["stock_or_flow"] == "flow"
    ev = er.to_event(r)
    src = fm.source_from_event(ev)
    assert src["id"] == row["id"] and src["statement"] == row["statement"] and src["notes"]["prevalence"]["source"]["url"] == "https://example.org/tableX"
    assert fm.denominator_check(src)[0] == "ok" and src["intended_domains"][0]["id"] == row["domain_proposal"]["id"]


@pytest.mark.parametrize("over,why", [
    ({"prevalence": None}, "prevalence"),
    ({"quote": ""}, "quote"),
    ({"retrieved_on": "yesterday"}, "retrieved_on"),
    ({"stock_or_flow": "both"}, "stock_or_flow"),
    ({"verdict": "estimated"}, "verdict"),
])
def test_a_sourced_answer_without_its_evidence_is_refused(over, why):
    _, t, a = _task_and_answer(**over)
    with pytest.raises(ValidationError, match=why):
        er.validate_answer(a, t)


def test_an_estimate_or_an_http_url_or_a_missing_denominator_is_never_a_sourced_answer():
    _, t, a = _task_and_answer()
    for mut in (lambda p: p["source"].update(kind="estimate", name=None, url=None), lambda p: p["source"].update(url="http://example.org/x"),
                lambda p: p.pop("denominator"), lambda p: p.update(confidence=1.0), lambda p: p.update(share_pure=0.0)):
        _, t, a = _task_and_answer()
        mut(a["prevalence"])
        with pytest.raises(ValidationError):
            er.validate_answer(a, t)


def test_an_unsourced_answer_leaves_the_row_awaiting_and_carries_no_figure():
    row, t, a = _task_and_answer(verdict="unsourced", prevalence=None, quote=None, retrieved_on=None, stock_or_flow=None, reason="no table opens for this")
    rows, summary = er.ingest([row], [t], [a])
    assert summary["unsourced"] == 1 and rows[0]["status"] == "awaiting_rarity_sourcing" and rows[0]["share_pure"] is None
    with pytest.raises(ValidationError):
        er.to_event(rows[0])
    _, t, bad = _task_and_answer(verdict="unsourced", quote="a figure")
    with pytest.raises(ValidationError):
        er.validate_answer(bad, t)
