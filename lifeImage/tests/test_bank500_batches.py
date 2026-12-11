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
