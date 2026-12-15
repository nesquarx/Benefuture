#!/usr/bin/env python3
"""Depth (frequency, duration) for source-first events: report what code fixes, build the runner batches for the rest, check their answers.

  python3 tools/source_depth.py --report                  how many events held for depth the class wording fixes by code (frequency, duration, both) and how many need a runner
  python3 tools/source_depth.py --code                    write data/library/li130/source_first_depth.jsonl: the figures each spec's wording fixes (read by the rebuild; a class that enters the bank leaves the specs, its row stays)
  python3 tools/source_depth.py --pilot [--n 10]          write data/batches/library/source_depth.v2.sd2.pilot10[.check].jsonl and source_depth.v2.sd2.manifest.json (LI.97: a new kind starts with
                                                          about 10 tasks, one per table first, none already in an earlier pilot; the main batch and its check variant go to different runners)
  python3 tools/source_depth.py --backtest                write the truth rows (data/library/li130/depth_backtest_truth.jsonl), print their counts, and write the back-test batches
                                                          source_depth.v2.bt1.part{1,2}[.check].jsonl and source_depth.v2.bt1.manifest.json (role backtest: its answers calibrate and never become an event's depth)
  python3 tools/source_depth.py --calibrate               score the back-test answers (agreement, runner confidence floor), print hit rates with Wilson intervals, write data/library/li130/depth_calibration.json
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
from lifeimage import sf_depth_calibration as cal  # noqa: E402
from lifeimage import source_first as sf  # noqa: E402

NAME = "sd2"
BACKTEST = "bt1"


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


def earlier_pilot_ids():
    """Events already in a production pilot or stage of this kind (their manifests), which a new pilot leaves out."""
    out = set()
    for mp in sd.manifests():
        m = json.loads(mp.read_text(encoding="utf-8"))
        if m.get("role", "production") == "production":
            out |= set(m["events"])
    return out


def pilot_ids(ids, specs, n=10, exclude=(), known_max=3):
    """About ten events needing a runner, spanning tables: the first of each table (sorted), then the rest by id; events in `exclude` are left out. Events whose frequency code already fixes (the runner answers duration
    only) are at most `known_max`: the pilot is mostly the harder case, where the runner must estimate the frequency too."""
    need = [i for i in ids if i not in exclude and any(sd.needs_runner(specs.get(i)).values())]

    def spread(pool, k):
        by = {}
        for i in pool:
            by.setdefault(specs[i]["table"] if i in specs else "other", []).append(i)
        out, depth = [], 0
        while len(out) < k and any(len(v) > depth for v in by.values()):
            for t in sorted(by):
                if len(by[t]) > depth and len(out) < k:
                    out.append(by[t][depth])
            depth += 1
        return out

    free = [i for i in need if sd.needs_runner(specs.get(i))["frequency"]]
    out = spread(free, n - known_max)
    out += spread([i for i in need if i not in free], n - len(out))
    out += spread([i for i in free if i not in out], n - len(out))
    return sorted(out)


def _write_batches(out, stem, events, specs, version, parts, hide=()):
    """Writes `parts` {part name: [event ids]} as main and check batch files; returns their names. `hide` is the set of event ids whose card hides the known frequency (back-test frequency cases)."""
    index = {e["id"]: e for e in events}
    names = {"main": [], "check": []}
    for part, ids in parts.items():
        for variant, kind, suffix in ((0, "main", ""), (1, "check", ".check")):
            lines = [json.dumps(sd.depth_header(version=version), ensure_ascii=False)] + [
                json.dumps(sd.depth_task(index[i], specs.get(i), variant, hide_frequency=i in hide, version=version), ensure_ascii=False) for i in ids]
            p = out / f"{stem}.{part}{suffix}.jsonl"
            p.write_text("\n".join(lines) + "\n", encoding="utf-8")
            names[kind].append(p.name)
    return names


def build_pilot(n=10, out=None, version=None, name=NAME):
    out = Path(out or fm.STAGE_DIR)
    version = version or sd.VERSION
    specs = {s["id"]: s for s in sf.load_specs()}
    ids = pilot_ids(held_for_depth(), specs, n, exclude=earlier_pilot_ids())
    index = sd._statement_index()
    stem = f"{sd.TASK}.v{version}.{name}"
    names = _write_batches(out, stem, [index[i] for i in ids], specs, version, {f"pilot{n}": ids})
    man = {"stage": name, "kind": sd.TASK, "version": version, "prompt": f"prompts/{sd.TASK}.v{version}.md", "events": ids, "batches": names,
           "note": "LI.97 pilot of a new prompt version: about 10 tasks on events no earlier pilot held; the lead reviews the answers before a larger stage"}
    (out / f"{stem}.manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"events": ids, "batches": names, "manifest": f"{stem}.manifest.json"}


def build_backtest(out=None, version=None, name=BACKTEST, parts=2, max_cases=30):
    """The truth rows (written to `depth_backtest_truth.jsonl`) and the back-test batches: every event with a usable case (exact first, then bounds), up to `max_cases`, split into `parts` batches of about equal size.
    The cards carry the statement and focus only (a frequency case hides the known frequency); the truth stays in the rows file."""
    out = Path(out or fm.STAGE_DIR)
    version = version or sd.VERSION
    rows = cal.write_truth()
    events = cal.backtest_events(rows)
    rank = {"exact": 0, "bound": 1}
    kind_of = {}
    for r in rows:
        if not r.get("excluded"):
            kind_of[r["id"]] = min(kind_of.get(r["id"], 9), rank[r["kind"]])
    chosen = sorted(events, key=lambda e: (kind_of[e[0]["id"]], e[0]["id"]))[:max_cases]
    chosen.sort(key=lambda e: e[0]["id"])
    half = -(-len(chosen) // parts)
    groups = {f"part{k + 1}": [e["id"] for e, _ in chosen[k * half:(k + 1) * half]] for k in range(parts)}
    hide = {e["id"] for e, h in chosen if h}
    specs = {s["id"]: s for s in sf.load_specs()}
    stem = f"{sd.TASK}.v{version}.{name}"
    names = _write_batches(out, stem, [e for e, _ in chosen], specs, version, groups, hide)
    man = {"stage": name, "kind": sd.TASK, "version": version, "role": "backtest", "prompt": f"prompts/{sd.TASK}.v{version}.md", "events": [e["id"] for e, _ in chosen], "batches": names,
           "note": "P.LI140.7 depth back-test: events whose depth a source fixes; truth in data/library/li130/depth_backtest_truth.jsonl, never on a card"}
    (out / f"{stem}.manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"truth_counts": cal.counts(rows), "events": len(chosen), "parts": {k: len(v) for k, v in groups.items()}, "batches": names, "manifest": f"{stem}.manifest.json"}


def calibrate(d=None):
    rows = cal.truth_rows() if not cal.TRUTH.exists() else [json.loads(l) for l in cal.TRUTH.read_text(encoding="utf-8").splitlines() if l.strip()]
    answers = sd.load_answers(d, role="backtest")
    cases = cal.evaluate(rows, answers)
    fits = [cal.fit(cases, f) for f in ("duration", "frequency")]
    doc = cal.write_calibration(fits, rows)
    return {"calibration": doc["id"], "answered_events": len(answers), "fits": fits}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--code", action="store_true")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--backtest", action="store_true")
    ap.add_argument("--calibrate", action="store_true")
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
    if a.backtest:
        print(json.dumps(build_backtest(), indent=1))
    if a.calibrate:
        print(json.dumps(calibrate(), indent=1))
    if not (a.report or a.pilot or a.code or a.backtest or a.calibrate):
        ap.print_help()


if __name__ == "__main__":
    main()
