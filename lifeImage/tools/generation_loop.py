#!/usr/bin/env python3
"""LI.78 recursive generation loop: stage builders and validator (no model is run). Design: data/events/LOOP.md.

Usage (from lifeImage/):
  python3 tools/generation_loop.py dry-run [--round N] [--json]       stage 1 and the round's batch count on the current data (writes nothing)
  python3 tools/generation_loop.py targets [--out FILE]                round-1 targets on mapped coverage (data/events/loop_targets_v2.json): under-minimum coarse, unreached fine (expanded draft), leaf at the floor
  python3 tools/generation_loop.py batches --round N [--out DIR] [--targets FILE]
                                                                       stage 2: gen_events.v1 batches (default DIR data/batches/gen<NN>/, gitignored); with --targets the orders are the
                                                                       domains of a targets file (data/events/loop_targets_v1.json, from tools/fine_expand.py) instead of the under-minimum ones
  python3 tools/generation_loop.py validate BATCH.jsonl ANSWERS.jsonl  the gen_events.v1 validator (prints 'ok' or the problems; exit 1 on problems)
  python3 tools/generation_loop.py rows --round N BATCH ANSWERS...     valid answers -> catalogue rows data/events/generated_r<NN>.jsonl (wave 100 + N)
  python3 tools/generation_loop.py blind --round N [--out DIR]         stage 3: blind.v7 batches over data/events/generated_r<NN>.jsonl, set gen<NN>
  python3 tools/generation_loop.py drift-sample --round N              the statement ids to re-map with another variant (stage 3 drift check)
  python3 tools/generation_loop.py commands --round N                  the commands of stages 3 and 4
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lifeimage import generation_loop as gl  # noqa: E402

WAVE_BASE = 100   # generated waves are numbered 100 + round, apart from the authored waves


def _opt(a, flag, default=None, cast=str):
    if flag in a:
        i = a.index(flag)
        v = cast(a[i + 1])
        del a[i:i + 2]
        return v
    return default


def main(argv):
    if not argv:
        sys.exit(__doc__)
    cmd, a = argv[0], list(argv[1:])
    rnd = _opt(a, "--round", 1, int)
    out = _opt(a, "--out")
    targets = _opt(a, "--targets")
    js = "--json" in a
    if js:
        a.remove("--json")
    nn = f"gen{rnd:02d}"
    rows_path = ROOT / "data" / "events" / f"generated_r{rnd:02d}.jsonl"
    if cmd == "dry-run":
        rep = gl.dry_run(round_no=rnd)
        if js:
            print(json.dumps(rep, indent=1))
        else:
            for k, v in rep.items():
                print(f"{k}: {v}")
    elif cmd == "targets":
        t = gl.mapped_targets()
        path = Path(out) if out else ROOT / "data" / "events" / "loop_targets_v2.json"
        path.write_text(json.dumps(t, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        print(path, {lv: len(t["ids"][lv]) for lv in gl.LEVELS}, "pending", len(t["pending"]), "unknown counts", t["unknown_counts"])
    elif cmd == "batches":
        if targets:
            uni, under = gl.load_targets(targets)
        else:
            uni = gl.domain_universe()
            counts = gl.counts_from_gaps(uni)
            under, _ = gl.underserved(counts)
        orders, cut = gl.generation_orders(uni, under, rnd)
        paths = gl.write_gen_batches(gl.build_gen_batches(orders, rnd), out or ROOT / "data" / "batches" / nn)
        print(f"{len(paths)} batches, {len(orders)} domains, {cut} left for the next round")
    elif cmd == "validate" and len(a) == 2:
        probs = gl.validate_gen_answers(Path(a[0]).read_text(encoding="utf-8").splitlines(), Path(a[1]).read_text(encoding="utf-8").splitlines())
        print("\n".join(probs) or "ok")
        sys.exit(1 if probs else 0)
    elif cmd == "rows" and len(a) >= 2:
        batch = Path(a[0]).read_text(encoding="utf-8").splitlines()
        answers = [l for p in a[1:] for l in Path(p).read_text(encoding="utf-8").splitlines()]
        rows = gl.to_rows(batch, answers, WAVE_BASE + rnd)
        with rows_path.open("a", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
        print(f"{len(rows)} rows appended to {rows_path}")
    elif cmd == "blind":
        from lifeimage import two_pass as tp
        rows = gl.read_jsonl(rows_path)
        paths = tp.write_blind_batches(nn, tp.build_blind_batches(gl.blind_items(rows), prompt_version=7), Path(out) if out else tp.DEFAULT_OUT, prompt_version=7)
        print(len(paths), "blind batches over", len(rows), "statements")
    elif cmd == "drift-sample":
        ids = [r["id"] for r in gl.read_jsonl(rows_path)]
        print("\n".join(gl.drift_sample(ids)))
    elif cmd == "commands":
        for k, v in gl.stage_commands(rnd).items():
            print(f"{k}: {v}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
