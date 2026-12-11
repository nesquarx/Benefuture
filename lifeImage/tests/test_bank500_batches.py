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
