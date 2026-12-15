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
    assert len(parts) == 2 and len(got) == len(set(got)) == 37 and dis <= set(got)  # once variant 2 is answered, resolved stems leave the disagreements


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


def test_the_cand7_blind_batches_cover_all_103_and_the_v2_rarity_batches_the_95_unsourced_without_hints_of_intent():
    ids = {r["id"] for r in _eligible()}
    blind = _parts("blind.v12.cand7.part?.jsonl")
    assert len(blind) == 5
    got_b = []
    for pb in blind:
        tb = _jl(pb)[1:]
        assert 20 <= len(tb) <= 21 and _jl(pb)[0]["prompt_version"] == 12
        got_b += [t["input"]["item"]["id"] for t in tb]
        text = pb.read_text(encoding="utf-8")
        for banned in ("domain_proposal", "upstream", "relevance", "track_proposal", "runner_track", "data/gold", "label_match", "data/library", "intended"):
            assert banned not in text.split("\n", 1)[1], (pb.name, banned)
    assert set(got_b) == ids and len(got_b) == len(set(got_b)) == 103
    assert set(json.loads((BATCHES / "candidate_stage7.manifest.json").read_text())["events"]) == ids
    got_r = set()
    for pr in _parts("candidate_event_rarity.v2.cand7*.part?.jsonl"):
        text = pr.read_text(encoding="utf-8")
        for banned in ("domain_proposal", "relevance", "track_proposal", "runner_track", "data/gold", "data/library", "intended", "provenance", "population"):
            assert banned not in text.split("\n", 1)[1], (pr.name, banned)
        got_r |= {t["input"]["event_id"] for t in _jl(pr)[1:]}
    assert got_r <= ids and len(got_r) == 95


def test_a_runner_can_no_longer_source_a_rarity_the_v1_verdict_is_gone():  # LI.139: runners approximate from anchors, code computes; no runner url, quote or rate
    assert er.VERDICTS == ("approximated", "no_basis") and er.VERSION == 2 and not hasattr(er, "SOURCED_KEYS")
