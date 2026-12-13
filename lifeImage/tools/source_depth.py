#!/usr/bin/env python3
"""Depth (frequency, duration) for source-first events: report what code fixes, build the runner batches for the rest, check their answers.

  python3 tools/source_depth.py --report                  how many events held for depth the class wording fixes by code (frequency, duration, both) and how many need a runner
  python3 tools/source_depth.py --code                    write data/library/li130/source_first_depth.jsonl: the figures each spec's wording fixes (read by the rebuild; a class that enters the bank leaves the specs, its row stays)
  python3 tools/source_depth.py --pilot [--n 10]          write data/batches/library/source_depth.v1.sd1.pilot10[.check].jsonl and source_depth.v1.sd1.manifest.json (LI.97: a new kind starts with
                                                          about 10 tasks, one per table first; the main batch and its check variant go to different runners)
  python3 tools/source_depth.py --check BATCH ANSWERS     validate answers (prints ok or one error per line)

`tools/final_match_ingest.py --all --write` reads the answers through the manifest and adds them (and the code figures) to the events' notes; nothing here writes the bank. Runners never see data/gold/
or label_match.py, a rate, a url or a domain: the task is the statement and its focus. Batch files are gitignored: `git add -f`."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lifeimage import bank_v4 as b  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402
from lifeimage import sf_depth as sd  # noqa: E402
from lifeimage import source_first as sf  # noqa: E402

NAME = "sd1"


def held_for_depth():
    """Ids of events that waited on depth in the last rebuild (`bank_v4_candidates.jsonl`)."""
    if not Path(b.CANDIDATES).exists():
        return []
    return sorted({r["id"] for r in b.load(b.CANDIDATES) if r["field"] == "entry" and "map_ready incomplete: depth" in r["reason"]})


def coverage(ids, specs):
    rows = {"events": len(ids), "frequency_by_code": 0, "duration_by_code": 0, "both_by_code": 0, "runner_needed_frequency": 0, "runner_needed_duration": 0, "no_spec": 0}
    for i in ids:
        s = specs.get(i)
        if s is None:
            rows["no_spec"] += 1
        d = sd.code_depth(s) if s else {}
        rows["frequency_by_code"] += "frequency" in d
        rows["duration_by_code"] += "duration" in d
        rows["both_by_code"] += "frequency" in d and "duration" in d
        rows["runner_needed_frequency"] += "frequency" not in d
        rows["runner_needed_duration"] += "duration" not in d
    return rows


def pilot_ids(ids, specs, n=10):
    """About ten events needing a runner, spanning tables: the first of each table (sorted), then the rest by id."""
    need = [i for i in ids if any(sd.needs_runner(specs.get(i)).values())]
    by = {}
    for i in need:
        by.setdefault(specs[i]["table"] if i in specs else "other", []).append(i)
    out, depth = [], 0
    while len(out) < n and any(len(v) > depth for v in by.values()):
        for t in sorted(by):
            if len(by[t]) > depth and len(out) < n:
                out.append(by[t][depth])
        depth += 1
    return out


def build_pilot(n=10, out=None):
    out = Path(out or fm.STAGE_DIR)
    specs = {s["id"]: s for s in sf.load_specs()}
    ids = pilot_ids(held_for_depth(), specs, n)
    index = sd._statement_index()
    events = [index[i] for i in ids]
    stem = f"{sd.TASK}.v{sd.VERSION}.{NAME}"
    names = []
    for variant, suffix in ((0, ""), (1, ".check")):
        lines = [json.dumps(sd.depth_header(), ensure_ascii=False)] + [json.dumps(sd.depth_task(e, specs.get(e["id"]), variant), ensure_ascii=False) for e in events]
        p = out / f"{stem}.pilot10{suffix}.jsonl"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        names.append(p.name)
    man = {"stage": NAME, "kind": sd.TASK, "version": sd.VERSION, "prompt": f"prompts/{sd.TASK}.v{sd.VERSION}.md", "events": ids,
           "batches": {"main": [names[0]], "check": [names[1]]}, "note": "LI.97 pilot of a new kind: about 10 tasks; the lead reviews the answers before a larger stage"}
    (out / f"{stem}.manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"events": ids, "batches": names, "manifest": f"{stem}.manifest.json"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--code", action="store_true")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--check", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
    a = ap.parse_args(argv)
    if a.check:
        errs = sd.check(a.check[0].read_text(encoding="utf-8").splitlines(), a.check[1].read_text(encoding="utf-8").splitlines())
        print("\n".join(errs) or "ok")
        raise SystemExit(1 if errs else 0)
    specs = {s["id"]: s for s in sf.load_specs()}
    if a.report:
        print(json.dumps({"held_for_depth": coverage(held_for_depth(), specs), "all_source_first_specs": coverage(sorted(specs), specs)}, indent=1))
    if a.code:
        sd.write_code_rows(list(specs.values()))
        print(f"{len(sd.load_code_rows())} events with figures from their wording -> {sd.CODE_DEPTH.name}")
    if a.pilot:
        print(json.dumps(build_pilot(a.n), indent=1))
    if not (a.report or a.pilot or a.code):
        ap.print_help()


if __name__ == "__main__":
    main()
