#!/usr/bin/env python3
"""Build, check or ingest the batches that make candidate events ready for the final match (stage 7): a blind v12 extraction and a sourced-rarity step.

  --build                      write, for the relevant promoted candidate events not in the bank, `blind.v12.cand7.partN.jsonl` (roles and labels from the statement alone) and
                               `candidate_event_rarity.v1.cand7.partN.jsonl` (the sourced share), the same rows in the same parts, plus `candidate_stage7.manifest.json`
  --check BATCH ANSWERS        validate rarity answers (prints ok or one error per line)
  --ingest BATCH ANSWERS       apply rarity answers to the promoted queue (dry run; --write rewrites data/library/li130/promoted_event_queue.jsonl)
  --events OUT.jsonl           write the event rows (`final_match.source_from_event` shape) of the sourced rows, for the stage 7 builder

The final match (`tools/build_final_match_batches.py --events OUT.jsonl --blind-batch ... --blind-answers ...`) runs only once both kinds have answers and a sample of the sourced urls
was fetched and confirmed (rows are `sourced_unverified` until then).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import event_rarity as er  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402
from lifeimage import two_pass as tp  # noqa: E402

QUEUE = ROOT / "data/library/li130/promoted_event_queue.jsonl"
BANK = ROOT / "data/library/event_types_v4_events.jsonl"
OUT = ROOT / "data/batches"
PART = 21  # near-equal parts of at most 21 (103 rows: 5 parts), so no short tail
BLIND_VERSION = 12


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def parts_of(rows: list[dict], size: int = PART) -> list[list[dict]]:
    n = -(-len(rows) // size)
    q, r = divmod(len(rows), n) if n else (0, 0)
    out, i = [], 0
    for k in range(n):
        m = q + (1 if k < r else 0)
        out.append(rows[i:i + m])
        i += m
    return out


def blind_item(row: dict) -> dict:
    return {"id": row["id"], "text": row["statement"], "focus": row.get("focus")}  # what the blind extractor may read: never notes, domain or intent


def build(queue: Path = QUEUE, bank: Path = BANK, out: Path = OUT) -> dict:
    rows = er.eligible_rows(_jsonl(queue), _jsonl(bank))
    out.mkdir(parents=True, exist_ok=True)
    names = {"blind": [], "rarity": []}
    for i, part in enumerate(parts_of(rows)):
        b = tp.build_blind_batches([blind_item(r) for r in part], variants=1, max_tasks=len(part), prompt_version=BLIND_VERSION, model="haiku")
        (lines,) = b.values()
        p = out / f"blind.v{BLIND_VERSION}.cand7.part{i}.jsonl"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        names["blind"].append(p.name)
        p = out / f"{er.TASK}.v{er.VERSION}.cand7.part{i}.jsonl"
        p.write_text("\n".join(er.build_batch(part)) + "\n", encoding="utf-8")
        names["rarity"].append(p.name)
    man = {"stage": "cand7", "events": [r["id"] for r in rows], "n": len(rows), "batches": names,
           "check_rarity": f"python3 tools/build_event_rarity_batch.py --check BATCH.jsonl BATCH.answers.jsonl",
           "ingest_rarity": "python3 tools/build_event_rarity_batch.py --ingest BATCH.jsonl BATCH.answers.jsonl --write"}
    (out / "candidate_stage7.manifest.json").write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    return man


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--check", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
    ap.add_argument("--ingest", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
    ap.add_argument("--events", type=Path, default=None)
    ap.add_argument("--queue", type=Path, default=QUEUE)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.check:
        errs = er.check_answers(a.check[0].read_text(encoding="utf-8").splitlines(), a.check[1].read_text(encoding="utf-8").splitlines())
        print("\n".join(errs) or "ok")
        raise SystemExit(1 if errs else 0)
    if a.ingest:
        batch, answers = a.ingest
        errs = er.check_answers(batch.read_text(encoding="utf-8").splitlines(), answers.read_text(encoding="utf-8").splitlines())
        if errs:
            sys.exit("\n".join(errs))
        rows, summary = er.ingest(_jsonl(a.queue), _jsonl(batch)[1:], _jsonl(answers))
        if a.write:
            a.queue.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
        print(json.dumps(summary))
        return
    if a.events:
        ev = [er.to_event(r) for r in _jsonl(a.queue) if r.get("rarity_notes")]
        a.events.write_text("".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in ev), encoding="utf-8")
        print(f"{len(ev)} events -> {a.events}")
        return
    if a.build:
        print(json.dumps(build(a.queue), indent=1))
        return
    ap.print_help()


if __name__ == "__main__":
    main()
