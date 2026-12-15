#!/usr/bin/env python3
"""Build, check or ingest `candidate_event_relevance` batches (does a candidate event belong to its domain?).

  --pilot10                    write data/batches/candidate_event_relevance.v1.pilot10.jsonl (10 queue rows, the known misfit among them)
  --stage100                   write data/batches/candidate_event_relevance.v1.s100.part0..3.jsonl (100 queue rows not in the pilot, spread across domains, 25 each)
  --check BATCH ANSWERS        validate a runner's answers (prints ok or one error per line)
  --ingest BATCH ANSWERS       fill the queue's `relevant` flag from the answers (dry run; --write rewrites data/library/li130/candidate_event_queue.jsonl)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import event_relevance as er  # noqa: E402

QUEUE = ROOT / "data/library/li130/candidate_event_queue.jsonl"
PILOT = ROOT / "data/batches/candidate_event_relevance.v1.pilot10.jsonl"


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pilot10", action="store_true")
    ap.add_argument("--stage100", action="store_true")
    ap.add_argument("--out-dir", type=Path, default=PILOT.parent)
    ap.add_argument("--out", type=Path, default=PILOT)
    ap.add_argument("--queue", type=Path, default=QUEUE)
    ap.add_argument("--check", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
    ap.add_argument("--ingest", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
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
    if a.stage100:
        pilot = {t["input"]["event_id"] for t in _jsonl(PILOT)[1:]}
        labels = er.card_labels(ROOT)
        a.out_dir.mkdir(parents=True, exist_ok=True)
        for i, part in enumerate(er.select_stage(_jsonl(a.queue), 100, pilot, 4)):
            path = a.out_dir / f"candidate_event_relevance.v1.s100.part{i}.jsonl"
            path.write_text("\n".join(er.build_batch(part, labels)) + "\n", encoding="utf-8")
            print(f"Wrote {len(part)} tasks -> {path}")
        return
    if a.pilot10:
        lines = er.build_batch(er.select_pilot(_jsonl(a.queue), 10), er.card_labels(ROOT))
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Wrote {len(lines) - 1} tasks -> {a.out}")
        return
    ap.print_help()


if __name__ == "__main__":
    main()
