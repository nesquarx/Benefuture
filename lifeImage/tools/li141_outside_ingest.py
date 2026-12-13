#!/usr/bin/env python3
"""Ingest the v4 outside-group answers into data/library/li141/outside_approx.json (LI.141c): `rarity_gates.ingest_outside`, agreement within `rarity.allage.outside_agree_factor`, else held loudly.
  python3 tools/li141_outside_ingest.py [--write]     prints accepted and held events; --write stores the accepted ones (the held ones stay counted zero, a degraded entry in the bank build)"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lifeimage import rarity_gates as rg  # noqa: E402

BL = ROOT / "data" / "batches" / "library"
NAMES = ("outside10", "outside10v1")


def _jl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def run():
    tasks = [t for n in NAMES for t in _jl(BL / f"candidate_event_rarity.v4.{n}.jsonl")[1:]]
    answers = [a for n in NAMES for a in _jl(BL / f"candidate_event_rarity.v4.{n}.answers.jsonl")]
    return rg.ingest_outside(tasks, answers)


if __name__ == "__main__":
    acc, held = run()
    for k, v in acc.items():
        print("accepted", k, v["share"], v["note"])
    for h in held:
        print("held", h["event"], h["reason"])
    if "--write" in sys.argv:
        rg.OUTSIDE.write_text(json.dumps(acc, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
